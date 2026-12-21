//! GROMACS XTC 1995 and 2023 trajectory wire format.
//!
//! XDR fields follow RFC 4506. The radix table, run coding and water-pair
//! ordering are part of the GROMACS XTC wire format.

use std::io::{self, Read, Seek, SeekFrom, Write};

const CLASSIC: i32 = 1995;
const EXTENDED: i32 = 2023;
const CLASSIC_ATOM_LIMIT: usize = 298_261_617;
const FIRST_RADIX: usize = 9;
const MAX_RUN: usize = 8;
const RADIX_LOOKAHEAD: usize = 16;
const RADIX_SAMPLE: usize = 96;
const RADIX: [u32; 64] = [
    8, 10, 12, 16, 20, 25, 32, 40, 50, 64, 80, 101, 128, 161, 203, 256, 322, 406, 512, 645, 812,
    1024, 1290, 1625, 2048, 2580, 3250, 4096, 5060, 6501, 8192, 10321, 13003, 16384, 20642, 26007,
    32768, 41285, 52015, 65536, 82570, 104031, 131072, 165140, 208063, 262144, 330280, 416127,
    524287, 660561, 832255, 1048576, 1321122, 1664510, 2097152, 2642245, 3329021, 4194304, 5284491,
    6658042, 8388607, 10568983, 13316085, 16777216,
];

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn truncated() -> io::Error {
    io::Error::new(io::ErrorKind::UnexpectedEof, "Truncated XTC structure.")
}

fn read_i32(reader: &mut impl Read) -> io::Result<i32> {
    let mut bytes = [0; 4];
    reader.read_exact(&mut bytes)?;
    Ok(i32::from_be_bytes(bytes))
}

fn read_f32(reader: &mut impl Read) -> io::Result<f32> {
    Ok(f32::from_bits(read_i32(reader)? as u32))
}

fn padding(count: u64) -> u64 {
    (4 - count % 4) % 4
}

fn radix(index: usize) -> io::Result<u32> {
    index
        .checked_sub(FIRST_RADIX)
        .and_then(|i| RADIX.get(i))
        .copied()
        .ok_or_else(|| invalid("Invalid XTC differential radix index."))
}

#[derive(Clone, Copy)]
struct Coding {
    minima: [i32; 3],
    sizes: [u32; 3],
    separate: bool,
    bits: u32,
}

impl Coding {
    fn absolute_bits(&self) -> u32 {
        if self.separate {
            self.sizes.iter().map(|n| 32 - n.leading_zeros()).sum()
        } else {
            self.bits
        }
    }

    fn new(minima: [i32; 3], maxima: [i32; 3]) -> io::Result<Self> {
        let mut sizes = [0; 3];
        for axis in 0..3 {
            let size = i64::from(maxima[axis]) - i64::from(minima[axis]) + 1;
            if !(1..=i64::from(i32::MAX)).contains(&size) {
                return Err(invalid("Invalid XTC coordinate range."));
            }
            sizes[axis] = size as u32;
        }
        let separate = sizes.iter().any(|&size| size > 0xff_ffff);
        let total: u128 = sizes.iter().map(|&n| u128::from(n)).product();
        Ok(Self {
            minima,
            sizes,
            separate,
            bits: 128 - total.leading_zeros(),
        })
    }

    fn read(&self, bits: &mut BitReader<'_>) -> io::Result<[i32; 3]> {
        let offsets = if self.separate {
            let bitsize = self.sizes.map(|n| 32 - n.leading_zeros());
            [
                bits.read(bitsize[0])?,
                bits.read(bitsize[1])?,
                bits.read(bitsize[2])?,
            ]
        } else {
            bits.read_radices(self.bits, self.sizes)?
        };
        let mut result = self.minima;
        for axis in 0..3 {
            if offsets[axis] >= self.sizes[axis] {
                return Err(invalid("XTC coordinate exceeds its declared range."));
            }
            result[axis] += offsets[axis] as i32;
        }
        Ok(result)
    }

    fn write(&self, bits: &mut BitWriter, position: [i32; 3]) {
        let offsets = std::array::from_fn(|axis| (position[axis] - self.minima[axis]) as u32);
        if self.separate {
            for (value, size) in offsets.into_iter().zip(self.sizes) {
                bits.write(32 - size.leading_zeros(), value);
            }
        } else {
            bits.write_radices(self.bits, self.sizes, offsets);
        }
    }
}

struct BitReader<'a> {
    input: &'a [u8],
    word: u64,
    available: u32,
}

