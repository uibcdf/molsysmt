//! Mechanical terms representable on MolSysMT's original TPR particle axis.

use std::collections::{BTreeMap, BTreeSet};
use std::io;

use crate::tpr::invalid;

pub const BOND: usize = 0;
pub const ANGLE: usize = 10;
pub const PROPER: usize = 19;
pub const IMPROPER: usize = 25;
pub const LJ14: usize = 33;
pub const LJ_Q14: usize = 35;
pub const LJ: usize = 37;
pub const CONSTRAINT: usize = 62;
pub const CONSTRAINT_NO_COUPLING: usize = 63;
pub const SETTLE: usize = 64;

pub fn arity(kind: usize) -> Option<usize> {
    match kind {
        BOND | LJ14 | LJ_Q14 | CONSTRAINT | CONSTRAINT_NO_COUPLING => Some(2),
        ANGLE | SETTLE => Some(3),
        PROPER | IMPROPER => Some(4),
        _ => None,
    }
}

pub fn unsupported(term: impl std::fmt::Display) -> io::Error {
    io::Error::new(
        io::ErrorKind::Unsupported,
        format!("Unsupported compiled TPR mechanical model: {term}."),
    )
}

pub struct Parameter {
    pub kind: usize,
    pub values: [f64; 5],
    pub periodicity: i32,
}

pub struct ForceField {
    pub n_types: usize,
    pub repulsion: f64,
    pub fudge_qq: f64,
    pub parameters: Vec<Parameter>,
}

pub struct Particle {
    pub mass: f64,
    pub charge: f64,
    pub kind: usize,
}

pub struct Interaction {
    pub kind: usize,
    pub parameter: usize,
    pub atoms: [usize; 4],
}

#[derive(Default)]
pub struct Molecule {
    pub particles: Vec<Particle>,
    pub interactions: Vec<Interaction>,
    pub exclusions: BTreeMap<[usize; 2], u8>,
}

pub type Terms<const N: usize, const P: usize> = Vec<([usize; N], [f64; P])>;

#[derive(Default)]
pub struct Compiled {
    pub particles: Vec<[f64; 4]>,
    pub bonds: Terms<2, 2>,
    pub angles: Terms<3, 2>,
    pub torsions: Terms<4, 2>,
    pub periodicity: Vec<i32>,
    pub improper: Vec<bool>,
    pub exceptions: Terms<2, 3>,
    pub constraints: Terms<2, 1>,
    pub settle_terms: usize,
    pub molecule_types: usize,
    pub active_pairs: usize,
    pub zero_lj_particles: usize,
    pub pbc_code: i32,
}

fn lennard_jones(c6: f64, c12: f64) -> io::Result<[f64; 2]> {
    if c6 == 0.0 && c12 == 0.0 {
        return Ok([0.0, 0.0]);
    }
    let ratio = c12 / c6;
    let sigma = ratio.powf(1.0 / 6.0);
    let epsilon = (0.25 * c6) / ratio;
    if c6 > 0.0 && c12 > 0.0 && sigma.is_finite() && epsilon.is_finite() && epsilon > 0.0 {
        Ok([sigma, epsilon])
    } else {
        Err(unsupported(
            "Lennard-Jones coefficients outside the sigma/epsilon profile",
        ))
    }
}

