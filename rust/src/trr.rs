//! GROMACS TRR wire format, with XDR real arrays and a constant atom axis.

use std::io::{self, Read, Seek, SeekFrom, Write};

const PREFIX: [u8; 24] = *b"\0\0\x07\xc9\0\0\0\r\0\0\0\x0cGMX_trn_file";
const BOX: usize = 2;
const VIRIAL: usize = 3;
const PRESSURE: usize = 4;
const COORDINATES: usize = 7;
const VELOCITIES: usize = 8;
const FORCES: usize = 9;
const VECTOR_BLOCKS: [usize; 4] = [BOX, COORDINATES, VELOCITIES, FORCES];
const ATOM_COUNT_OFFSET: usize = PREFIX.len() + 10 * 4;
const HEADER_INTEGER_END: usize = ATOM_COUNT_OFFSET + 3 * 4;
pub const FIELDS: [&str; 4] = ["box", "coordinates", "velocities", "forces"];
pub const SELECTED_FIELDS: [(&str, usize); 6] = [
    ("box", BOX),
    ("coordinates", COORDINATES),
    ("velocities", VELOCITIES),
    ("forces", FORCES),
    ("virial", VIRIAL),
    ("pressure", PRESSURE),
];

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn read_i32(reader: &mut impl Read) -> io::Result<i32> {
    let mut bytes = [0; 4];
    reader.read_exact(&mut bytes)?;
    Ok(i32::from_be_bytes(bytes))
}

fn read_real(reader: &mut impl Read, width: usize) -> io::Result<f64> {
    let mut bytes = [0; 8];
    reader.read_exact(&mut bytes[..width])?;
    Ok(decode_real(&bytes[..width]))
}

fn decode_real(bytes: &[u8]) -> f64 {
    if bytes.len() == 4 {
        f64::from(f32::from_be_bytes(bytes.try_into().unwrap()))
    } else {
        f64::from_be_bytes(bytes.try_into().unwrap())
    }
}

pub struct Frame {
    pub step: i32,
    pub time: f64,
    pub lambda: f64,
    pub precision: usize,
    start: u64,
    end: u64,
    data_start: u64,
    sizes: [u64; 10],
}

pub fn index(reader: &mut (impl Read + Seek), length: u64) -> io::Result<(usize, Vec<Frame>)> {
    let mut frames = Vec::new();
    let mut n_atoms = 0;
    let mut offset = 0;
    while offset < length {
        let start = offset;
        reader.seek(SeekFrom::Start(offset))?;
        let mut prefix = [0; PREFIX.len()];
        reader.read_exact(&mut prefix)?;
        if prefix != PREFIX {
            return Err(invalid("Unrecognized TRR structure header."));
        }
        let mut sizes = [0; 10];
        for size in &mut sizes {
            *size = u64::try_from(read_i32(reader)?)
                .map_err(|_| invalid("Negative TRR block size."))?;
        }
        let atoms = read_i32(reader)?;
        if atoms <= 0 || (!frames.is_empty() && n_atoms != atoms as usize) {
            return Err(invalid("Invalid or changing TRR atom count."));
        }
        n_atoms = atoms as usize;
        if [0, 1, 5, 6].iter().any(|&field| sizes[field] != 0) {
            return Err(invalid("Unsupported legacy blocks in TRR."));
        }
        let values = [9, 3 * atoms as u64];
        let precision = [4, 8]
            .into_iter()
            .find(|&width| {
                sizes[BOX..=4]
                    .iter()
                    .chain(&sizes[COORDINATES..])
                    .any(|&size| size != 0)
                    && sizes[BOX..=4]
                        .iter()
                        .all(|&size| size == 0 || size == width * values[0])
                    && sizes[COORDINATES..]
                        .iter()
                        .all(|&size| size == 0 || size == width * values[1])
            })
            .ok_or_else(|| {
                invalid("TRR block sizes do not establish a consistent real precision.")
            })? as usize;
        let step = read_i32(reader)?;
        let _energy_terms = read_i32(reader)?;
        let time = read_real(reader, precision)?;
        let lambda = read_real(reader, precision)?;
        let data_start = reader.stream_position()?;
        offset = data_start
            .checked_add(sizes.iter().sum::<u64>())
            .ok_or_else(|| invalid("TRR record offset is too large."))?;
        if offset > length {
            return Err(io::Error::new(
                io::ErrorKind::UnexpectedEof,
                "Truncated TRR structure.",
            ));
        }
        frames.push(Frame {
            step,
            time,
            lambda,
            precision,
            start,
            end: offset,
            data_start,
            sizes,
        });
    }
    Ok((n_atoms, frames))
}

