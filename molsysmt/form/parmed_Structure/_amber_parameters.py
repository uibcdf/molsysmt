"""Read an unconstrained, nonperiodic AMBER potential in the provider's atom order."""

from collections import Counter
from itertools import combinations
from math import isfinite, sqrt

import numpy as np
from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt.native import _particle_parameters

from ._mechanical import assigned_partial_charges

# Unrecognized flags can carry additional potential terms invisible in
# ParmEd's standard term lists. Extend this set only after reviewing them.
_REVIEWED_FLAGS = frozenset(
    """
    TITLE POINTERS ATOM_NAME CHARGE ATOMIC_NUMBER MASS ATOM_TYPE_INDEX
    NUMBER_EXCLUDED_ATOMS NONBONDED_PARM_INDEX RESIDUE_LABEL RESIDUE_POINTER
    BOND_FORCE_CONSTANT BOND_EQUIL_VALUE ANGLE_FORCE_CONSTANT ANGLE_EQUIL_VALUE
    DIHEDRAL_FORCE_CONSTANT DIHEDRAL_PERIODICITY DIHEDRAL_PHASE SCEE_SCALE_FACTOR
    SCNB_SCALE_FACTOR SOLTY LENNARD_JONES_ACOEF LENNARD_JONES_BCOEF
    BONDS_INC_HYDROGEN BONDS_WITHOUT_HYDROGEN ANGLES_INC_HYDROGEN
    ANGLES_WITHOUT_HYDROGEN DIHEDRALS_INC_HYDROGEN DIHEDRALS_WITHOUT_HYDROGEN
    EXCLUDED_ATOMS_LIST HBOND_ACOEF HBOND_BCOEF HBCUT AMBER_ATOM_TYPE
    TREE_CHAIN_CLASSIFICATION JOIN_ARRAY IROTAT RADIUS_SET RADII SCREEN IPOL
    RESIDUE_NUMBER RESIDUE_CHAINID RESIDUE_ICODE ATOM_ELEMENT ATOM_OCCUPANCY
    ATOM_BFACTOR ATOM_NUMBER
""".split()
)


class UnsupportedAmberTerm(ValueError):
    """Identify a rejected term family without recording raw provider data."""

    def __init__(self, family, message, **facts):
        super().__init__(message)
        self.family = family
        self.facts = facts


def _check_profile(parm):
    """Reject terms for which this reader cannot account."""
    from parmed.amber import AmberParm
    from parmed.topologyobjects import DihedralType, UnassignedAtomType

    if type(parm) is not AmberParm or not parm.atoms:
        raise ValueError("Supply a populated ParmEd AmberParm.")
    if parm.box is not None or parm.ptr("IFBOX"):
        raise UnsupportedAmberTerm(
            "periodic", "Only a nonperiodic AMBER potential is supported."
        )
    if parm.ptr("IFPERT") or parm.ptr("IFCAP") or parm.unknown_functional:
        raise UnsupportedAmberTerm(
            "potential", "Require known terms without perturbations or a solvent cap."
        )
    # A removed angle or an additional Fourier row need not change any
    # exclusions. Check the file inventory independently of the pair graph.
    if (
        len(parm.atoms) != parm.ptr("NATOM")
        or len(parm.bonds) != parm.ptr("NBONH") + parm.ptr("MBONA")
        or len(parm.angles) != parm.ptr("NTHETH") + parm.ptr("NTHETA")
        or len(parm.dihedrals) != parm.ptr("NPHIH") + parm.ptr("NPHIA")
    ):
        raise ValueError("AMBER term counts disagree with the stored inventory.")
    for name in (
        "adjusts",
        "rb_torsions",
        "urey_bradleys",
        "impropers",
        "cmaps",
        "trigonal_angles",
        "out_of_plane_bends",
        "pi_torsions",
        "stretch_bends",
        "torsion_torsions",
        "chiral_frames",
        "multipole_frames",
    ):
        if getattr(parm, name):
            raise UnsupportedAmberTerm(name, f"Unsupported ParmEd terms in {name}.")
    if (
        parm.nrexcl != 3
        or parm.combining_rule != "lorentz"
        or any(parm.parm_data.get("IPOL", ()))
        or "LENNARD_JONES_CCOEF" in parm.parm_data
    ):
        raise UnsupportedAmberTerm(
            "nonbonded",
            "Require additive 12–6 Lorentz-Berthelot parameters without pair overrides.",
        )
    flags = set(parm.flag_list)
    if len(flags) != len(parm.flag_list):
        raise ValueError("Repeated AMBER flags make the assignments ambiguous.")
    unknown = (flags | parm.parm_data.keys()) - _REVIEWED_FLAGS
    if unknown:
        raise UnsupportedAmberTerm(
            "unknown_flag", f"Unreviewed AMBER flags: {sorted(unknown)}."
        )
    for i, atom in enumerate(parm.atoms):
        if (
            atom.idx != i
            or atom.atomic_number <= 0
            or not atom.mass > 0
            or atom.children
        ):
            raise UnsupportedAmberTerm(
                "particles", "Require one massive particle per atom in ParmEd order."
            )
        # The public ParmEd properties can supply zero when these are missing.
        if (
            atom.atom_type is None
            or atom.atom_type is UnassignedAtomType
            or atom.atom_type.rmin is None
            or atom.atom_type.epsilon is None
        ):
            raise ValueError(f"Missing Lennard-Jones parameters on atom {i}.")
        if atom.epsilon_14 < 0 or atom.sigma_14 < 0:
            raise ValueError("Invalid AMBER 1–4 Lennard-Jones parameters.")
        if atom.atom_type.nbfix or atom.exclusion_partners:
            raise UnsupportedAmberTerm(
                "nonbonded",
                "Explicit pair overrides and additional exclusions are unsupported.",
            )
    for terms in (parm.bonds, parm.angles, parm.dihedrals):
        if any(term.type is None for term in terms):
            raise ValueError("Missing AMBER bonded parameters.")
    if any(type(t.type) is not DihedralType for t in parm.dihedrals):
        raise ValueError("Require individual Fourier terms in ParmEd order.")