impl BitReader<'_> {
    fn read(&mut self, count: u32) -> io::Result<u32> {
        while self.available < count {
            let (&byte, rest) = self.input.split_first().ok_or_else(truncated)?;
            self.input = rest;
            self.word = (self.word << 8) | u64::from(byte);
            self.available += 8;
        }
        self.available -= count;
        Ok(((self.word >> self.available) & ((1_u64 << count) - 1)) as u32)
    }

    fn read_radices(&mut self, count: u32, sizes: [u32; 3]) -> io::Result<[u32; 3]> {
        // Bytes are ordered least significant first, while bits within each byte are MSB-first.
        if count <= 64 {
            let mut packed = 0_u64;
            for shift in (0..count).step_by(8) {
                packed |= u64::from(self.read((count - shift).min(8))?) << shift;
            }
            let z = packed % u64::from(sizes[2]);
            packed /= u64::from(sizes[2]);
            let y = packed % u64::from(sizes[1]);
            let x = packed / u64::from(sizes[1]);
            if x >= u64::from(sizes[0]) {
                return Err(invalid("Invalid XTC packed coordinate."));
            }
            return Ok([x as u32, y as u32, z as u32]);
        }
        let mut packed = 0_u128;
        for shift in (0..count).step_by(8) {
            packed |= u128::from(self.read((count - shift).min(8))?) << shift;
        }
        let z = packed % u128::from(sizes[2]);
        packed /= u128::from(sizes[2]);
        let y = packed % u128::from(sizes[1]);
        let x = packed / u128::from(sizes[1]);
        if x >= u128::from(sizes[0]) {
            return Err(invalid("Invalid XTC packed coordinate."));
        }
        Ok([x as u32, y as u32, z as u32])
    }
}

#[derive(Default)]
struct BitWriter {
    bytes: Vec<u8>,
    word: u64,
    waiting: u32,
}

impl BitWriter {
    fn len_bits(&self) -> u64 {
        self.bytes.len() as u64 * 8 + u64::from(self.waiting)
    }

    fn write(&mut self, count: u32, value: u32) {
        self.word = (self.word << count) | u64::from(value);
        self.waiting += count;
        while self.waiting >= 8 {
            self.waiting -= 8;
            self.bytes.push((self.word >> self.waiting) as u8);
        }
    }

    fn write_radices(&mut self, count: u32, sizes: [u32; 3], values: [u32; 3]) {
        let packed = (u128::from(values[0]) * u128::from(sizes[1]) + u128::from(values[1]))
            * u128::from(sizes[2])
            + u128::from(values[2]);
        for shift in (0..count).step_by(8) {
            self.write((count - shift).min(8), ((packed >> shift) & 255) as u32);
        }
    }

    fn finish(mut self) -> Vec<u8> {
        if self.waiting != 0 {
            self.bytes.push((self.word << (8 - self.waiting)) as u8);
        }
        self.bytes
    }
}

fn minimum_radix(from: [i32; 3], to: [i32; 3]) -> u32 {
    // For radix s the representable deltas are [-floor(s/2), ceil(s/2)-1].
    from.into_iter()
        .zip(to)
        .map(|(a, b)| {
            let delta = i64::from(b) - i64::from(a);
            (2 * delta.unsigned_abs() + u64::from(delta >= 0)) as u32
        })
        .max()
        .unwrap()
}

fn run_length(points: &[[i32; 3]], index: usize, absolute_bits: u32, previous: usize) -> usize {
    if points.len() < 2 || index as u32 > absolute_bits {
        return 0;
    }
    let size = RADIX[index - FIRST_RADIX];
    if minimum_radix(points[1], points[0]) > size {
        return 0;
    }

    // The decoder emits the first pair in reverse order. Predict from the
    // same sequence it will use: second, first, then the remaining atoms.
    let mut count = 1;
    let mut last = points[0];
    for &point in points[2..].iter().take(MAX_RUN - 1) {
        if minimum_radix(last, point) > size {
            break;
        }
        count += 1;
        last = point;
    }
    let command_bits = if count == previous { 0 } else { 5 };
    let savings = count as u32 * (absolute_bits + 1 - index as u32);
    if savings > command_bits {
        count
    } else {
        0
    }
}

fn estimate_bits(
    mut points: &[[i32; 3]],
    index: usize,
    absolute_bits: u32,
    mut previous: usize,
) -> u32 {
    let mut total = 0;
    while !points.is_empty() {
        let run = run_length(points, index, absolute_bits, previous);
        total +=
            absolute_bits + 1 + run as u32 * index as u32 + if run != previous { 5 } else { 0 };
        points = &points[1 + run..];
        previous = run;
    }
    total
}

