//! Indexed NumPy reads and writes over the native TRR codec.

use std::fs::File;
use std::io::{self, BufReader, BufWriter, Write};
use std::path::PathBuf;

use numpy::ndarray::Array3;
use numpy::{IntoPyArray, PyReadonlyArray1, PyReadonlyArray3};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::trr;

#[pyclass(module = "molsysmt._rust")]
struct TrrFileReader {
    reader: BufReader<File>,
    frames: Vec<trr::Frame>,
    n_atoms: usize,
    scratch: Vec<u8>,
}

struct Block {
    time: Vec<f64>,
    lambda: Vec<f64>,
    steps: Vec<i32>,
    precision: Vec<u8>,
    data: Vec<(Vec<bool>, Option<Array3<f64>>)>,
}

struct Selection<'a> {
    structures: Vec<usize>,
    atoms: Option<trr::AtomProjection<'a>>,
    output_atoms: usize,
    present: [usize; 6],
    omitted: [usize; 6],
    double_structures: usize,
}

impl Selection<'_> {
    fn report<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let result = PyDict::new(py);
        let present = PyDict::new(py);
        let omitted = PyDict::new(py);
        for (index, (field, _)) in trr::SELECTED_FIELDS.into_iter().enumerate() {
            present.set_item(field, self.present[index])?;
            omitted.set_item(field, self.omitted[index])?;
        }
        result.set_item(
            "mode",
            if self.atoms.is_none() {
                "copy_records"
            } else {
                "project_atoms"
            },
        )?;
        result.set_item(
            "retains_full_atom_set",
            self.atoms
                .as_ref()
                .is_none_or(|atoms| atoms.retains_full_set),
        )?;
        result.set_item("output_structures", self.structures.len())?;
        result.set_item("output_atoms", self.output_atoms)?;
        result.set_item("double_precision_structures", self.double_structures)?;
        result.set_item("output_field_coverage", present)?;
        result.set_item("omitted_field_coverage", omitted)?;
        Ok(result)
    }
}

impl TrrFileReader {
    fn selection<'a>(
        &self,
        structures: Option<Vec<usize>>,
        atoms: Option<&'a [usize]>,
    ) -> io::Result<Selection<'a>> {
        let structures = structures.unwrap_or_else(|| (0..self.frames.len()).collect());
        if structures.is_empty() || structures.iter().any(|&index| index >= self.frames.len()) {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "TRR writing requires a nonempty, in-bounds structure selection.",
            ));
        }
        let output_atoms = atoms.map_or(self.n_atoms, <[usize]>::len);
        let atoms = trr::AtomProjection::new(atoms, self.n_atoms)?;
        let mut present = [0; 6];
        let mut omitted = [0; 6];
        let mut double_structures = 0;
        for &index in &structures {
            let frame = &self.frames[index];
            let output = frame.selection_sizes(atoms.as_ref())?;
            let source = frame.original_selected_sizes();
            for (field, (&original, &written)) in source.iter().zip(&output).enumerate() {
                present[field] += usize::from(written != 0);
                omitted[field] += usize::from(original != 0 && written == 0);
            }
            double_structures += usize::from(frame.precision == 8);
        }
        Ok(Selection {
            structures,
            atoms,
            output_atoms,
            present,
            omitted,
            double_structures,
        })
    }

    fn gather(
        &mut self,
        structures: &[usize],
        atoms: Option<&[usize]>,
        include_forces: bool,
    ) -> io::Result<Block> {
        if structures.iter().any(|&i| i >= self.frames.len())
            || atoms.is_some_and(|i| i.iter().any(|&i| i >= self.n_atoms))
        {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "TRR selection is out of bounds.",
            ));
        }
        let mut output = Block {
            time: Vec::with_capacity(structures.len()),
            lambda: Vec::with_capacity(structures.len()),
            steps: Vec::with_capacity(structures.len()),
            precision: Vec::with_capacity(structures.len()),
            data: Vec::with_capacity(trr::FIELDS.len()),
        };
        for &structure in structures {
            let frame = &self.frames[structure];
            output.time.push(frame.time);
            output.lambda.push(frame.lambda);
            output.steps.push(frame.step);
            output.precision.push(frame.precision as u8);
        }
        for (field, name) in trr::FIELDS.into_iter().enumerate() {
            let coverage: Vec<_> = structures
                .iter()
                .map(|&structure| self.frames[structure].contains(field))
                .collect();
            let data = if (include_forces || name != "forces")
                && coverage.iter().any(|&covered| covered)
            {
                let width = if field == 0 {
                    3
                } else {
                    atoms.map_or(self.n_atoms, <[usize]>::len)
                };
                let stride = width * 3;
                let length = structures
                    .len()
                    .checked_mul(stride)
                    .ok_or_else(|| io::Error::other("TRR output shape is too large."))?;
                let mut values = Vec::new();
                values.try_reserve_exact(length).map_err(io::Error::other)?;
                values.resize(length, f64::NAN);
                for (index, &structure) in structures.iter().enumerate() {
                    self.frames[structure].read_field(
                        &mut self.reader,
                        field,
                        self.n_atoms,
                        if field == 0 { None } else { atoms },
                        &mut self.scratch,
                        &mut values[index * stride..][..stride],
                    )?;
                }
                Some(
                    Array3::from_shape_vec((structures.len(), width, 3), values)
                        .map_err(io::Error::other)?,
                )
            } else {
                None
            };
            output.data.push((coverage, data));
        }
        Ok(output)
    }
}

#[pymethods]
impl TrrFileReader {
    #[new]
    fn new(py: Python<'_>, filename: PathBuf) -> PyResult<Self> {
        Ok(py.detach(move || -> io::Result<_> {
            let file = File::open(filename)?;
            let length = file.metadata()?.len();
            let mut reader = BufReader::new(file);
            let (n_atoms, frames) = trr::index(&mut reader, length)?;
            Ok(Self {
                reader,
                frames,
                n_atoms,
                scratch: Vec::new(),
            })
        })?)
    }