fn lj_types(
    field: &ForceField,
    used: BTreeSet<usize>,
    precision: usize,
) -> io::Result<BTreeMap<usize, [f64; 2]>> {
    let n = field.n_types;
    if field.repulsion != 12.0 || n == 0 || n > field.parameters.len() / n {
        return Err(unsupported("Lennard-Jones 12-6 type matrix"));
    }
    let entry = |a, b| -> io::Result<[f64; 2]> {
        let parameter: &Parameter = &field.parameters[a * n + b];
        if parameter.kind != LJ {
            return Err(unsupported("non-Lennard-Jones type matrix"));
        }
        Ok([parameter.values[0], parameter.values[1]])
    };
    let mut types = BTreeMap::new();
    for &kind in &used {
        if kind >= n {
            return Err(invalid(
                "TPR particle type is outside the interaction matrix.",
            ));
        }
        let [c6, c12] = entry(kind, kind)?;
        types.insert(kind, lennard_jones(c6, c12)?);
    }
    let tolerance = 64.0
        * if precision == 4 {
            f32::EPSILON as f64
        } else {
            f64::EPSILON
        };
    for (&a, &[sigma_a, epsilon_a]) in &types {
        for (&b, &[sigma_b, epsilon_b]) in &types {
            let expected = if epsilon_a == 0.0 || epsilon_b == 0.0 {
                [0.0; 2]
            } else {
                let sigma6 = ((sigma_a + sigma_b) * 0.5).powi(6);
                let c6 = 4.0 * epsilon_a.sqrt() * epsilon_b.sqrt() * sigma6;
                [c6, c6 * sigma6]
            };
            if entry(a, b)?.iter().zip(expected).any(|(&actual, wanted)| {
                !actual.is_finite()
                    || !wanted.is_finite()
                    || (actual - wanted).abs() > tolerance * actual.abs().max(wanted.abs())
            }) {
                return Err(unsupported(
                    "type pair coefficients do not follow Lorentz-Berthelot mixing",
                ));
            }
        }
    }
    Ok(types)
}

fn endpoints<const N: usize>(atoms: [usize; 4]) -> [usize; N] {
    std::array::from_fn(|i| atoms[i])
}

fn compile_one(
    field: &ForceField,
    molecule: &Molecule,
    types: &BTreeMap<usize, [f64; 2]>,
) -> io::Result<Compiled> {
    let mut output = Compiled::default();
    output.particles = molecule
        .particles
        .iter()
        .map(|atom| {
            let [sigma, epsilon] = types[&atom.kind];
            [atom.mass, atom.charge, sigma, epsilon]
        })
        .collect();
    output.zero_lj_particles = output.particles.iter().filter(|row| row[3] == 0.0).count();
    if molecule.exclusions.values().any(|&mask| mask != 3) {
        return Err(invalid(
            "The TPR exclusion list is asymmetric or has duplicate rows.",
        ));
    }
    let mut pairs: BTreeMap<_, _> = molecule
        .exclusions
        .keys()
        .map(|&pair| (pair, None))
        .collect();
    let mut constraints = BTreeMap::new();
    let mut add_constraint = |a, b, distance: f64| -> io::Result<()> {
        let pair = [a, b];
        let [lo, hi] = if a < b { pair } else { [b, a] };
        if lo == hi || distance <= 0.0 || constraints.insert([lo, hi], [distance]).is_some() {
            return Err(invalid(
                "TPR distance constraint has an invalid target or duplicate endpoints.",
            ));
        }
        Ok(())
    };
    for term in &molecule.interactions {
        let parameter = &field.parameters[term.parameter];
        if parameter.kind != term.kind {
            return Err(invalid(
                "TPR interaction references a parameter for a different function.",
            ));
        }
        let [x, y, x_b, y_b, z] = parameter.values;
        if parameter.values.iter().any(|value| !value.is_finite()) {
            return Err(invalid("Nonfinite TPR interaction parameter."));
        }
        match term.kind {
            BOND | ANGLE | PROPER | IMPROPER | LJ14 if x != x_b || y != y_b => {
                return Err(unsupported("different A/B interaction parameters"));
            }
            CONSTRAINT | CONSTRAINT_NO_COUPLING if x != y => {
                return Err(unsupported("different A/B distance constraints"));
            }
            _ => {}
        }
        match term.kind {
            BOND => output.bonds.push((endpoints(term.atoms), [x, y])),
            ANGLE => output
                .angles
                .push((endpoints(term.atoms), [x.to_radians(), y])),
            PROPER | IMPROPER => {
                if parameter.periodicity <= 0 {
                    return Err(unsupported("nonpositive periodic torsion multiplicity"));
                }
                output.torsions.push((term.atoms, [x.to_radians(), y]));
                output.periodicity.push(parameter.periodicity);
                output.improper.push(term.kind == IMPROPER);
            }
            CONSTRAINT | CONSTRAINT_NO_COUPLING => {
                let [a, b] = endpoints(term.atoms);
                add_constraint(a, b, x)?;
            }
            SETTLE => {
                let [o, h1, h2] = endpoints(term.atoms);
                if y >= 2.0 * x {
                    return Err(invalid(
                        "TPR SETTLE targets do not form a nondegenerate triangle.",
                    ));
                }
                add_constraint(o, h1, x)?;
                add_constraint(o, h2, x)?;
                add_constraint(h1, h2, y)?;
                output.settle_terms += 1;
            }
            LJ14 | LJ_Q14 => {
                let [a, b] = endpoints(term.atoms);
                let pair = [a.min(b), a.max(b)];
                let (charge, c6, c12) = if term.kind == LJ_Q14 {
                    (x * y * x_b, y_b, z)
                } else {
                    (
                        field.fudge_qq
                            * molecule.particles[a].charge
                            * molecule.particles[b].charge,
                        x,
                        y,
                    )
                };
                let [sigma, epsilon] = lennard_jones(c6, c12)?;
                let entry = pairs.get_mut(&pair).ok_or_else(|| {
                    unsupported("listed pair has no exclusion from ordinary nonbonded calculation")
                })?;
                if !charge.is_finite() || entry.replace([charge, sigma, epsilon]).is_some() {
                    return Err(unsupported(
                        "duplicate listed pair or invalid charge product",
                    ));
                }
            }
            kind => return Err(unsupported(format!("interaction function {kind}"))),
        }
    }
    output.exceptions = pairs
        .into_iter()
        .map(|(pair, values)| (pair, values.unwrap_or([0.0; 3])))
        .collect();
    output.active_pairs = output
        .exceptions
        .iter()
        .filter(|(_, values)| values[0] != 0.0 || values[2] != 0.0)
        .count();
    output.constraints = constraints.into_iter().collect();
    Ok(output)
}