fn encode_absolute(coding: Coding, points: &[[i32; 3]]) -> (usize, Encoding, Vec<u8>) {
    let mut bits = BitWriter::default();
    for &point in points {
        coding.write(&mut bits, point);
        bits.write(1, 0);
    }
    (FIRST_RADIX, Encoding::Absolute, bits.finish())
}

fn compress(coding: Coding, mut points: &[[i32; 3]]) -> (usize, Encoding, Vec<u8>) {
    let absolute_bits = coding.absolute_bits();
    let total_absolute_bits = points.len() as u64 * u64::from(absolute_bits + 1);
    let stop = (FIRST_RADIX + RADIX.len() - 1).min(absolute_bits as usize);
    if stop < FIRST_RADIX {
        return encode_absolute(coding, points);
    }
    let sample = &points[..points.len().min(RADIX_SAMPLE)];
    let initial = (FIRST_RADIX..=stop)
        .min_by_key(|&index| estimate_bits(sample, index, absolute_bits, 0))
        .unwrap_or(FIRST_RADIX);

    let original = points;
    let mut bits = BitWriter::default();
    let mut index = initial;
    let mut previous = 0;
    let mut used_deltas = false;
    while !points.is_empty() {
        let run = run_length(points, index, absolute_bits, previous);
        let remaining = &points[1 + run..];
        let sample = &remaining[..remaining.len().min(RADIX_LOOKAHEAD)];
        let next = [index, index.saturating_sub(1), index + 1]
            .into_iter()
            .filter(|candidate| *candidate == index || (FIRST_RADIX..=stop).contains(candidate))
            .min_by_key(|&candidate| {
                let change_cost = if candidate != index && run == previous {
                    5
                } else {
                    0
                };
                estimate_bits(sample, candidate, absolute_bits, run) + change_cost
            })
            .unwrap();
        let change = next as isize - index as isize;
        let anchor = points[usize::from(run > 0)];
        coding.write(&mut bits, anchor);
        if run != previous || change != 0 {
            bits.write(1, 1);
            bits.write(5, (3 * run) as u32 + (change + 1) as u32);
        } else {
            bits.write(1, 0);
        }
        if run != 0 {
            used_deltas = true;
            let size = RADIX[index - FIRST_RADIX];
            let mut last = anchor;
            for point in std::iter::once(&points[0]).chain(&points[2..1 + run]) {
                let offsets = std::array::from_fn(|axis| {
                    (i64::from(point[axis]) - i64::from(last[axis]) + i64::from(size / 2)) as u32
                });
                bits.write_radices(index as u32, [size; 3], offsets);
                last = *point;
            }
        }
        if bits.len_bits() > total_absolute_bits {
            break;
        }
        previous = run;
        index = next;
        points = remaining;
    }
    if used_deltas && bits.len_bits() < total_absolute_bits {
        return (initial, Encoding::Differential, bits.finish());
    }
    if !used_deltas && bits.len_bits() == total_absolute_bits {
        return (initial, Encoding::Absolute, bits.finish());
    }

    // A trajectory can contain discontinuities or sparse atom selections.
    // Store absolute coordinates whenever the differential stream is larger.
    drop(bits);
    encode_absolute(coding, original)
}

#[derive(Debug, PartialEq, Eq)]
pub enum Encoding {
    Raw,
    Absolute,
    Differential,
}

#[derive(Clone, Copy)]
pub struct Header {
    pub n_atoms: usize,
    pub step: i32,
    pub time: f32,
    pub cell: [f32; 9],
    pub precision: Option<f32>,
    compressed: Option<(Coding, usize)>,
    payload: u64,
}

