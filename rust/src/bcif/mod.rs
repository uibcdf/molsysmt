//! BinaryCIF 0.3 documents. A column has a typed payload and an independent
//! missing-value mask. Keep category and column order, even for unknown fields.

use pyo3::{FromPyObject, IntoPyObject};
use rmpv::Value;
use std::collections::HashSet;

mod decode;
mod encode;

pub use encode::write;
type Result<T> = std::result::Result<T, String>;
type Column = (String, Values, Option<Vec<u8>>);
type Category = (String, usize, Vec<Column>);
pub type Document = Vec<(String, Vec<Category>)>;

// Bounds on the private, materialized document route. In particular a tiny
// run-length stream must not be able to request arbitrary allocations.
const MAX_ROWS: usize = 16_777_216;
const MAX_CELLS: usize = 64 * 1024 * 1024;
const MAX_TEXT: usize = 256 * 1024 * 1024;

#[derive(Debug, PartialEq, FromPyObject, IntoPyObject)]
pub enum Values {
    #[pyo3(transparent)]
    Int(Vec<i64>),
    #[pyo3(transparent)]
    Real(Vec<f64>),
    #[pyo3(transparent)]
    Text(Vec<Option<String>>),
}

impl Values {
    fn len(&self) -> usize {
        match self {
            Self::Int(v) => v.len(),
            Self::Real(v) => v.len(),
            Self::Text(v) => v.len(),
        }
    }

    fn ints(self) -> Result<Vec<i64>> {
        match self {
            Self::Int(v) => Ok(v),
            _ => Err("expected an integer column".into()),
        }
    }
}

fn name_ok(name: &str, seen: &mut HashSet<String>) -> Result<()> {
    if name.is_empty()
        || name.chars().any(char::is_whitespace)
        || !seen.insert(name.to_ascii_lowercase())
    {
        return Err(format!("empty, invalid or duplicate name {name:?}"));
    }
    Ok(())
}

fn check_column(values: &Values, mask: Option<&[u8]>, rows: usize) -> Result<()> {
    if values.len() != rows {
        return Err("column length differs from rowCount".into());
    }
    if mask.is_some_and(|m| m.len() != rows || m.iter().any(|&v| v > 2)) {
        return Err("invalid mask length or code".into());
    }
    if let Values::Text(v) = values {
        if v.iter()
            .enumerate()
            .any(|(i, s)| s.is_none() && mask.is_none_or(|m| m[i] == 0))
        {
            return Err("missing string index without a missing-value mask".into());
        }
    }
    Ok(())
}

fn check_size(rows: usize, columns: usize, remaining: &mut usize) -> Result<()> {
    if rows > MAX_ROWS || columns == 0 || rows > *remaining / columns {
        return Err("invalid or excessive category size".into());
    }
    *remaining -= rows * columns;
    Ok(())
}

fn optional_field<'a>(obj: &'a Value, name: &str) -> Result<Option<&'a Value>> {
    let mut matches = obj
        .as_map()
        .ok_or("expected map")?
        .iter()
        .filter(|(k, _)| k.as_str() == Some(name));
    let value = matches.next().map(|(_, value)| value);
    if matches.next().is_some() {
        return Err(format!("duplicate {name}"));
    }
    Ok(value)
}

fn field<'a>(obj: &'a Value, name: &str) -> Result<&'a Value> {
    optional_field(obj, name)?.ok_or_else(|| format!("missing {name}"))
}

fn string<'a>(obj: &'a Value, name: &str) -> Result<&'a str> {
    field(obj, name)?
        .as_str()
        .ok_or_else(|| format!("invalid {name} string"))
}

fn size(obj: &Value, name: &str) -> Result<usize> {
    field(obj, name)?
        .as_u64()
        .and_then(|n| usize::try_from(n).ok())
        .ok_or_else(|| format!("invalid {name}"))
}

fn array<'a>(obj: &'a Value, name: &str) -> Result<&'a [Value]> {
    field(obj, name)?
        .as_array()
        .map(Vec::as_slice)
        .ok_or_else(|| format!("invalid {name} array"))
}