impl Frame {
    pub fn contains(&self, field: usize) -> bool {
        self.sizes[VECTOR_BLOCKS[field]] != 0
    }

    pub fn read_field(
        &self,
        reader: &mut (impl Read + Seek),
        field: usize,
        n_atoms: usize,
        indices: Option<&[usize]>,
        scratch: &mut Vec<u8>,
        output: &mut [f64],
    ) -> io::Result<()> {
        if !self.contains(field) {
            return Ok(());
        }
        let offset = self.data_start + self.sizes[..VECTOR_BLOCKS[field]].iter().sum::<u64>();
        if output.is_empty() {
            return Ok(());
        }
        let count = if field == 0 { 3 } else { n_atoms };
        let stride = 3 * self.precision;
        let length = count
            .checked_mul(stride)
            .ok_or_else(|| invalid("TRR vector block is too large."))?;
        scratch
            .try_reserve(length.saturating_sub(scratch.len()))
            .map_err(io::Error::other)?;
        scratch.resize(length, 0);
        reader.seek(SeekFrom::Start(offset))?;
        reader.read_exact(scratch)?;
        for (target, destination) in output.chunks_exact_mut(3).enumerate() {
            let source = indices.map_or(target, |indices| indices[target]);
            let bytes = &scratch[source * stride..][..stride];
            for (value, encoded) in destination
                .iter_mut()
                .zip(bytes.chunks_exact(self.precision))
            {
                *value = decode_real(encoded);
            }
        }
        Ok(())
    }

    fn output_sizes(&self, projection: Option<&AtomProjection<'_>>) -> io::Result<[u64; 10]> {
        let mut sizes = self.sizes;
        if let Some(atoms) = projection {
            let vector_size = atoms.indices.len() as u64 * 3 * self.precision as u64;
            for size in &mut sizes[COORDINATES..] {
                if *size != 0 {
                    if vector_size > i32::MAX as u64 {
                        return Err(invalid("The selected TRR vector block is too large."));
                    }
                    *size = vector_size;
                }
            }
            if !atoms.retains_full_set {
                sizes[VIRIAL] = 0;
                sizes[PRESSURE] = 0;
            }
            if sizes.iter().all(|&size| size == 0) {
                return Err(invalid(
                    "A selected TRR record would have no blocks after omitting full-system virial and pressure.",
                ));
            }
        }
        Ok(sizes)
    }

    pub fn selection_sizes(&self, projection: Option<&AtomProjection<'_>>) -> io::Result<[u64; 6]> {
        let sizes = self.output_sizes(projection)?;
        Ok(SELECTED_FIELDS.map(|(_, block)| sizes[block]))
    }

    pub fn write_selection(
        &self,
        reader: &mut (impl Read + Seek),
        writer: &mut impl Write,
        projection: Option<&AtomProjection<'_>>,
        scratch: &mut Vec<u8>,
    ) -> io::Result<()> {
        let Some(atoms) = projection else {
            return copy_range(reader, writer, self.start, self.end - self.start);
        };
        let sizes = self.output_sizes(projection)?;
        let mut header = [0; HEADER_INTEGER_END + 16];
        let header = &mut header[..HEADER_INTEGER_END + 2 * self.precision];
        reader.seek(SeekFrom::Start(self.start))?;
        reader.read_exact(header)?;
        for (index, size) in sizes.into_iter().enumerate() {
            let start = PREFIX.len() + index * 4;
            header[start..start + 4].copy_from_slice(&(size as i32).to_be_bytes());
        }
        header[ATOM_COUNT_OFFSET..ATOM_COUNT_OFFSET + 4]
            .copy_from_slice(&(atoms.indices.len() as i32).to_be_bytes());
        writer.write_all(header)?;
        let mut start = self.data_start;
        for (block, (source_size, output_size)) in self.sizes.into_iter().zip(sizes).enumerate() {
            if output_size != 0 {
                if block >= COORDINATES {
                    atoms.write_vectors(reader, writer, start, 3 * self.precision, scratch)?;
                } else {
                    copy_range(reader, writer, start, source_size)?;
                }
            }
            start += source_size;
        }
        Ok(())
    }

    pub fn original_selected_sizes(&self) -> [u64; 6] {
        SELECTED_FIELDS.map(|(_, block)| self.sizes[block])
    }
}

fn copy_range(
    reader: &mut (impl Read + Seek),
    writer: &mut impl Write,
    start: u64,
    length: u64,
) -> io::Result<()> {
    reader.seek(SeekFrom::Start(start))?;
    if io::copy(&mut reader.take(length), writer)? != length {
        return Err(io::Error::new(
            io::ErrorKind::UnexpectedEof,
            "Truncated TRR record during selection.",
        ));
    }
    Ok(())
}