fn read_header(reader: &mut impl Read) -> io::Result<Header> {
    let magic = read_i32(reader)?;
    if magic != CLASSIC && magic != EXTENDED {
        return Err(invalid("Unrecognized XTC structure header."));
    }
    let count = read_i32(reader)?;
    if count <= 0 || (magic == CLASSIC && count as usize > CLASSIC_ATOM_LIMIT) {
        return Err(invalid("Invalid XTC atom count."));
    }
    let n_atoms = count as usize;
    let step = read_i32(reader)?;
    let time = read_f32(reader)?;
    let mut cell = [0.0; 9];
    for value in &mut cell {
        *value = read_f32(reader)?;
    }
    if read_i32(reader)? != count {
        return Err(invalid(
            "XTC coordinate count differs from the structure header.",
        ));
    }
    let (precision, compressed, payload) = if count <= 9 {
        (None, None, 12 * u64::from(count as u32))
    } else {
        let precision = read_f32(reader)?;
        if !precision.is_finite() || !precision.recip().is_finite() || precision <= 0.0 {
            return Err(invalid("Invalid XTC precision."));
        }
        let mut minima = [0; 3];
        let mut maxima = [0; 3];
        for value in minima.iter_mut().chain(&mut maxima) {
            *value = read_i32(reader)?;
        }
        let coding = Coding::new(minima, maxima)?;
        let differential = read_i32(reader)? as usize;
        radix(differential)?;
        let length = if magic == CLASSIC {
            i64::from(read_i32(reader)?)
        } else {
            let mut bytes = [0; 8];
            reader.read_exact(&mut bytes)?;
            i64::from_be_bytes(bytes)
        };
        if !(((i64::from(count) + 3) / 4)..=((102 * i64::from(count) + 7) / 8)).contains(&length) {
            return Err(invalid("Invalid XTC compressed payload length."));
        }
        (Some(precision), Some((coding, differential)), length as u64)
    };
    Ok(Header {
        n_atoms,
        step,
        time,
        cell,
        precision,
        compressed,
        payload,
    })
}

pub fn index(reader: &mut (impl Read + Seek), size: u64) -> io::Result<(usize, Vec<u64>)> {
    let mut offsets = Vec::new();
    let mut n_atoms = 0;
    let mut offset = 0;
    reader.seek(SeekFrom::Start(0))?;
    while offset < size {
        let header = read_header(reader)?;
        if offsets.is_empty() {
            n_atoms = header.n_atoms;
        } else if header.n_atoms != n_atoms {
            return Err(invalid("XTC atom count changes between structures."));
        }
        offsets.push(offset);
        offset = reader.stream_position()? + header.payload + padding(header.payload);
        if offset > size {
            return Err(truncated());
        }
        reader.seek(SeekFrom::Start(offset))?;
    }
    Ok((n_atoms, offsets))
}

pub fn decode_at(
    reader: &mut (impl Read + Seek),
    offset: u64,
    expected_atoms: usize,
    scratch: &mut Vec<u8>,
    mut receive: impl FnMut([f32; 3]),
) -> io::Result<Header> {
    let header = header_at(reader, offset, expected_atoms)?;
    if let Some((coding, mut differential)) = header.compressed {
        let length =
            usize::try_from(header.payload).map_err(|_| invalid("XTC payload is too large."))?;
        scratch
            .try_reserve(length.saturating_sub(scratch.len()))
            .map_err(io::Error::other)?;
        scratch.resize(length, 0);
        reader.read_exact(scratch)?;
        let mut bits = BitReader {
            input: scratch,
            word: 0,
            available: 0,
        };
        let inverse = header.precision.unwrap().recip();
        let mut emit = |position: [i32; 3]| receive(position.map(|value| value as f32 * inverse));
        let mut remaining = header.n_atoms;
        let mut run = 0;
        while remaining != 0 {
            let mut previous = coding.read(&mut bits)?;
            let mut change = 0;
            if bits.read(1)? != 0 {
                let command = bits.read(5)?;
                run = (command / 3) as usize;
                change = (command % 3) as isize - 1;
            }
            if run >= remaining {
                return Err(invalid("XTC differential run exceeds the atom axis."));
            }
            if run == 0 {
                emit(previous);
            } else {
                let size = radix(differential)?;
                for atom in 0..run {
                    let delta = bits.read_radices(differential as u32, [size; 3])?;
                    let mut position = previous;
                    for axis in 0..3 {
                        position[axis] = previous[axis]
                            .checked_add(delta[axis] as i32 - size as i32 / 2)
                            .ok_or_else(|| invalid("XTC differential coordinate overflow."))?;
                    }
                    if atom == 0 {
                        // The first differential coordinate precedes the absolute anchor on the atom axis.
                        emit(position);
                        emit(previous);
                    } else {
                        emit(position);
                    }
                    previous = position;
                }
            }
            remaining -= 1 + run;
            differential = differential.wrapping_add_signed(change);
            radix(differential)?;
        }
    } else {
        for _ in 0..header.n_atoms {
            receive([read_f32(reader)?, read_f32(reader)?, read_f32(reader)?]);
        }
    }
    Ok(header)
}