def _indices(parm, name, arity):
    """Check packed AMBER assignments, preserving live values and row order."""
    # Each endpoint is a Cartesian offset. The two possible negative signs
    # on torsions mark a suppressed 1–4 pair and an improper, respectively.
    stored = Counter()
    for suffix in ("WITHOUT_HYDROGEN", "INC_HYDROGEN"):
        data = parm.parm_data.get(f"{name.upper()}_{suffix}", ())
        if len(data) % (arity + 1):
            raise ValueError(f"Malformed AMBER {name} inventory.")
        for start in range(0, len(data), arity + 1):
            *offsets, coefficient = data[start : start + arity + 1]
            flags = ()
            if arity == 4:
                flags = (offsets[2] < 0, offsets[3] < 0)
                offsets[2:] = map(abs, offsets[2:])
            stored[tuple(offsets), coefficient, flags] += 1

    rows = []
    types = getattr(parm, name[:-1] + "_types")
    for term in getattr(parm, name):
        atoms = [getattr(term, f"atom{i}") for i in range(1, arity + 1)]
        if any(
            not 0 <= atom.idx < len(parm.atoms) or parm.atoms[atom.idx] is not atom
            for atom in atoms
        ):
            raise ValueError(
                "A bonded term refers to an atom outside the original inventory."
            )
        row = [atom.idx for atom in atoms]
        coefficient = term.type.idx
        if not 0 <= coefficient < len(types) or types[coefficient] is not term.type:
            raise ValueError(f"Unassigned AMBER coefficient in {name}.")
        flags = (term.ignore_end, term.improper) if arity == 4 else ()
        key = (tuple(3 * i for i in row), coefficient + 1, flags)
        if stored[key] == 0:
            raise ValueError(
                f"The live {name} disagree with the stored AMBER assignments."
            )
        stored[key] -= 1
        rows.append(row)
    if any(stored.values()):
        raise ValueError(f"Unmatched stored AMBER {name}.")
    return rows


def _exceptions(parm, bonds):
    """Check raw exclusions against the bond graph and every 1–4 carrier."""
    neighbors = [set() for _ in parm.atoms]
    excluded = set()
    for a, b in bonds:
        neighbors[a].add(b)
        neighbors[b].add(a)
        excluded.add(tuple(sorted((a, b))))
    for group in neighbors:
        excluded.update(combinations(sorted(group), 2))

    # ParmEd fills absent scale columns with conventional defaults. They
    # cannot establish which 1–4 potential the source actually assigned.
    if any(not t.ignore_end for t in parm.dihedrals):
        for field in ("SCEE_SCALE_FACTOR", "SCNB_SCALE_FACTOR"):
            if len(parm.parm_data.get(field, ())) != parm.ptr("NPTRA"):
                raise UnsupportedAmberTerm(
                    "scaling_14", f"Require explicit {field} for AMBER 1–4 pairs."
                )
    scaled = {}
    for term in parm.dihedrals:
        if term.ignore_end:
            continue
        # Even a zero Fourier amplitude can define a nonzero 1–4 interaction.
        pair = tuple(sorted((term.atom1.idx, term.atom4.idx)))
        if term.improper or pair in excluded or pair in scaled:
            raise ValueError("Ambiguous AMBER 1–4 interaction.")
        scee, scnb = term.type.scee, term.type.scnb
        if not all(isfinite(v) and v > 0 for v in (scee, scnb)):
            raise ValueError("Invalid AMBER 1–4 scaling divisors.")
        a, b = term.atom1, term.atom4
        scaled[pair] = (
            a.charge * b.charge / scee,
            (a.sigma_14 + b.sigma_14) / 2,
            sqrt(a.epsilon_14 * b.epsilon_14) / scnb,
        )

    counts = parm.parm_data.get("NUMBER_EXCLUDED_ATOMS")
    entries = parm.parm_data.get("EXCLUDED_ATOMS_LIST")
    if (
        counts is None
        or entries is None
        or len(counts) != len(neighbors)
        or sum(counts) != len(entries)
    ):
        raise ValueError("Inconsistent AMBER exclusion counts.")
    pairs = []
    offset = 0
    for i, count in enumerate(counts):
        row = entries[offset : offset + count]
        offset += count
        if count == 1 and row[0] == 0:
            continue
        if count < 0 or any(j <= i + 1 or j > len(neighbors) for j in row):
            raise ValueError("Invalid one-based AMBER exclusions.")
        pairs.extend((i, j - 1) for j in row)
    if len(set(pairs)) != len(pairs) or set(pairs) != excluded | scaled.keys():
        raise ValueError(
            "AMBER exclusions disagree with the effective 1–2, 1–3 and 1–4 pairs."
        )
    if not pairs:
        return {}
    # Match ParmEd's inert sigma for fully excluded interactions.
    values = np.array([scaled.get(pair, (0.0, 5.0, 0.0)) for pair in pairs])
    return dict(
        particle_pairs=pairs,
        charge_product=puw.quantity(values[:, 0], "elementary_charge**2"),
        sigma=puw.quantity(values[:, 1], "angstrom"),
        epsilon=puw.quantity(values[:, 2], "kcal/mol"),
    )


