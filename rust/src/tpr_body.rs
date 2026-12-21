//! Structural projection of the compact GROMACS TPX body, versions 133–138.
//!
//! The versioned layouts are documented by the GROMACS TPX serializer and
//! interaction-function enumeration. Parameter widths are used only to reach
//! later fields. This module does not deserialize a simulation input record.

use std::io::{self, Read, Seek, SeekFrom};

use crate::tpr::{self, invalid, Header};

const FIRST_VERSION: i32 = 133;
const LAST_VERSION: i32 = 138;
const MARTINI_B_STATE: i32 = 134;
const NNP_ENERGY_SLOT: i32 = 137;
const INTERACTION_FUNCTIONS: usize = 95;
const SIMULATION_GROUP_TYPES: usize = 10;

struct Body<'a, R> {
    reader: &'a mut R,
    remaining: u64,
    precision: usize,
    version: i32,
}

impl<R: Read + Seek> Body<'_, R> {
    fn take(&mut self, size: usize) -> io::Result<()> {
        self.remaining = self.remaining.checked_sub(size as u64).ok_or_else(|| {
            io::Error::new(io::ErrorKind::UnexpectedEof, "TPR field exceeds the body.")
        })?;
        Ok(())
    }

    fn skip(&mut self, count: usize, width: usize) -> io::Result<()> {
        let size = count
            .checked_mul(width)
            .ok_or_else(|| invalid("TPR field size overflow."))?;
        let offset = i64::try_from(size).map_err(|_| invalid("TPR field size overflow."))?;
        self.take(size)?;
        self.reader.seek_relative(offset)
    }

    fn int(&mut self) -> io::Result<i32> {
        self.take(4)?;
        tpr::int(self.reader)
    }

    fn u64(&mut self) -> io::Result<u64> {
        self.take(8)?;
        let mut bytes = [0; 8];
        self.reader.read_exact(&mut bytes)?;
        Ok(u64::from_be_bytes(bytes))
    }

    fn byte(&mut self) -> io::Result<u8> {
        self.take(1)?;
        let mut byte = [0];
        self.reader.read_exact(&mut byte)?;
        Ok(byte[0])
    }

    fn count(&mut self, min_width: usize) -> io::Result<usize> {
        let count = usize::try_from(self.int()?).map_err(|_| invalid("Negative TPR count."))?;
        if count as u64 > self.remaining / min_width as u64 {
            return Err(invalid("TPR count exceeds the remaining body."));
        }
        Ok(count)
    }

    fn index(&mut self, size: usize) -> io::Result<usize> {
        let value = self.int()?;
        if value < 0 || value as usize >= size {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                format!("TPR index {value} is outside the declared axis of length {size}."),
            ));
        }
        Ok(value as usize)
    }

    fn string(&mut self) -> io::Result<String> {
        let length =
            usize::try_from(self.u64()?).map_err(|_| invalid("TPR string is too long."))?;
        self.take(length)?;
        let mut bytes = Vec::new();
        bytes.try_reserve_exact(length).map_err(io::Error::other)?;
        bytes.resize(length, 0);
        self.reader.read_exact(&mut bytes)?;
        String::from_utf8(bytes).map_err(io::Error::other)
    }

    fn vectors(&mut self, count: usize) -> io::Result<Vec<f64>> {
        let values = count
            .checked_mul(3)
            .ok_or_else(|| invalid("TPR vector axis overflow."))?;
        let bytes = values
            .checked_mul(self.precision)
            .ok_or_else(|| invalid("TPR vector size overflow."))?;
        self.take(bytes)?;
        let mut output = Vec::new();
        output.try_reserve_exact(values).map_err(io::Error::other)?;
        for _ in 0..values {
            output.push(tpr::real(self.reader, self.precision)?);
        }
        Ok(output)
    }

    fn skip_force_field(&mut self) -> io::Result<usize> {
        let _atom_types = self.int()?;
        let count = self.count(4)?;
        let kinds = (0..count)
            .map(|_| self.int())
            .collect::<io::Result<Vec<_>>>()?;
        self.skip(1, 8 + self.precision)?; // Repulsion exponent, fudgeQQ.
        for kind in kinds {
            // Each entry counts values in the serialized interaction parameter
            // record, independently of the arity of a topology interaction.
            let (reals, integers) = match kind {
                4 | 28..=30 | 65 => (0, 0),
                48 | 66 | 67 => (1, 0),
                6 | 37 | 62..=64 | 68..=70 => (2, 0),
                3 | 14 | 38 | 50 | 51 | 71..=73 => (3, 0),
                0 | 1 | 5 | 10 | 11 | 13 | 15 | 24 | 33 | 36 => (4, 0),
                12 | 21 => (
                    if self.version >= MARTINI_B_STATE {
                        4
                    } else {
                        2
                    },
                    0,
                ),
                35 => (5, 0),
                2 | 17 | 49 | 60 => (6, 0),
                9 | 16 => (8, 0),
                22 => (
                    if self.version >= MARTINI_B_STATE {
                        12
                    } else {
                        6
                    },
                    0,
                ),
                20 | 23 | 52 => (12, 0),
                7 | 8 | 18 | 26 => (2, 1),
                19 | 25 | 58 | 59 => (4, 1),
                27 => (0, 2),
                53 => (5, 1),
                54 => (4, 2),
                56 => (3, 3),
                74 => (1, 1),
                _ => {
                    return Err(io::Error::new(
                        io::ErrorKind::InvalidData,
                        format!(
                            "Unsupported TPR parameter function {kind} in version {}.",
                            self.version
                        ),
                    ))
                }
            };
            self.skip(1, reals * self.precision + integers * 4)?;
        }
        Ok(count)
    }

    fn bonds(&mut self, atom_count: usize, parameter_count: usize) -> io::Result<Vec<[usize; 2]>> {
        let mut bonds = Vec::new();
        for kind in 0..INTERACTION_FUNCTIONS {
            if kind == 78 && self.version < NNP_ENERGY_SLOT {
                continue;
            }
            let count = self.count(4)?;
            // The GROMACS chemical-bond flags identify compiled chemical edges.
            // SETTLE describes O–H connectivity plus a non-bonded H–H distance.
            let arity = match kind {
                0..=4 | 6 | 7 | 62 => 2,
                64 => 3,
                _ => {
                    self.skip(count, 4)?;
                    continue;
                }
            };
            if count % (arity + 1) != 0 {
                return Err(invalid("TPR bond list has an incomplete interaction."));
            }
            for _ in 0..count / (arity + 1) {
                let parameter = self.int()?;
                // ConnectBonds generated by the QM/NNP preprocessor may
                // use -1 because these edges carry no interaction parameter.
                if !(kind == 4 && parameter == -1)
                    && (parameter < 0 || parameter as usize >= parameter_count)
                {
                    return Err(invalid(
                        "TPR chemical edge references an invalid parameter.",
                    ));
                }
                let first = self.index(atom_count)?;
                for _ in 1..arity {
                    let other = self.index(atom_count)?;
                    if first == other {
                        return Err(invalid("TPR chemical bond repeats a particle."));
                    }
                    bonds.push([first.min(other), first.max(other)]);
                }
            }
        }
        Ok(bonds)
    }
}

