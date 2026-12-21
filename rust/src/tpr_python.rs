use std::fs::File;
use std::io::{self, BufReader};
use std::path::PathBuf;

use numpy::{ndarray::Array2, IntoPyArray};
use pyo3::exceptions::PyNotImplementedError;
use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::{tpr, tpr_body, tpr_mechanics};

#[pyfunction]
fn read_tpr_header(py: Python<'_>, filename: PathBuf) -> PyResult<Bound<'_, PyDict>> {
    let header = py.detach(move || -> io::Result<_> {
        let file = File::open(filename)?;
        let size = file.metadata()?.len();
        tpr::read(&mut BufReader::new(file), size)
    })?;
    header_dict(py, header)
}

fn header_dict(py: Python<'_>, header: tpr::Header) -> PyResult<Bound<'_, PyDict>> {
    let result = PyDict::new(py);
    result.set_item("supports_structure", tpr_body::supports(&header))?;
    result.set_item("identifier", header.identifier)?;
    result.set_item("tag", header.tag)?;
    result.set_item("version", header.version)?;
    result.set_item("generation", header.generation)?;
    result.set_item("precision_bytes", header.precision)?;
    result.set_item("n_atoms", header.n_atoms)?;
    result.set_item("n_temperature_groups", header.n_temperature_groups)?;
    result.set_item("fep_state", header.fep_state)?;
    result.set_item("lambda", header.lambda)?;
    result.set_item("has_input_record", header.has_input_record)?;
    result.set_item("has_topology", header.has_topology)?;
    result.set_item("has_coordinates", header.has_coordinates)?;
    result.set_item("has_velocities", header.has_velocities)?;
    result.set_item("has_forces", header.has_forces)?;
    result.set_item("box_nm", header.box_vectors)?;
    result.set_item("body_size", header.body_size)?;
    Ok(result)
}

#[pyfunction]
#[pyo3(signature = (filename, include_inventory=true, include_vectors=true, include_parameters=false))]
fn read_tpr_structure(
    py: Python<'_>,
    filename: PathBuf,
    include_inventory: bool,
    include_vectors: bool,
    include_parameters: bool,
) -> PyResult<Bound<'_, PyDict>> {
    let (header, projection) = py
        .detach(move || -> io::Result<_> {
            let file = File::open(filename)?;
            let length = file.metadata()?.len();
            let mut reader = BufReader::new(file);
            let header = tpr::read(&mut reader, length)?;
            let projection = tpr_body::read(
                &mut reader,
                &header,
                include_inventory,
                include_vectors,
                include_parameters,
            )?;
            Ok((header, projection))
        })
        .map_err(|error| {
            if error.kind() == io::ErrorKind::Unsupported {
                PyNotImplementedError::new_err(error.to_string())
            } else {
                error.into()
            }
        })?;
    let n_atoms = header.n_atoms as usize;
    let result = PyDict::new(py);
    for (name, values) in [
        ("coordinates", projection.coordinates),
        ("velocities", projection.velocities),
    ] {
        let vectors = values
            .map(|data| Array2::from_shape_vec((n_atoms, 3), data))
            .transpose()
            .map_err(io::Error::other)?;
        result.set_item(name, vectors.map(|data| data.into_pyarray(py)))?;
    }
    let inventory = if let Some(data) = projection.inventory {
        let fields = PyDict::new(py);
        fields.set_item("symbols", data.symbols)?;
        fields.set_item("system_name", data.system_name)?;
        fields.set_item("atom_names", data.atom_names.into_pyarray(py))?;
        fields.set_item("atomic_numbers", data.atomic_numbers.into_pyarray(py))?;
        fields.set_item("atom_groups", data.atom_groups.into_pyarray(py))?;
        fields.set_item("group_names", data.group_names.into_pyarray(py))?;
        fields.set_item("group_ids", data.group_ids)?;
        fields.set_item("group_molecules", data.group_molecules.into_pyarray(py))?;
        fields.set_item("molecule_names", data.molecule_names.into_pyarray(py))?;
        let count = data.bonds.len();
        let bonds = Array2::from_shape_vec((count, 2), data.bonds.into_iter().flatten().collect())
            .map_err(io::Error::other)?;
        fields.set_item("bonds", bonds.into_pyarray(py))?;
        Some(fields)
    } else {
        None
    };
    result.set_item("inventory", inventory)?;
    result.set_item("header", header_dict(py, header)?)?;
    result.set_item(
        "parameters",
        projection
            .parameters
            .map(|model| parameters_dict(py, model))
            .transpose()?,
    )?;
    Ok(result)
}

fn rows<T: numpy::Element, const N: usize>(data: Vec<[T; N]>) -> io::Result<Array2<T>> {
    let size = data.len();
    Array2::from_shape_vec((size, N), data.into_iter().flatten().collect())
        .map_err(io::Error::other)
}

fn terms<'py, const N: usize, const P: usize>(
    py: Python<'py>,
    data: tpr_mechanics::Terms<N, P>,
) -> PyResult<Bound<'py, PyDict>> {
    let table = PyDict::new(py);
    let (indices, values) = data.into_iter().unzip();
    table.set_item("indices", rows(indices)?.into_pyarray(py))?;
    table.set_item("values", rows(values)?.into_pyarray(py))?;
    Ok(table)
}

fn parameters_dict(py: Python<'_>, model: tpr_mechanics::Compiled) -> PyResult<Bound<'_, PyDict>> {
    let result = PyDict::new(py);
    result.set_item("particles", rows(model.particles)?.into_pyarray(py))?;
    result.set_item("bonds", terms(py, model.bonds)?)?;
    result.set_item("angles", terms(py, model.angles)?)?;
    result.set_item("torsions", terms(py, model.torsions)?)?;
    result.set_item("periodicity", model.periodicity.into_pyarray(py))?;
    result.set_item("improper", model.improper.into_pyarray(py))?;
    result.set_item("exceptions", terms(py, model.exceptions)?)?;
    result.set_item("constraints", terms(py, model.constraints)?)?;
    result.set_item("n_settle_terms", model.settle_terms)?;
    result.set_item("n_molecule_types", model.molecule_types)?;
    result.set_item("active_pairs", model.active_pairs)?;
    result.set_item("zero_lj_particles", model.zero_lj_particles)?;
    result.set_item("pbc_code", model.pbc_code)?;
    Ok(result)
}

pub fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(read_tpr_header, module)?)?;
    module.add_function(wrap_pyfunction!(read_tpr_structure, module)?)
}
