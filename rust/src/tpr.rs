//! Read the versioned XDR TPR header and the first state field (box vectors).

use std::io::{self, Read, Seek};

const MIN_VERSION: i32 = 58;
const MAX_VERSION: i32 = 138;
const MAX_GENERATION: i32 = 29;
const SIZED_VERSION: i32 = 119;
const SIZED_GENERATION: i32 = 27;

pub(crate) fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

pub(crate) fn int(reader: &mut impl Read) -> io::Result<i32> {
    let mut bytes = [0; 4];
    reader.read_exact(&mut bytes)?;
    Ok(i32::from_be_bytes(bytes))
}

pub(crate) fn real(reader: &mut impl Read, precision: usize) -> io::Result<f64> {
    let mut bytes = [0; 8];
    reader.read_exact(&mut bytes[..precision])?;
    if precision == 4 {
        Ok(f64::from(f32::from_be_bytes(
            bytes[..4].try_into().unwrap(),
        )))
    } else {
        Ok(f64::from_be_bytes(bytes))
    }
}

fn text(reader: &mut impl Read) -> io::Result<String> {
    let length_with_nul = int(reader)?;
    let length = int(reader)?;
    if !(0..=4096).contains(&length) || length_with_nul != length + 1 {
        return Err(invalid("Invalid TPR header string length."));
    }
    let length = length as usize;
    let padded = (length + 3) & !3;
    let mut bytes = vec![0; padded];
    reader.read_exact(&mut bytes)?;
    bytes.truncate(length);
    String::from_utf8(bytes).map_err(io::Error::other)
}

fn flag(reader: &mut impl Read) -> io::Result<bool> {
    match int(reader)? {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(invalid("Invalid TPR header flag.")),
    }
}

pub struct Header {
    pub identifier: String,
    pub tag: String,
    pub version: i32,
    pub generation: i32,
    pub precision: usize,
    pub n_atoms: i32,
    pub n_temperature_groups: i32,
    pub fep_state: Option<i32>,
    pub lambda: f64,
    pub has_input_record: bool,
    pub has_topology: bool,
    pub has_coordinates: bool,
    pub has_velocities: bool,
    pub has_forces: bool,
    pub box_vectors: Option<[[f64; 3]; 3]>,
    pub body_size: Option<u64>,
    pub(crate) body_start: u64,
}

pub fn read(reader: &mut (impl Read + Seek), length: u64) -> io::Result<Header> {
    let identifier = text(reader)?;
    if !identifier.starts_with("VERSION ") {
        return Err(invalid("Unrecognized TPR version string."));
    }
    let precision = match int(reader)? {
        value @ (4 | 8) => value as usize,
        _ => return Err(invalid("Unsupported TPR real precision.")),
    };
    let version = int(reader)?;
    if !(MIN_VERSION..=MAX_VERSION).contains(&version) || version == 80 {
        return Err(invalid("Unsupported TPR file version."));
    }
    let early_tag = if (77..=79).contains(&version) {
        Some(text(reader)?)
    } else {
        None
    };
    let generation = int(reader)?;
    if !(0..=MAX_GENERATION).contains(&generation) {
        return Err(invalid("Unsupported TPR file generation."));
    }
    let tag = if version >= 81 {
        text(reader)?
    } else {
        early_tag.unwrap_or_else(|| "release".into())
    };
    let n_atoms = int(reader)?;
    let n_temperature_groups = int(reader)?;
    if n_atoms < 0 || n_temperature_groups < 0 {
        return Err(invalid("Negative TPR atom or temperature group count."));
    }
    if version < 62 {
        int(reader)?;
        real(reader, precision)?;
    }
    let fep_state = if version >= 79 {
        Some(int(reader)?)
    } else {
        None
    };
    let lambda = real(reader, precision)?;
    let has_input_record = flag(reader)?;
    let has_topology = flag(reader)?;
    let has_coordinates = flag(reader)?;
    let has_velocities = flag(reader)?;
    let has_forces = flag(reader)?;
    let has_box = flag(reader)?;
    let body_size = if version >= SIZED_VERSION && generation >= SIZED_GENERATION {
        let mut bytes = [0; 8];
        reader.read_exact(&mut bytes)?;
        let size = u64::from_be_bytes(bytes);
        let remaining = length.saturating_sub(reader.stream_position()?);
        if size == 0
            || size > i64::MAX as u64
            || size.checked_add((4 - size % 4) % 4) != Some(remaining)
        {
            return Err(invalid("TPR body length does not match its XDR container."));
        }
        Some(size)
    } else {
        None
    };
    let body_start = reader.stream_position()?;
    let prefix_values = if has_box { 27 } else { 0 }
        + (n_temperature_groups as u64) * if version < 69 { 2 } else { 1 };
    if prefix_values * precision as u64
        > body_size.unwrap_or(length.saturating_sub(reader.stream_position()?))
    {
        return Err(invalid("TPR state prefix exceeds the file body."));
    }
    let box_vectors = if has_box {
        let mut vectors = [[0.0; 3]; 3];
        for value in vectors.iter_mut().flatten() {
            *value = real(reader, precision)?;
        }
        Some(vectors)
    } else {
        None
    };
    Ok(Header {
        identifier,
        tag,
        version,
        generation,
        precision,
        n_atoms,
        n_temperature_groups,
        fep_state,
        lambda,
        has_input_record,
        has_topology,
        has_coordinates,
        has_velocities,
        has_forces,
        box_vectors,
        body_size,
        body_start,
    })
}