struct MoleculeType {
    name: usize,
    atom_names: Vec<usize>,
    atomic_numbers: Vec<i32>,
    atom_groups: Vec<usize>,
    group_names: Vec<usize>,
    group_ids: Vec<String>,
    bonds: Vec<[usize; 2]>,
}

impl MoleculeType {
    fn read<R: Read + Seek>(
        body: &mut Body<'_, R>,
        symbols: usize,
        parameter_count: usize,
    ) -> io::Result<Self> {
        let name = body.index(symbols)?;
        let atom_count = body.count(body.precision * 4 + 16)?;
        let group_count = body.count(9)?;
        if atom_count == 0 || group_count == 0 || group_count > atom_count {
            return Err(invalid("Invalid TPR molecule type axis."));
        }
        let mut atom_groups = Vec::with_capacity(atom_count);
        let mut atomic_numbers = Vec::with_capacity(atom_count);
        for _ in 0..atom_count {
            body.skip(1, 4 * body.precision + 8)?; // A/B masses and charges, types, particle kind.
            atom_groups.push(body.index(group_count)?);
            atomic_numbers.push(body.int()?);
        }
        let atom_names = (0..atom_count)
            .map(|_| body.index(symbols))
            .collect::<io::Result<_>>()?;
        body.skip(atom_count, 8)?; // A/B force-field atom type symbols.
        let mut group_names = Vec::with_capacity(group_count);
        let mut group_ids = Vec::with_capacity(group_count);
        for _ in 0..group_count {
            group_names.push(body.index(symbols)?);
            let mut label = body.int()?.to_string();
            match body.byte()? {
                0 | b' ' => {}
                insertion if insertion.is_ascii_graphic() => label.push(char::from(insertion)),
                _ => return Err(invalid("Invalid TPR group insertion code.")),
            }
            group_ids.push(label);
        }
        let bonds = body.bonds(atom_count, parameter_count)?;
        let charge_groups = body.count(4)?;
        body.skip(charge_groups + 1, 4)?;
        let exclusion_lists = body.count(4)?;
        let exclusion_entries = body.count(4)?;
        body.skip(exclusion_lists + 1, 4)?;
        body.skip(exclusion_entries, 4)?;
        Ok(Self {
            name,
            atom_names,
            atomic_numbers,
            atom_groups,
            group_names,
            group_ids,
            bonds,
        })
    }
}

