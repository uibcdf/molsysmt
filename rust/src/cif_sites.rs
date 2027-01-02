//! Project the selected atom-site columns without creating a second row table.

use numpy::{ndarray::Array3, IntoPyArray, PyArray1, PyArray3};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PyString};
use std::collections::HashMap;

fn missing(text: &str) -> bool {
    matches!(text.trim(), "" | "." | "?")
}

fn label<'py>(value: Bound<'py, PyAny>) -> PyResult<Bound<'py, PyString>> {
    if value.is_instance_of::<PyString>() {
        Ok(value.cast_into()?)
    } else {
        value.str()
    }
}

type Models<'py> = (Bound<'py, PyArray1<i64>>, Bound<'py, PyDict>);

#[pyfunction]
pub(super) fn _cif_model_axis<'py>(
    py: Python<'py>,
    values: &Bound<'py, PyList>,
) -> PyResult<Models<'py>> {
    let mut numbers = Vec::with_capacity(values.len());
    let mut labels = HashMap::new();
    let mut absent = false;
    for value in values.iter() {
        let is_none = value.is_none();
        let text = label(value)?;
        let spelling = text.to_str()?;
        if is_none || missing(spelling) {
            absent = true;
            numbers.push(0);
            continue;
        }
        let number = spelling.trim().parse::<i64>().or_else(|_| {
            // Python accepts decimal digits outside ASCII and digit separators.
            py.get_type::<pyo3::types::PyInt>()
                .call1((&text,))
                .and_then(|n| n.extract::<i64>())
                .map_err(|_| {
                    PyValueError::new_err(format!("Invalid mmCIF model number label {spelling:?}."))
                })
        })?;
        if let Some(previous) = labels.get(&number) {
            if previous != spelling {
                return Err(PyValueError::new_err(
                    "Conflicting source spellings for one numeric mmCIF model label.",
                ));
            }
        } else {
            labels.insert(number, spelling.to_owned());
        }
        numbers.push(number);
    }
    let output = PyDict::new(py);
    if absent {
        if !labels.is_empty() {
            return Err(PyValueError::new_err(
                "Partially missing mmCIF model labels cannot establish a model axis.",
            ));
        }
        output.set_item(0, py.None())?;
    }
    for (key, value) in labels {
        output.set_item(key, value)?;
    }
    Ok((numbers.into_pyarray(py), output))
}

fn number(value: &Bound<'_, PyAny>) -> PyResult<f64> {
    if let Ok(text) = value.cast::<PyString>() {
        if let Ok(parsed) = text.to_str()?.trim().parse::<f64>() {
            return Ok(parsed);
        }
        return value
            .py()
            .get_type::<pyo3::types::PyFloat>()
            .call1((value,))?
            .extract();
    }
    value.extract()
}

fn optional_value(value: &Bound<'_, PyAny>, allow_blank: bool) -> PyResult<f64> {
    if value.is_none() {
        return Ok(f64::NAN);
    }
    if let Ok(text) = value.cast::<PyString>() {
        let text = text.to_str()?.trim();
        if matches!(text, "." | "?") || (allow_blank && text.is_empty()) {
            return Ok(f64::NAN);
        }
    }
    let parsed = number(value)?;
    if !allow_blank && !parsed.is_finite() {
        return Err(PyValueError::new_err("Nonfinite B factor"));
    }
    Ok(parsed)
}

type Observations<'py> = (
    Bound<'py, PyList>,
    Bound<'py, PyArray3<f64>>,
    Bound<'py, PyArray1<f64>>,
    Bound<'py, PyArray1<f64>>,
);

#[pyfunction]
pub(super) fn _cif_site_observations<'py>(
    py: Python<'py>,
    ids: &Bound<'py, PyList>,
    xyz: [Bound<'py, PyList>; 3],
    occupancy: Option<Bound<'py, PyList>>,
    b_factor: Option<Bound<'py, PyList>>,
) -> PyResult<Observations<'py>> {
    let size = ids.len();
    if xyz
        .iter()
        .chain(occupancy.iter())
        .chain(b_factor.iter())
        .any(|v| v.len() != size)
    {
        return Err(PyValueError::new_err(
            "Inconsistent atom-site column lengths.",
        ));
    }
    let atom_ids = PyList::new(py, ids.iter().map(label).collect::<PyResult<Vec<_>>>()?)?;
    let mut coordinates = Array3::zeros((1, size, 3));
    for (axis, column) in xyz.iter().enumerate() {
        for (index, value) in column.iter().enumerate() {
            coordinates[[0, index, axis]] = number(&value)?;
        }
    }
    let mut occ = vec![f64::NAN; size];
    if let Some(column) = occupancy {
        for (slot, value) in occ.iter_mut().zip(column.iter()) {
            *slot = optional_value(&value, true)?;
        }
    }
    let mut factors = vec![f64::NAN; size];
    if let Some(column) = b_factor {
        for (index, value) in column.iter().enumerate() {
            factors[index] = optional_value(&value, false).map_err(|_| {
                let id = atom_ids
                    .get_item(index)
                    .and_then(|i| i.repr())
                    .map(|s| s.to_string())
                    .unwrap_or_default();
                PyValueError::new_err(format!(
                    "Invalid _atom_site.B_iso_or_equiv {value:?} for atom ID {id}."
                ))
            })?;
        }
    }
    Ok((
        atom_ids,
        coordinates.into_pyarray(py),
        occ.into_pyarray(py),
        factors.into_pyarray(py),
    ))
}