    #[getter]
    fn n_atoms(&self) -> usize {
        self.n_atoms
    }

    fn __len__(&self) -> usize {
        self.frames.len()
    }

    fn has_field(&self, name: &str) -> bool {
        trr::FIELDS
            .iter()
            .position(|&field| field == name)
            .is_some_and(|field| self.frames.iter().any(|frame| frame.contains(field)))
    }

    #[pyo3(signature = (structure_indices=None, atom_indices=None))]
    fn selection_info<'py>(
        &self,
        py: Python<'py>,
        structure_indices: Option<Vec<usize>>,
        atom_indices: Option<Vec<usize>>,
    ) -> PyResult<Bound<'py, PyDict>> {
        py.detach(|| self.selection(structure_indices, atom_indices.as_deref()))?
            .report(py)
    }

    #[pyo3(signature = (filename, structure_indices=None, atom_indices=None))]
    fn write_selection<'py>(
        &mut self,
        py: Python<'py>,
        filename: PathBuf,
        structure_indices: Option<Vec<usize>>,
        atom_indices: Option<Vec<usize>>,
    ) -> PyResult<Bound<'py, PyDict>> {
        let selection = py.detach(|| -> io::Result<_> {
            let selection = self.selection(structure_indices, atom_indices.as_deref())?;
            // Require a fresh staging path so a direct caller cannot open
            // the source through a hard link or symlink for truncation.
            let mut writer = BufWriter::new(File::create_new(filename)?);
            for &index in &selection.structures {
                self.frames[index].write_selection(
                    &mut self.reader,
                    &mut writer,
                    selection.atoms.as_ref(),
                    &mut self.scratch,
                )?;
            }
            writer.flush()?;
            Ok(selection)
        })?;
        selection.report(py)
    }

    #[pyo3(signature = (structure_indices, atom_indices=None, include_forces=true))]
    fn read<'py>(
        &mut self,
        py: Python<'py>,
        structure_indices: Vec<usize>,
        atom_indices: Option<Vec<usize>>,
        include_forces: bool,
    ) -> PyResult<Bound<'py, PyDict>> {
        let block =
            py.detach(|| self.gather(&structure_indices, atom_indices.as_deref(), include_forces))?;
        let result = PyDict::new(py);
        let coverage = PyDict::new(py);
        result.set_item("time", block.time.into_pyarray(py))?;
        result.set_item("lambda", block.lambda.into_pyarray(py))?;
        result.set_item("steps", block.steps.into_pyarray(py))?;
        result.set_item("precision_bytes", block.precision.into_pyarray(py))?;
        for (name, (mask, data)) in trr::FIELDS.into_iter().zip(block.data) {
            coverage.set_item(name, mask.into_pyarray(py))?;
            result.set_item(name, data.map(|values| values.into_pyarray(py)))?;
        }
        result.set_item("coverage", coverage)?;
        Ok(result)
    }
}

#[pyfunction]
#[pyo3(signature = (filename, n_atoms, time, steps, lambda_values, precision, box_vectors=None, coordinates=None, velocities=None, forces=None))]
#[allow(clippy::too_many_arguments)]
fn write_trr(
    filename: PathBuf,
    n_atoms: usize,
    time: PyReadonlyArray1<'_, f64>,
    steps: PyReadonlyArray1<'_, i64>,
    lambda_values: PyReadonlyArray1<'_, f64>,
    precision: PyReadonlyArray1<'_, u8>,
    box_vectors: Option<PyReadonlyArray3<'_, f64>>,
    coordinates: Option<PyReadonlyArray3<'_, f64>>,
    velocities: Option<PyReadonlyArray3<'_, f64>>,
    forces: Option<PyReadonlyArray3<'_, f64>>,
) -> PyResult<()> {
    let time = time.as_array();
    let steps = steps.as_array();
    let lambda_values = lambda_values.as_array();
    let precision = precision.as_array();
    let fields = [&box_vectors, &coordinates, &velocities, &forces]
        .map(|value| value.as_ref().map(|data| data.as_array()));
    let count = time.len();
    if count == 0
        || steps.len() != count
        || lambda_values.len() != count
        || precision.len() != count
        || fields.iter().enumerate().any(|(field, data)| {
            let width = if field == 0 { 3 } else { n_atoms };
            data.as_ref()
                .is_some_and(|data| data.dim() != (count, width, 3))
        })
    {
        return Err(PyValueError::new_err(
            "Incompatible axes for TRR serialization.",
        ));
    }
    let mut file = BufWriter::new(File::create(filename)?);
    let mut scratch: [Vec<f64>; 4] = std::array::from_fn(|_| Vec::new());
    for structure in 0..count {
        for (field, values) in fields.iter().zip(&mut scratch) {
            values.clear();
            if let Some(data) = field {
                values.extend(
                    data.index_axis(numpy::ndarray::Axis(0), structure)
                        .iter()
                        .copied(),
                );
            }
        }
        let fields =
            std::array::from_fn(|field| fields[field].as_ref().map(|_| scratch[field].as_slice()));
        let step = i32::try_from(steps[structure])
            .map_err(|_| PyValueError::new_err("TRR steps must fit signed 32-bit integers."))?;
        trr::encode(
            &mut file,
            n_atoms,
            step,
            time[structure],
            lambda_values[structure],
            precision[structure].into(),
            fields,
        )?;
    }
    file.flush()?;
    Ok(())
}

pub fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<TrrFileReader>()?;
    module.add_function(wrap_pyfunction!(write_trr, module)?)?;
    Ok(())
}