#[derive(Default)]
pub struct Inventory {
    pub symbols: Vec<String>,
    pub system_name: usize,
    pub atom_names: Vec<usize>,
    pub atomic_numbers: Vec<i32>,
    pub atom_groups: Vec<usize>,
    pub group_names: Vec<usize>,
    pub group_ids: Vec<String>,
    pub group_molecules: Vec<usize>,
    pub molecule_names: Vec<usize>,
    pub bonds: Vec<[usize; 2]>,
}

fn read_inventory<R: Read + Seek>(
    body: &mut Body<'_, R>,
    atom_count: usize,
    expand: bool,
) -> io::Result<Option<Inventory>> {
    let symbol_count = body.count(8)?;
    let symbols = (0..symbol_count)
        .map(|_| body.string())
        .collect::<io::Result<_>>()?;
    let system_name = body.index(symbol_count)?;
    let parameters = body.skip_force_field()?;
    let n_types = body.count(12)?;
    let types = (0..n_types)
        .map(|_| MoleculeType::read(body, symbol_count, parameters))
        .collect::<io::Result<Vec<_>>>()?;
    let n_blocks = body.count(20)?;
    let mut inventory = Inventory {
        symbols,
        system_name,
        ..Default::default()
    };
    let mut expanded_atoms = 0;
    for _ in 0..n_blocks {
        let molecule = &types[body.index(n_types)?];
        // Repetition count is independent of bytes remaining in the file.
        let copies =
            usize::try_from(body.int()?).map_err(|_| invalid("Negative TPR molecule count."))?;
        let width = molecule.atom_names.len();
        let declared_width = body.int()?;
        if declared_width != width as i32 || copies > (atom_count - expanded_atoms) / width {
            return Err(invalid(
                "TPR molecule block disagrees with the declared particle count.",
            ));
        }
        for _ in 0..2 {
            let references = body.count(3 * body.precision)?;
            body.skip(references, 3 * body.precision)?;
        }
        let new_atoms = copies * width;
        expanded_atoms += new_atoms;
        if !expand {
            continue;
        }
        inventory
            .atom_names
            .try_reserve(new_atoms)
            .map_err(io::Error::other)?;
        inventory
            .atomic_numbers
            .try_reserve(new_atoms)
            .map_err(io::Error::other)?;
        inventory
            .atom_groups
            .try_reserve(new_atoms)
            .map_err(io::Error::other)?;
        let new_groups = copies * molecule.group_ids.len();
        inventory
            .group_names
            .try_reserve(new_groups)
            .map_err(io::Error::other)?;
        inventory
            .group_ids
            .try_reserve(new_groups)
            .map_err(io::Error::other)?;
        inventory
            .group_molecules
            .try_reserve(new_groups)
            .map_err(io::Error::other)?;
        inventory
            .molecule_names
            .try_reserve(copies)
            .map_err(io::Error::other)?;
        for _ in 0..copies {
            let atom_offset = inventory.atom_names.len();
            let group_offset = inventory.group_names.len();
            let molecule_index = inventory.molecule_names.len();
            inventory.molecule_names.push(molecule.name);
            inventory.atom_names.extend(&molecule.atom_names);
            inventory.atomic_numbers.extend(&molecule.atomic_numbers);
            inventory.atom_groups.extend(
                molecule
                    .atom_groups
                    .iter()
                    .map(|index| index + group_offset),
            );
            inventory.group_names.extend(&molecule.group_names);
            inventory
                .group_ids
                .extend(molecule.group_ids.iter().cloned());
            inventory.group_molecules.extend(std::iter::repeat_n(
                molecule_index,
                molecule.group_ids.len(),
            ));
            inventory.bonds.extend(
                molecule
                    .bonds
                    .iter()
                    .map(|pair| pair.map(|atom| atom + atom_offset)),
            );
        }
    }
    if expanded_atoms != atom_count || body.int()? != atom_count as i32 {
        return Err(invalid("TPR topology atom counts disagree."));
    }
    match body.byte()? {
        0 => {}
        1 => {
            let bonds = body.bonds(atom_count, parameters)?;
            if expand {
                inventory.bonds.extend(bonds);
            }
        }
        _ => return Err(invalid("Invalid TPR intermolecular topology flag.")),
    }
    inventory.bonds.sort_unstable();
    inventory.bonds.dedup();
    let grids = body.count(1)?;
    let spacing = body.count(1)?;
    let cells = grids
        .checked_mul(spacing)
        .and_then(|n| n.checked_mul(spacing))
        .ok_or_else(|| invalid("TPR CMAP grid dimensions overflow."))?;
    body.skip(cells, 4 * body.precision)?;
    for _ in 0..SIMULATION_GROUP_TYPES {
        let groups = body.count(4)?;
        body.skip(groups, 4)?;
    }
    let names = body.count(4)?;
    body.skip(names, 4)?;
    for _ in 0..SIMULATION_GROUP_TYPES {
        let members = body.count(1)?;
        body.skip(members, 1)?;
    }
    let exclusions =
        usize::try_from(body.u64()?).map_err(|_| invalid("TPR exclusion count overflow."))?;
    body.skip(exclusions, 4)?;
    Ok(expand.then_some(inventory))
}

