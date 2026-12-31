//! Canonical, lossless column encoding. Physical compression belongs to the
//! outer file transport. No scales, quantization or inferred column types.
use super::{check_column, check_size, name_ok, Document, Result, Values, MAX_TEXT};
use rmpv::Value;
use std::collections::{HashMap, HashSet};

fn map<const N: usize>(entries: [(&str, Value); N]) -> Value {
    Value::Map(
        entries
            .into_iter()
            .map(|(field, value)| (field.into(), value))
            .collect(),
    )
}

fn descriptor(kind: u8) -> Value {
    Value::Array(vec![map([
        ("kind", "ByteArray".into()),
        ("type", kind.into()),
    ])])
}

fn data(encoding: Value, bytes: Vec<u8>) -> Value {
    map([("encoding", encoding), ("data", Value::Binary(bytes))])
}

fn strings(text: Vec<Option<String>>, remaining: &mut usize) -> Result<Value> {
    let mut dictionary = HashMap::new();
    let mut joined = String::new();
    let mut indices = Vec::with_capacity(text.len() * 4);
    let mut offsets = Vec::from(0_i32.to_le_bytes());
    let mut end = 0_i32;
    for value in text {
        let index = match value {
            None => -1,
            Some(s) => {
                *remaining = remaining
                    .checked_sub(s.len())
                    .ok_or("excessive string data")?;
                let next = dictionary.len() as i32;
                *dictionary.entry(s).or_insert_with_key(|key| {
                    joined.push_str(key);
                    end += key.encode_utf16().count() as i32;
                    offsets.extend(end.to_le_bytes());
                    next
                })
            }
        };
        indices.extend(index.to_le_bytes());
    }
    let stage = map([
        ("kind", "StringArray".into()),
        ("dataEncoding", descriptor(3)),
        ("offsetEncoding", descriptor(3)),
        ("stringData", joined.into()),
        ("offsets", Value::Binary(offsets)),
    ]);
    Ok(data(Value::Array(vec![stage]), indices))
}

fn encode(values: Values, remaining: &mut usize) -> Result<Value> {
    match values {
        Values::Int(values) => {
            let unsigned = values.iter().any(|&x| x > i32::MAX as i64);
            let mut bytes = Vec::with_capacity(values.len() * 4);
            for x in values {
                if unsigned {
                    bytes.extend(
                        u32::try_from(x)
                            .map_err(|_| "value outside unsigned 32-bit range")?
                            .to_le_bytes(),
                    );
                } else {
                    bytes.extend(
                        i32::try_from(x)
                            .map_err(|_| "value outside signed 32-bit range")?
                            .to_le_bytes(),
                    );
                }
            }
            Ok(data(descriptor(if unsigned { 6 } else { 3 }), bytes))
        }
        Values::Real(values) => Ok(data(
            descriptor(33),
            values.into_iter().flat_map(f64::to_le_bytes).collect(),
        )),
        Values::Text(values) => strings(values, remaining),
    }
}

pub fn write(document: Document) -> Result<Vec<u8>> {
    if document.is_empty() {
        return Err("missing data blocks".into());
    }
    let mut blocks = vec![];
    let mut headers = HashSet::new();
    let mut remaining = super::MAX_CELLS;
    let mut text_left = MAX_TEXT;
    for (header, items) in document {
        name_ok(&header, &mut headers)?;
        let mut categories = vec![];
        let mut seen = HashSet::new();
        for (category, rows, cols) in items {
            name_ok(
                category
                    .strip_prefix('_')
                    .ok_or("expected a category starting with '_'")?,
                &mut seen,
            )?;
            check_size(rows, cols.len(), &mut remaining)?;
            let mut columns = vec![];
            let mut names = HashSet::new();
            for (name, values, mask) in cols {
                name_ok(&name, &mut names)?;
                check_column(&values, mask.as_deref(), rows)?;
                let mask = mask.map_or(Value::Nil, |bytes| data(descriptor(4), bytes));
                columns.push(map([
                    ("name", name.into()),
                    ("data", encode(values, &mut text_left)?),
                    ("mask", mask),
                ]));
            }
            categories.push(map([
                ("name", category.into()),
                ("rowCount", rows.into()),
                ("columns", Value::Array(columns)),
            ]));
        }
        blocks.push(map([
            ("header", header.into()),
            ("categories", Value::Array(categories)),
        ]));
    }
    let root = map([
        ("version", "0.3.0".into()),
        ("encoder", "MolSysMT".into()),
        ("dataBlocks", Value::Array(blocks)),
    ]);
    let mut bytes = vec![];
    rmpv::encode::write_value(&mut bytes, &root).map_err(|e| e.to_string())?;
    Ok(bytes)
}