pub struct AtomProjection<'a> {
    indices: &'a [usize],
    first: usize,
    span: usize,
    contiguous: bool,
    pub retains_full_set: bool,
}

impl<'a> AtomProjection<'a> {
    pub fn new(indices: Option<&'a [usize]>, n_atoms: usize) -> io::Result<Option<Self>> {
        let Some(indices) = indices else {
            return Ok(None);
        };
        if indices.is_empty() || indices.len() > i32::MAX as usize {
            return Err(invalid(
                "The selected TRR atom axis must have a valid nonzero length.",
            ));
        }
        let first = *indices.iter().min().unwrap();
        let last = *indices.iter().max().unwrap();
        if last >= n_atoms {
            return Err(invalid("TRR atom selection is out of bounds."));
        }
        let span = last - first + 1;
        let contiguous = indices.len() == span && indices.iter().copied().eq(first..=last);
        if contiguous && indices.len() == n_atoms {
            return Ok(None);
        }
        let retains_full_set = if indices.len() == n_atoms {
            let mut seen = Vec::new();
            seen.try_reserve_exact(n_atoms).map_err(io::Error::other)?;
            seen.resize(n_atoms, false);
            indices
                .iter()
                .all(|&atom| !std::mem::replace(&mut seen[atom], true))
        } else {
            false
        };
        Ok(Some(Self {
            indices,
            first,
            span,
            contiguous,
            retains_full_set,
        }))
    }

    fn write_vectors(
        &self,
        reader: &mut (impl Read + Seek),
        writer: &mut impl Write,
        start: u64,
        stride: usize,
        scratch: &mut Vec<u8>,
    ) -> io::Result<()> {
        if self.contiguous {
            return copy_range(
                reader,
                writer,
                start + (self.first * stride) as u64,
                (self.span * stride) as u64,
            );
        }
        if self.span <= self.indices.len().saturating_mul(4) {
            // Reordered dense selections benefit from one read over the selected span.
            let length = self.span * stride;
            scratch
                .try_reserve(length.saturating_sub(scratch.len()))
                .map_err(io::Error::other)?;
            scratch.resize(length, 0);
            reader.seek(SeekFrom::Start(start + (self.first * stride) as u64))?;
            reader.read_exact(scratch)?;
            for &atom in self.indices {
                let offset = (atom - self.first) * stride;
                writer.write_all(&scratch[offset..offset + stride])?;
            }
        } else {
            // Sparse selections read only the requested runs, in output order.
            for atoms in self.indices.chunk_by(|&left, &right| right == left + 1) {
                copy_range(
                    reader,
                    writer,
                    start + (atoms[0] * stride) as u64,
                    (atoms.len() * stride) as u64,
                )?;
            }
        }
        Ok(())
    }
}

pub fn encode(
    writer: &mut impl Write,
    n_atoms: usize,
    step: i32,
    time: f64,
    lambda: f64,
    precision: usize,
    fields: [Option<&[f64]>; 4],
) -> io::Result<()> {
    if !matches!(precision, 4 | 8) || n_atoms == 0 || fields.iter().all(Option::is_none) {
        return Err(invalid(
            "TRR requires a nonempty atom axis, a vector block and real precision of 4 or 8 bytes.",
        ));
    }
    let atoms = i32::try_from(n_atoms).map_err(|_| invalid("TRR atom count is out of range."))?;
    let mut sizes = [0i32; 10];
    for (field, data) in fields.iter().enumerate() {
        if let Some(values) = data {
            let expected = 3 * if field == 0 { 3 } else { n_atoms };
            if values.len() != expected {
                return Err(invalid("TRR vector block does not match its axis."));
            }
            sizes[VECTOR_BLOCKS[field]] = i32::try_from(expected * precision)
                .map_err(|_| invalid("TRR vector block is too large."))?;
        }
    }
    writer.write_all(&PREFIX)?;
    for value in sizes.into_iter().chain([atoms, step, 0]) {
        writer.write_all(&value.to_be_bytes())?;
    }
    for value in [time, lambda]
        .into_iter()
        .chain(fields.into_iter().flatten().flatten().copied())
    {
        if !value.is_finite() || (precision == 4 && !(value as f32).is_finite()) {
            return Err(invalid(
                "TRR data contains non-finite or out-of-range values.",
            ));
        }
        if precision == 4 {
            writer.write_all(&(value as f32).to_be_bytes())?;
        } else {
            writer.write_all(&value.to_be_bytes())?;
        }
    }
    Ok(())
}