pub struct Projection {
    pub inventory: Option<Inventory>,
    pub coordinates: Option<Vec<f64>>,
    pub velocities: Option<Vec<f64>>,
}

pub fn supports(header: &Header) -> bool {
    header.body_size.is_some()
        && (FIRST_VERSION..=LAST_VERSION).contains(&header.version)
        && matches!(header.generation, 28 | 29)
        && header.tag == "release"
}

pub fn read<R: Read + Seek>(
    reader: &mut R,
    header: &Header,
    include_inventory: bool,
    include_vectors: bool,
) -> io::Result<Projection> {
    if !supports(header) {
        return Err(invalid("The native TPR body reader requires a release-tagged TPX version 133 through 138, generation 28 or 29."));
    }
    let remaining = header.body_size.unwrap();
    reader.seek(SeekFrom::Start(header.body_start))?;
    let mut body = Body {
        reader,
        remaining,
        precision: header.precision,
        version: header.version,
    };
    if header.box_vectors.is_some() {
        body.skip(27, body.precision)?;
    }
    body.skip(header.n_temperature_groups as usize, body.precision)?;
    let atom_count = header.n_atoms as usize;
    let inventory = if header.has_topology {
        read_inventory(&mut body, atom_count, include_inventory)?
    } else {
        None
    };
    let mut read_vectors = |present: bool| {
        if !present {
            return Ok(None);
        }
        if include_vectors {
            return body.vectors(atom_count).map(Some);
        }
        body.skip(atom_count, 3 * body.precision)?;
        Ok::<_, io::Error>(None)
    };
    let coordinates = read_vectors(header.has_coordinates)?;
    let velocities = read_vectors(header.has_velocities)?;
    if header.has_forces {
        body.skip(atom_count, 3 * body.precision)?;
    }
    if (body.remaining != 0) != header.has_input_record {
        return Err(invalid(
            "TPR remaining body disagrees with the input-record flag.",
        ));
    }
    Ok(Projection {
        inventory,
        coordinates,
        velocities,
    })
}
