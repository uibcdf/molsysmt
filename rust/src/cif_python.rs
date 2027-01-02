use crate::cif_sites as sites;

use crate::bcif;
use crate::cif::{self, Document};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

#[pyfunction]
fn _parse_cif_text<'a>(py: Python<'_>, text: &'a str) -> PyResult<Document<&'a str>> {
    py.detach(|| cif::parse(text))
        .map_err(|error| PyValueError::new_err(error.to_string()))
}

#[pyfunction]
fn _parse_cif_columns<'a>(
    py: Python<'_>,
    text: &'a str,
    tags: Vec<String>,
) -> PyResult<Document<&'a str>> {
    py.detach(|| cif::parse_columns(text, &tags))
        .map_err(|error| PyValueError::new_err(error.to_string()))
}

#[pyfunction]
fn _write_cif_text(py: Python<'_>, document: Document<String>) -> PyResult<String> {
    py.detach(|| cif::write(&document))
        .map_err(|error| PyValueError::new_err(error.to_string()))
}

#[pyfunction]
#[pyo3(signature = (input, tags=None))]
fn _parse_bcif(
    py: Python<'_>,
    input: &[u8],
    tags: Option<Vec<String>>,
) -> PyResult<bcif::Document> {
    py.detach(|| bcif::parse(input, tags))
        .map_err(|error| PyValueError::new_err(format!("BinaryCIF: {error}")))
}

#[pyfunction]
fn _write_bcif(py: Python<'_>, document: bcif::Document) -> PyResult<Vec<u8>> {
    py.detach(|| bcif::write(document))
        .map_err(|error| PyValueError::new_err(format!("BinaryCIF: {error}")))
}

pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(sites::_cif_model_axis, module)?)?;
    module.add_function(wrap_pyfunction!(sites::_cif_site_observations, module)?)?;
    module.add_function(wrap_pyfunction!(_parse_cif_text, module)?)?;
    module.add_function(wrap_pyfunction!(_parse_cif_columns, module)?)?;
    module.add_function(wrap_pyfunction!(_write_cif_text, module)?)?;
    module.add_function(wrap_pyfunction!(_parse_bcif, module)?)?;
    module.add_function(wrap_pyfunction!(_write_bcif, module)?)?;
    Ok(())
}