pub fn parse(mut input: &[u8], tags: Option<Vec<String>>) -> Result<Document> {
    let root = rmpv::decode::read_value_with_max_depth(&mut input, 32)
        .map_err(|e| format!("MessagePack: {e}"))?;
    if !input.is_empty() {
        return Err("trailing data after document".into());
    }
    if !string(&root, "version")?
        .strip_prefix("0.3.")
        .is_some_and(|patch| !patch.is_empty() && patch.bytes().all(|b| b.is_ascii_digit()))
    {
        return Err("unsupported BinaryCIF version".into());
    }
    let tags = tags.map(|ts| {
        ts.into_iter()
            .map(|s| s.to_ascii_lowercase())
            .collect::<HashSet<_>>()
    });
    let mut document = vec![];
    let mut blocks = HashSet::new();
    let mut remaining = MAX_CELLS;
    let mut text_left = MAX_TEXT;
    for block in array(&root, "dataBlocks")? {
        let header = string(block, "header")?;
        name_ok(header, &mut blocks)?;
        let mut categories = vec![];
        let mut seen = HashSet::new();
        for cat in array(block, "categories")? {
            let category = string(cat, "name")?;
            name_ok(
                category
                    .strip_prefix('_')
                    .ok_or("expected a category starting with '_'")?,
                &mut seen,
            )?;
            let rows = size(cat, "rowCount")?;
            let data = array(cat, "columns")?;
            check_size(rows, data.len(), &mut remaining)?;
            let mut columns = vec![];
            let mut names = HashSet::new();
            for col in data {
                let name = string(col, "name")?;
                name_ok(name, &mut names)?;
                if tags.as_ref().is_some_and(|set| {
                    !set.contains(&format!("{category}.{name}").to_ascii_lowercase())
                }) {
                    continue;
                }
                let (values, mask) = decode::column(col, rows, &mut text_left)
                    .map_err(|err| format!("{header} {category}.{name}: {err}"))?;
                columns.push((name.to_owned(), values, mask));
            }
            if !columns.is_empty() {
                categories.push((category.to_owned(), rows, columns));
            }
        }
        document.push((header.to_owned(), categories));
    }
    if document.is_empty() {
        return Err("missing data blocks".into());
    }
    Ok(document)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample() -> Document {
        let columns = vec![
            ("id".into(), Values::Int(vec![1, 0, -1]), None),
            ("x".into(), Values::Real(vec![1.5, -3., 0.]), None),
            (
                "state".into(),
                Values::Text(vec![Some("?".into()), None, Some(".".into())]),
                Some(vec![0, 2, 1]),
            ),
        ];
        vec![("input".into(), vec![("_experiment".into(), 3, columns)])]
    }

    #[test]
    fn selected_columns_keep_source_order_and_mask() {
        let bytes = write(sample()).unwrap();
        assert_eq!(parse(&bytes, None).unwrap(), sample());
        let tags = vec!["_EXPERIMENT.STATE".into(), "_experiment.id".into()];
        let mut expected = sample();
        expected[0].1[0].2.remove(1);
        assert_eq!(parse(&bytes, Some(tags)).unwrap(), expected);
    }

    #[test]
    fn all_truncated_prefixes_and_trailing_bytes_fail() {
        let mut bytes = write(sample()).unwrap();
        for end in 0..bytes.len() {
            assert!(parse(&bytes[..end], None).is_err());
        }
        bytes.push(0);
        assert!(parse(&bytes, None).is_err());
    }

    #[test]
    fn no_ambiguous_names_or_hidden_missing_values() {
        let mut doc = sample();
        doc[0].1[0].2[1].0 = "ID".into();
        assert!(write(doc).is_err());
        let mut doc = sample();
        doc[0].1[0].2[2].2 = None;
        assert!(write(doc).is_err());
        let mut doc = sample();
        doc.push(("Input".into(), Vec::new()));
        assert!(write(doc).is_err());
    }
}