pub fn header_at(
    reader: &mut (impl Read + Seek),
    offset: u64,
    expected_atoms: usize,
) -> io::Result<Header> {
    reader.seek(SeekFrom::Start(offset))?;
    let header = read_header(reader)?;
    if header.n_atoms != expected_atoms {
        return Err(invalid("XTC atom count changes between structures."));
    }
    Ok(header)
}

pub fn encode(
    writer: &mut impl Write,
    positions: &[[f64; 3]],
    step: i32,
    time: f32,
    cell: &[f32; 9],
    precision: f32,
) -> io::Result<Encoding> {
    if positions.is_empty()
        || positions.len() > i32::MAX as usize
        || !time.is_finite()
        || !cell.iter().all(|x| x.is_finite())
        || !precision.is_finite()
        || precision <= 0.0
        || !precision.recip().is_finite()
    {
        return Err(invalid("Invalid XTC coordinates or structure metadata."));
    }
    let count = positions.len() as i32;
    let mut compressed = None;
    if count > 9 {
        let mut quantized = Vec::new();
        quantized
            .try_reserve_exact(positions.len())
            .map_err(io::Error::other)?;
        let mut minima = [i32::MAX; 3];
        let mut maxima = [i32::MIN; 3];
        let lower = f64::from(i32::MIN) - 0.5;
        let upper = f64::from(i32::MAX) + 0.5;
        for position in positions {
            let mut integer = [0; 3];
            for axis in 0..3 {
                let scaled = position[axis] * f64::from(precision);
                if !(lower < scaled && scaled < upper) {
                    return Err(invalid(
                        "XTC coordinate is out of range at the requested precision.",
                    ));
                }
                // Compare the remainder directly to preserve values just below a tie.
                let truncated = scaled as i32;
                let fraction = scaled - f64::from(truncated);
                let adjustment = i32::from(fraction >= 0.5) - i32::from(fraction <= -0.5);
                integer[axis] = truncated + adjustment;
                minima[axis] = minima[axis].min(integer[axis]);
                maxima[axis] = maxima[axis].max(integer[axis]);
            }
            quantized.push(integer);
        }
        let coding = Coding::new(minima, maxima)?;
        let (radix, encoding, bytes) = compress(coding, &quantized);
        compressed = Some((minima, maxima, radix, encoding, bytes));
    } else if !positions.iter().flatten().all(|&x| (x as f32).is_finite()) {
        return Err(invalid(
            "An XTC coordinate is outside finite single precision.",
        ));
    }
    let extended = positions.len() > CLASSIC_ATOM_LIMIT
        || compressed
            .as_ref()
            .is_some_and(|(_, _, _, _, bytes)| bytes.len() > i32::MAX as usize);
    writer.write_all(&(if extended { EXTENDED } else { CLASSIC }).to_be_bytes())?;
    writer.write_all(&count.to_be_bytes())?;
    writer.write_all(&step.to_be_bytes())?;
    writer.write_all(&time.to_be_bytes())?;
    for value in cell {
        writer.write_all(&value.to_be_bytes())?;
    }
    writer.write_all(&count.to_be_bytes())?;
    if let Some((minima, maxima, radix, encoding, bytes)) = compressed {
        writer.write_all(&precision.to_be_bytes())?;
        for value in minima.into_iter().chain(maxima) {
            writer.write_all(&value.to_be_bytes())?;
        }
        writer.write_all(&(radix as i32).to_be_bytes())?;
        if extended {
            writer.write_all(&(bytes.len() as i64).to_be_bytes())?;
        } else {
            writer.write_all(&(bytes.len() as i32).to_be_bytes())?;
        }
        writer.write_all(&bytes)?;
        writer.write_all(&[0; 3][..padding(bytes.len() as u64) as usize])?;
        Ok(encoding)
    } else {
        for &value in positions.iter().flatten() {
            writer.write_all(&(value as f32).to_be_bytes())?;
        }
        Ok(Encoding::Raw)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    #[test]
    fn decodes_compressed_legacy_trajectory_and_extended_header() {
        let source = include_bytes!("../../molsysmt/data/xtc/md_1u19.xtc");
        let (n, offsets) = index(&mut Cursor::new(source), source.len() as u64).unwrap();
        assert_eq!((n, offsets.len()), (5547, 51));
        let mut first = Vec::new();
        let header = decode_at(&mut Cursor::new(source), 0, n, &mut Vec::new(), |x| {
            first.push(x)
        })
        .unwrap();
        assert_eq!(first.len(), n);
        assert_eq!(
            (header.step, header.time, header.precision),
            (0, 0.0, Some(1000.0))
        );
        let end = offsets[1] as usize;
        let mut extended = EXTENDED.to_be_bytes().to_vec();
        extended.extend_from_slice(&source[4..88]);
        let size = i32::from_be_bytes(source[88..92].try_into().unwrap());
        extended.extend_from_slice(&i64::from(size).to_be_bytes());
        extended.extend_from_slice(&source[92..end]);
        let (_, offsets) = index(&mut Cursor::new(&extended), extended.len() as u64).unwrap();
        assert_eq!(offsets, [0]);
        let mut again = Vec::new();
        decode_at(&mut Cursor::new(&extended), 0, n, &mut Vec::new(), |x| {
            again.push(x)
        })
        .unwrap();
        assert_eq!(first, again);
        assert!(index(
            &mut Cursor::new(&extended[..extended.len() - 1]),
            (extended.len() - 1) as u64
        )
        .is_err());
    }

    #[test]
    fn writes_small_and_compressed_structures_from_native_axes() {
        let coords: Vec<_> = (0..18).map(|i| [f64::from(i) * 0.002, -0.1, 0.2]).collect();
        let mut payload = Vec::new();
        let box_vectors = [3.0, 0.0, 0.0, 0.25, 4.0, 0.0, 0.125, 0.5, 5.0];
        for selected in [&coords[..3], &coords[..]] {
            payload.clear();
            encode(&mut payload, selected, -7, 0.125, &box_vectors, 2500.0).unwrap();
            let (atoms, offsets) = index(&mut Cursor::new(&payload), payload.len() as u64).unwrap();
            assert_eq!(atoms, selected.len());
            let mut decoded = Vec::new();
            let header = decode_at(
                &mut Cursor::new(&payload),
                offsets[0],
                atoms,
                &mut Vec::new(),
                |x| decoded.push(x),
            )
            .unwrap();
            assert_eq!(header.step, -7);
            assert_eq!(header.time, 0.125);
            assert_eq!(header.cell, box_vectors);
            for (decoded, input) in decoded.iter().flatten().zip(selected.iter().flatten()) {
                assert!((f64::from(*decoded) - input).abs() <= 1e-7);
            }
        }
    }

    #[test]
    fn compressed_coordinates_round_half_away_from_zero_within_i32_bounds() {
        let low = f64::from(i32::MIN) - 0.5;
        let high = f64::from(i32::MAX) + 0.5;
        let half = 0.5_f64;
        for value in [
            half.next_down(),
            half,
            half.next_up(),
            -half.next_down(),
            -half,
            -half.next_up(),
            low.next_up(),
            high.next_down(),
        ] {
            let mut file = Vec::new();
            encode(&mut file, &[[value; 3]; 10], 0, 0.0, &[0.0; 9], 1.0).unwrap();
            let (coding, _) = read_header(&mut Cursor::new(file))
                .unwrap()
                .compressed
                .unwrap();
            assert_eq!(coding.minima, [value.round() as i32; 3]);
        }

        for value in [low, high, f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
            let mut file = Vec::new();
            let error = encode(&mut file, &[[value; 3]; 10], 0, 0.0, &[0.0; 9], 1.0).unwrap_err();
            assert_eq!(error.kind(), io::ErrorKind::InvalidData);
            assert!(file.is_empty());
        }
    }

    #[test]
    fn preserves_atom_order_for_differential_and_absolute_streams() {
        let grouped: Vec<_> = (0..30)
            .map(|index| {
                let group = (index / 3) as f64;
                let local = (index % 3) as f64 / 64.0;
                [group + local, group / 8.0 + local, -group / 4.0 + local]
            })
            .collect();
        for (points, expected) in [
            (&grouped[..3], Encoding::Raw),
            (&[[2., 2., 2.]; 18][..], Encoding::Absolute),
            (&grouped[..], Encoding::Differential),
        ] {
            let mut file = Vec::new();
            let encoding = encode(&mut file, points, 17, 1.5, &[0.0; 9], 1024.0).unwrap();
            assert_eq!(encoding, expected);
            let mut decoded = Vec::new();
            decode_at(
                &mut Cursor::new(file),
                0,
                points.len(),
                &mut Vec::new(),
                |point| decoded.push(point.map(f64::from)),
            )
            .unwrap();
            assert_eq!(decoded, points);
        }
    }
}
