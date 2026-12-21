use std::fs::File;
use std::io::{self, BufReader};
use std::path::PathBuf;

use numpy::{ndarray::Array2, IntoPyArray};
use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::{tpr, tpr_body};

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
#[pyo3(signature = (filename, include_inventory=true, include_vectors=true))]
fn read_tpr_structure(
    py: Python<'_>,
    filename: PathBuf,
    include_inventory: bool,
    include_vectors: bool,
) -> PyResult<Bound<'_, PyDict>> {
    let (header, projection) = py.detach(move || -> io::Result<_> {
        let file = File::open(filename)?;
        let length = file.metadata()?.len();
        let mut reader = BufReader::new(file);
        let header = tpr::read(&mut reader, length)?;
        let projection = tpr_body::read(&mut reader, &header, include_inventory, include_vectors)?;
        Ok((header, projection))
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
    Ok(result)
}

pub fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(read_tpr_header, module)?)?;
    module.add_function(wrap_pyfunction!(read_tpr_structure, module)?)
}
