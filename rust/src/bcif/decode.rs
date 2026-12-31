//! Decode BinaryCIF pipelines in reverse descriptor order.
use super::{
    array, check_column, field, optional_field, size, string, Result, Values, MAX_CELLS, MAX_ROWS,
};
use rmpv::Value;

fn binary<'a>(item: &'a Value, name: &str) -> Result<&'a [u8]> {
    match field(item, name)? {
        Value::Binary(bytes) => Ok(bytes),
        _ => Err(format!("expected binary {name}")),
    }
}

fn byte_array(bytes: &[u8], kind: usize) -> Result<Values> {
    let width = match kind {
        1 | 4 => 1,
        2 | 5 => 2,
        3 | 6 | 32 => 4,
        33 => 8,
        _ => return Err("unknown ByteArray type".into()),
    };
    if bytes.len() % width != 0 || bytes.len() / width > MAX_CELLS {
        return Err("invalid ByteArray length".into());
    }
    macro_rules! decode {
        ($ty:ty, $target:ty) => {
            bytes
                .chunks_exact(width)
                .map(|s| <$ty>::from_le_bytes(s.try_into().unwrap()) as $target)
                .collect()
        };
    }
    Ok(match kind {
        1 => Values::Int(decode!(i8, i64)),
        2 => Values::Int(decode!(i16, i64)),
        3 => Values::Int(decode!(i32, i64)),
        4 => Values::Int(decode!(u8, i64)),
        5 => Values::Int(decode!(u16, i64)),
        6 => Values::Int(decode!(u32, i64)),
        32 => Values::Real(decode!(f32, f64)),
        33 => Values::Real(decode!(f64, f64)),
        _ => unreachable!(),
    })
}

fn unpack(values: Vec<i64>, stage: &Value) -> Result<Vec<i64>> {
    let expected = size(stage, "srcSize")?;
    let unsigned = field(stage, "isUnsigned")?
        .as_bool()
        .ok_or("invalid isUnsigned")?;
    let (lo, hi) = match (size(stage, "byteCount")?, unsigned) {
        (1, false) => (-128, 127),
        (2, false) => (-32768, 32767),
        (1, true) => (0, 255),
        (2, true) => (0, 65535),
        _ => return Err("invalid IntegerPacking byteCount".into()),
    };
    if expected > values.len() {
        return Err("short IntegerPacking data".into());
    }
    let mut result = Vec::with_capacity(expected);
    let mut sum = 0_i64;
    let mut pending = false;
    for part in values {
        if !(lo..=hi).contains(&part) {
            return Err("IntegerPacking part outside its declared type".into());
        }
        sum = sum.checked_add(part).ok_or("IntegerPacking overflow")?;
        pending = part == hi || (!unsigned && part == lo);
        if !pending {
            if result.len() == expected || i32::try_from(sum).is_err() {
                return Err("invalid IntegerPacking output".into());
            }
            result.push(sum);
            sum = 0;
        }
    }
    if pending || result.len() != expected {
        return Err("incomplete IntegerPacking data".into());
    }
    Ok(result)
}

fn runs(values: &[i64], stage: &Value, limit: usize) -> Result<Vec<i64>> {
    let expected = size(stage, "srcSize")?;
    if expected > limit || values.len() % 2 != 0 {
        return Err("invalid RunLength size".into());
    }
    let mut result = Vec::new();
    for run in values.chunks_exact(2) {
        let n = usize::try_from(run[1]).map_err(|_| "negative RunLength count")?;
        if n == 0 || n > expected - result.len() {
            return Err("invalid RunLength count".into());
        }
        result.resize(result.len() + n, run[0]);
    }
    if result.len() != expected {
        return Err("short RunLength data".into());
    }
    Ok(result)
}

fn check_range(values: &[i64], stage: &Value) -> Result<()> {
    let range = match size(stage, "srcType")? {
        1 => -128..=127,
        2 => -32768..=32767,
        3 => i32::MIN as i64..=i32::MAX as i64,
        4 => 0..=255,
        5 => 0..=65535,
        6 => 0..=u32::MAX as i64,
        _ => return Err("invalid integer srcType".into()),
    };
    if !values.iter().all(|x| range.contains(x)) {
        return Err("decoded integer outside srcType range".into());
    }
    Ok(())
}

fn number(item: &Value, name: &str) -> Result<f64> {
    field(item, name)?
        .as_f64()
        .filter(|v| v.is_finite())
        .ok_or_else(|| format!("invalid {name}"))
}

fn real(values: &[i64], stage: &Value, kind: &str) -> Result<Values> {
    let (base, scale) = if kind == "FixedPoint" {
        let factor = number(stage, "factor")?;
        if factor <= 0.0 {
            return Err("invalid FixedPoint factor".into());
        }
        (0.0, factor)
    } else {
        let lo = number(stage, "min")?;
        let hi = number(stage, "max")?;
        let steps = size(stage, "numSteps")?;
        if hi < lo || steps < 2 || values.iter().any(|&n| n < 0 || n as usize >= steps) {
            return Err("invalid IntervalQuantization".into());
        }
        (lo, (hi - lo) / (steps - 1) as f64)
    };
    let narrow = match size(stage, "srcType")? {
        32 => true,
        33 => false,
        _ => return Err("invalid floating point srcType".into()),
    };
    let mut output = Vec::with_capacity(values.len());
    for &value in values {
        let x = if kind == "FixedPoint" {
            value as f64 / scale
        } else {
            base + value as f64 * scale
        };
        let x = if narrow { x as f32 as f64 } else { x };
        if !x.is_finite() {
            return Err("nonfinite decoded value".into());
        }
        output.push(x);
    }
    Ok(Values::Real(output))
}

