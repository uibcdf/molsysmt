"""Read an unconstrained, nonperiodic AMBER potential in the provider's atom order."""

from collections import Counter
from itertools import combinations
from math import isfinite, sqrt

import numpy as np
from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt.native import MolecularMechanics

from ._mechanical import assigned_partial_charges


def _check_profile(parm):
    """Reject terms for which this reader cannot account."""
    from parmed.amber import AmberParm
    from parmed.topologyobjects import DihedralType, UnassignedAtomType

    if type(parm) is not AmberParm or not parm.atoms:
        raise ValueError("Supply a populated ParmEd AmberParm.")
    if (
        parm.box is not None
        or parm.ptr("IFBOX")
        or parm.ptr("IFPERT")
        or parm.unknown_functional
    ):
        raise ValueError(
            "Only a nonperiodic AMBER potential with known terms is supported."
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
            raise ValueError(f"Unsupported ParmEd terms in {name}.")
    if (
        parm.nrexcl != 3
        or parm.combining_rule != "lorentz"
        or any(parm.parm_data.get("IPOL", ()))
        or "LENNARD_JONES_CCOEF" in parm.parm_data
        or parm.has_1012()
        or parm.has_NBFIX()
    ):
        raise ValueError(
            "Require additive 12–6 Lorentz-Berthelot parameters without pair overrides."
        )
    for i, atom in enumerate(parm.atoms):
        if (
            atom.idx != i
            or atom.atomic_number <= 0
            or not atom.mass > 0
            or atom.children
        ):
            raise ValueError("Require one massive particle per atom in ParmEd order.")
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
            raise ValueError(
                "Explicit pair overrides and additional exclusions are unsupported."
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


@dep_digest("parmed")
def read_amber_parameters(
    parm, *, reference=None, chemical_state=None, match_terminal_caps=False
):
    """Read a detached table in ParmEd order, optionally mapping a native atom axis.

    The chosen state supplies the bond inventory. Only the two atom maps
    change with the reference. Exact names are required unless explicitly
    matching the supported complete ACE/NME layouts. Saving a set on
    that state remains explicit.
    """
    if type(match_terminal_caps) is not bool:
        raise ValueError("Cap matching requires an explicit boolean.")
    if reference is None and (chemical_state is not None or match_terminal_caps):
        raise ValueError("State or cap matching requires a native reference.")
    _check_profile(parm)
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
    mapping = np.arange(len(parm.atoms))
    if reference is not None:
        from ._amber_axis import reference_axis

        mapping = reference_axis(
            parm,
            reference,
            chemical_state,
            bonds,
            match_terminal_caps=match_terminal_caps,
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
    return MolecularMechanics(particle_parameters=table).particle_parameters