fn append_terms<const N: usize, const P: usize>(
    target: &mut Terms<N, P>,
    source: &Terms<N, P>,
    offset: usize,
) {
    target.extend(
        source
            .iter()
            .map(|&(atoms, values)| (atoms.map(|atom| atom + offset), values)),
    );
}

pub fn compile(
    field: ForceField,
    molecules: &[Molecule],
    blocks: &[(usize, usize)],
    precision: usize,
) -> io::Result<Compiled> {
    let used_molecules: BTreeSet<_> = blocks
        .iter()
        .filter(|(_, copies)| *copies != 0)
        .map(|&(index, _)| index)
        .collect();
    let used_types = used_molecules
        .iter()
        .flat_map(|&index| molecules[index].particles.iter().map(|atom| atom.kind))
        .collect();
    let types = lj_types(&field, used_types, precision)?;
    let mut templates = BTreeMap::new();
    for index in used_molecules {
        templates.insert(index, compile_one(&field, &molecules[index], &types)?);
    }
    let mut compiled = Compiled {
        molecule_types: templates.len(),
        ..Default::default()
    };
    for &(index, copies) in blocks {
        if copies == 0 {
            continue;
        }
        let molecule = &templates[&index];
        for _ in 0..copies {
            let offset = compiled.particles.len();
            compiled.particles.extend(&molecule.particles);
            append_terms(&mut compiled.bonds, &molecule.bonds, offset);
            append_terms(&mut compiled.angles, &molecule.angles, offset);
            append_terms(&mut compiled.torsions, &molecule.torsions, offset);
            append_terms(&mut compiled.exceptions, &molecule.exceptions, offset);
            append_terms(&mut compiled.constraints, &molecule.constraints, offset);
            compiled.periodicity.extend(&molecule.periodicity);
            compiled.improper.extend(&molecule.improper);
        }
        compiled.active_pairs += copies * molecule.active_pairs;
        compiled.zero_lj_particles += copies * molecule.zero_lj_particles;
        compiled.settle_terms += copies * molecule.settle_terms;
    }
    Ok(compiled)
}