def check_amber_lj(parm):
    """Check the stored type table separately from effective live atom edits."""
    from molsysmt.form.file_prmtop._lj import check_mixing, read_table

    types, a, b, counts = read_table(
        parm.parm_data, parm.ptr("NTYPES"), len(parm.atoms), parm.ptr("NPHB")
    )
    radii = np.asarray(parm.LJ_radius, dtype=float)
    depths = np.asarray(parm.LJ_depth, dtype=float)
    check = check_mixing(
        a,
        b,
        radii * 2 ** (-1 / 6) * 2,
        depths,
        parm.formats["LENNARD_JONES_ACOEF"].format,
        parm.formats["LENNARD_JONES_BCOEF"].format,
    )
    edits = sum(
        atom.rmin != radii[t] or atom.epsilon != depths[t]
        for atom, t in zip(parm.atoms, types, strict=True)
    )
    return dict(**counts, n_atoms_differing_from_types=int(edits), **check)


@dep_digest("parmed")
def read_amber_particle_block(parm, reference, chemical_state, *, match_terminal_caps):
    """Normalize one complete potential against the selected native state."""
    from molsysmt.form.file_prmtop._lj import within_precision

    from ._amber_axis import reference_axis

    _check_profile(parm)
    lj = check_amber_lj(parm)
    if not within_precision(lj):
        raise UnsupportedAmberTerm(
            "nonbonded",
            "Require AMBER 12–6 coefficients without pair overrides beyond writing precision.",
            lennard_jones=lj,
        )
    charges = assigned_partial_charges(parm)
    if None in charges:
        raise ValueError("Missing AMBER charge assignment.")
    bonds = _indices(parm, "bonds", 2)
    angles = _indices(parm, "angles", 3)
    torsions = _indices(parm, "dihedrals", 4)
    periods = [term.type.per for term in parm.dihedrals]
    if any(not float(period).is_integer() for period in periods):
        raise ValueError("AMBER torsion periodicities must be integers.")
    exceptions = _exceptions(parm, bonds)
    mapping, translations, checked_charges = reference_axis(
        parm, reference, chemical_state, bonds, match_terminal_caps=match_terminal_caps
    )
    q = puw.quantity
    # AMBER stores K * displacement**2. Native harmonic terms include a half.
    table = dict(
        atom_to_particle=mapping,
        mass=q([atom.mass for atom in parm.atoms], "Da"),
        charge=q(charges, "elementary_charge"),
        sigma=q([atom.sigma for atom in parm.atoms], "angstrom"),
        epsilon=q([atom.epsilon for atom in parm.atoms], "kcal/mol"),
        combining_rule="lorentz-berthelot",
        exceptions=exceptions,
        harmonic_bonds=dict(
            particle_indices=bonds,
            pbc=False,
            length=q([b.type.req for b in parm.bonds], "angstrom"),
            force_constant=q(
                [2 * b.type.k for b in parm.bonds], "kcal/mol/angstrom**2"
            ),
        )
        if bonds
        else {},
        harmonic_angles=dict(
            particle_indices=angles,
            pbc=False,
            angle=q([a.type.theteq for a in parm.angles], "degree"),
            force_constant=q([2 * a.type.k for a in parm.angles], "kcal/mol/radian**2"),
        )
        if angles
        else {},
        periodic_torsions=dict(
            particle_indices=torsions,
            pbc=False,
            periodicity=[int(period) for period in periods],
            kind=["improper" if term.improper else "proper" for term in parm.dihedrals],
            amplitude=q([term.type.phi_k for term in parm.dihedrals], "kcal/mol"),
            phase=q([term.type.phase for term in parm.dihedrals], "degree"),
        )
        if torsions
        else {},
        distance_constraints={},
        virtual_sites=[],
    )
    block = _particle_parameters.normalize(
        table, len(parm.atoms), "molsysmt.third_party.parmed.get_particle_parameters"
    )
    return (
        block,
        translations,
        dict(n_formal_charges_checked=checked_charges, lennard_jones=lj),
    )
