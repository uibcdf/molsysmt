//! NumPy boundary for the native XTC codec.

use std::fs::File;
use std::io::{self, BufReader, BufWriter, Write};
use std::path::PathBuf;

use numpy::ndarray::Array3;
use numpy::{IntoPyArray, PyArray1, PyArray3, PyReadonlyArray1, PyReadonlyArray3};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

use crate::xtc;

#[pyclass(module = "molsysmt._rust")]
struct XtcFileReader {
    file: BufReader<File>,
    offsets: Vec<u64>,
    n_atoms: usize,
    scratch: Vec<u8>,
}

struct Block {
    xyz: Array3<f32>,
    time: Vec<f32>,
    step: Vec<i32>,
    box_vectors: Array3<f32>,
    precision: Vec<f32>,
}

impl XtcFileReader {
    fn read_block(
        &mut self,
        start: usize,
        count: usize,
        atoms: Option<Vec<usize>>,
    ) -> io::Result<Block> {
        let end = start
            .checked_add(count)
            .filter(|&end| end <= self.offsets.len())
            .ok_or_else(|| {
                io::Error::new(
                    io::ErrorKind::InvalidInput,
                    "Invalid XTC structure interval.",
                )
            })?;
        let n_output = atoms.as_ref().map_or(self.n_atoms, Vec::len);
        let picked = atoms.map(|atoms| {
            let mut pairs: Vec<_> = atoms
                .into_iter()
                .enumerate()
                .map(|(out, src)| (src, out))
                .collect();
            pairs.sort_unstable();
            pairs
        });
        if picked
            .as_ref()
            .and_then(|pairs| pairs.last())
            .is_some_and(|p| p.0 >= self.n_atoms)
        {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "Invalid XTC atom index.",
            ));
        }
        let len = count
            .checked_mul(n_output)
            .and_then(|n| n.checked_mul(3))
            .ok_or_else(|| {
                io::Error::new(io::ErrorKind::InvalidInput, "XTC output shape overflow.")
            })?;
        let mut xyz = Vec::new();
        xyz.try_reserve_exact(len).map_err(io::Error::other)?;
        let mut position = 0;
        if picked.is_some() {
            xyz.resize(len, 0.0);
        }
        let mut time = Vec::with_capacity(count);
        let mut step = Vec::with_capacity(count);
        let mut box_vectors = Vec::with_capacity(9 * count);
        let mut precision = Vec::with_capacity(count);
        for &offset in &self.offsets[start..end] {
            let mut source = 0;
            let mut pending = picked.as_deref().unwrap_or_default();
            let header = if n_output == 0 {
                xtc::header_at(&mut self.file, offset, self.n_atoms)?
            } else {
                xtc::decode_at(
                    &mut self.file,
                    offset,
                    self.n_atoms,
                    &mut self.scratch,
                    |point| {
                        if picked.is_some() {
                            while let Some((&(atom, output), rest)) = pending.split_first() {
                                if atom != source {
                                    break;
                                }
                                xyz[position + 3 * output..position + 3 * output + 3]
                                    .copy_from_slice(&point);
                                pending = rest;
                            }
                            source += 1;
                        } else {
                            xyz.extend(point);
                        }
                    },
                )?
            };
            position += n_output * 3;
            time.push(header.time);
            step.push(header.step);
            box_vectors.extend(header.cell);
            precision.push(header.precision.unwrap_or(f32::NAN));
        }
        Ok(Block {
            xyz: Array3::from_shape_vec((count, n_output, 3), xyz).map_err(io::Error::other)?,
            time,
            step,
            box_vectors: Array3::from_shape_vec((count, 3, 3), box_vectors)
                .map_err(io::Error::other)?,
            precision,
        })
    }
}

type FrameArrays<'py> = (
    Bound<'py, PyArray3<f32>>,
    Bound<'py, PyArray1<f32>>,
    Bound<'py, PyArray1<i32>>,
    Bound<'py, PyArray3<f32>>,
    Bound<'py, PyArray1<f32>>,
);

#[pymethods]
impl XtcFileReader {
    #[new]
    fn open(py: Python<'_>, filename: PathBuf) -> PyResult<Self> {
        Ok(py.detach(move || -> io::Result<Self> {
            let file = File::open(filename)?;
            let size = file.metadata()?.len();
            let mut file = BufReader::new(file);
            let (n_atoms, offsets) = xtc::index(&mut file, size)?;
            Ok(Self {
                file,
                offsets,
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
        self.offsets.len()
    }

    #[pyo3(signature = (start, count, atom_indices=None))]
    fn read<'py>(
        &mut self,
        py: Python<'py>,
        start: usize,
        count: usize,
        atom_indices: Option<Vec<usize>>,
    ) -> PyResult<FrameArrays<'py>> {
        let block = py.detach(|| self.read_block(start, count, atom_indices))?;
        Ok((
            block.xyz.into_pyarray(py),
            block.time.into_pyarray(py),
            block.step.into_pyarray(py),
            block.box_vectors.into_pyarray(py),
            block.precision.into_pyarray(py),
        ))
    }
}

#[pyfunction]
#[pyo3(signature = (filename, coordinates, time, steps, precision, cell=None))]
fn write_xtc(
    filename: PathBuf,
    coordinates: PyReadonlyArray3<'_, f64>,
    time: PyReadonlyArray1<'_, f64>,
    steps: PyReadonlyArray1<'_, i64>,
    precision: PyReadonlyArray1<'_, f32>,
    cell: Option<PyReadonlyArray3<'_, f64>>,
) -> PyResult<(usize, usize, usize)> {
    let xyz = coordinates.as_array();
    let time = time.as_array();
    let steps = steps.as_array();
    let precision = precision.as_array();
    let cell = cell.as_ref().map(|value| value.as_array());
    let (count, n_atoms, dim) = xyz.dim();
    if count == 0
        || n_atoms == 0
        || dim != 3
        || time.len() != count
        || steps.len() != count
        || precision.len() != count
        || cell
            .as_ref()
            .is_some_and(|box_vectors| box_vectors.dim() != (count, 3, 3))
    {
        return Err(PyValueError::new_err(
            "Incompatible axes for XTC serialization.",
        ));
    }
    let mut file = BufWriter::new(File::create(filename)?);
    let mut positions = vec![[0.0; 3]; n_atoms];
    let (mut raw, mut absolute, mut differential) = (0, 0, 0);
    for index in 0..count {
        for (atom, row) in positions.iter_mut().enumerate() {
            *row = std::array::from_fn(|axis| xyz[[index, atom, axis]]);
        }
        let box_vectors = std::array::from_fn(|i| {
            cell.as_ref()
                .map_or(0.0, |data| data[[index, i / 3, i % 3]] as f32)
        });
        let step = i32::try_from(steps[index])
            .map_err(|_| PyValueError::new_err("XTC steps must fit signed 32-bit integers."))?;
        let encoding = xtc::encode(
            &mut file,
            &positions,
            step,
            time[index] as f32,
            &box_vectors,
            precision[index],
        )?;
        match encoding {
            xtc::Encoding::Raw => raw += 1,
            xtc::Encoding::Absolute => absolute += 1,
            xtc::Encoding::Differential => differential += 1,
        }
    }
    file.flush()?;
    Ok((raw, absolute, differential))
}

pub fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<XtcFileReader>()?;
    module.add_function(wrap_pyfunction!(write_xtc, module)?)?;
    Ok(())
}