fn numeric(bytes: &[u8], pipeline: &[Value], limit: usize) -> Result<Values> {
    let (last, stages) = pipeline.split_last().ok_or("missing encoding")?;
    if stages.len() > 8 || string(last, "kind")? != "ByteArray" {
        return Err("expected a bounded ByteArray pipeline".into());
    }
    let mut result = byte_array(bytes, size(last, "type")?)?;
    for stage in stages.iter().rev() {
        let mut v = result.ints()?;
        result = match string(stage, "kind")? {
            "IntegerPacking" => Values::Int(unpack(v, stage)?),
            "RunLength" => {
                let values = runs(&v, stage, limit)?;
                check_range(&values, stage)?;
                Values::Int(values)
            }
            "Delta" => {
                let mut sum = field(stage, "origin")?
                    .as_i64()
                    .ok_or("invalid delta origin")?;
                for element in &mut v {
                    sum = sum.checked_add(*element).ok_or("Delta overflow")?;
                    *element = sum;
                }
                check_range(&v, stage)?;
                Values::Int(v)
            }
            kind @ ("FixedPoint" | "IntervalQuantization") => real(&v, stage, kind)?,
            kind => return Err(format!("unsupported encoding {kind}")),
        };
    }
    Ok(result)
}

fn dictionary<'a>(data: &'a str, offsets: &[i64]) -> Result<Vec<&'a str>> {
    // StringArray offsets count UTF-16 code units in Mol*. Neither a byte
    // offset nor an offset inside a surrogate pair is a valid boundary.
    if offsets.first() != Some(&0) {
        return Err("invalid first string offset".into());
    }
    let mut table = Vec::with_capacity(offsets.len() - 1);
    let mut chars = data.chars();
    let mut position = 0;
    let mut start = 0;
    for &end in &offsets[1..] {
        while position < end {
            let c = chars.next().ok_or("string offset out of bounds")?;
            position += c.len_utf16() as i64;
        }
        if position != end {
            return Err("invalid string offset".into());
        }
        let stop = data.len() - chars.as_str().len();
        table.push(&data[start..stop]);
        start = stop;
    }
    if start != data.len() {
        return Err("incomplete string offsets".into());
    }
    Ok(table)
}

fn strings(bytes: &[u8], stage: &Value, rows: usize, text_left: &mut usize) -> Result<Values> {
    let data = string(stage, "stringData")?;
    let offsets = numeric(
        binary(stage, "offsets")?,
        array(stage, "offsetEncoding")?,
        MAX_ROWS + 1,
    )?
    .ints()?;
    if offsets.len() > MAX_ROWS + 1 {
        return Err("excessive string dictionary".into());
    }
    let table = dictionary(data, &offsets)?;
    let indices = numeric(bytes, array(stage, "dataEncoding")?, rows)?.ints()?;
    if indices.len() != rows {
        return Err("StringArray rowCount mismatch".into());
    }
    let mut values = Vec::with_capacity(rows);
    for index in indices {
        if index == -1 {
            values.push(None);
            continue;
        }
        let s = table.get(index as usize).ok_or("invalid string index")?;
        *text_left = text_left
            .checked_sub(s.len())
            .ok_or("excessive decoded string data")?;
        values.push(Some((*s).to_owned()));
    }
    Ok(Values::Text(values))
}

pub(super) fn column(
    col: &Value,
    rows: usize,
    text_left: &mut usize,
) -> Result<(Values, Option<Vec<u8>>)> {
    let payload = field(col, "data")?;
    let encoding = array(payload, "encoding")?;
    let bytes = binary(payload, "data")?;
    let values = match encoding {
        [stage] if string(stage, "kind")? == "StringArray" => {
            strings(bytes, stage, rows, text_left)?
        }
        _ => numeric(bytes, encoding, rows)?,
    };
    let mask = match optional_field(col, "mask")? {
        None | Some(Value::Nil) => None,
        Some(raw) => {
            let codes = numeric(binary(raw, "data")?, array(raw, "encoding")?, rows)?.ints()?;
            Some(
                codes
                    .into_iter()
                    .map(|code| u8::try_from(code).map_err(|_| "invalid mask code"))
                    .collect::<std::result::Result<_, _>>()?,
            )
        }
    };
    check_column(&values, mask.as_deref(), rows)?;
    Ok((values, mask))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn string_offsets_use_utf16_and_cannot_split_surrogates() {
        assert_eq!(
            dictionary("C🧪é", &[0, 1, 3, 4]).unwrap(),
            vec!["C", "🧪", "é"]
        );
        for offsets in [&[0, 2, 4], &[0, 4, 3], &[0, 1, 5], &[0, 1, 3], &[1, 3, 4]] {
            assert!(dictionary("C🧪é", offsets).is_err());
        }
    }

    #[test]
    fn expansion_checks_the_actual_block_before_repeating() {
        let stage = Value::Map(vec![("srcSize".into(), 4.into())]);
        assert_eq!(runs(&[2, 3, 9, 1], &stage, 4).unwrap(), vec![2, 2, 2, 9]);
        for input in [&[2, 0], &[2, -1], &[2, 3], &[2, i64::MAX]] {
            assert!(runs(input, &stage, 4).is_err());
        }
        assert!(runs(&[2, 4], &stage, 3).is_err());
    }
}
