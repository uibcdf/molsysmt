"""Build a detached ParmEd potential in native atom order."""

from math import isclose, isfinite

import numpy as np
from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt.native import _particle_parameters
from molsysmt.native._bonded_terms import FAMILIES

from ._from_native import export_native
from ._mechanical import UnsupportedParameterTerm, short_range_pairs


def _column(table, field, unit):
    """Convert canonical vectors once, before creating individual ParmEd terms."""
    values = puw.quantity(table[field], table["units"][field])
    converted = puw.get_value(values, to_unit=unit)
    if not np.isfinite(converted).all() or np.any(
        (table[field] != 0) & (converted == 0)
    ):
        raise UnsupportedParameterTerm("units", f"Cannot represent {field} in {unit}.")
    return converted


def _check_profile(block, n_atoms):
    size = _particle_parameters.validate(block, n_atoms)
    required = {"exceptions", "virtual_sites", "distance_constraints", *FAMILIES}
    if not required.issubset(block):
        raise UnsupportedParameterTerm(
            "term_inventory",
            "Require explicit pair, bonded, constraint and site inventories.",
        )
    if size != n_atoms or block["virtual_sites"] or (block["mass"] <= 0).any():
        raise UnsupportedParameterTerm(
            "particles", "Require one massive particle per atom without virtual sites."
        )
    if len(block["distance_constraints"]["particle_indices"]):
        raise UnsupportedParameterTerm(
            "distance_constraints",
            "Distance constraints cannot be retained in this ParmEd profile.",
        )
    if block["combining_rule"] != "lorentz-berthelot" or any(
        block[key]["pbc"].any() for key in FAMILIES
    ):
        raise UnsupportedParameterTerm(
            "potential",
            "Require nonperiodic bonded terms and Lorentz-Berthelot mixing.",
        )
    if (block["periodic_torsions"]["kind"] == "unknown").any():
        raise UnsupportedParameterTerm(
            "periodic_torsions",
            "ParmEd requires explicit proper or improper torsion labels.",
        )


def _assign_bonds(target, particles, bonds):
    """Type existing chemical edges exactly once, without creating connectivity."""
    from parmed import BondType

    edges = {}
    for bond in target.bonds:
        pair = tuple(sorted((particles[bond.atom1.idx], particles[bond.atom2.idx])))
        if pair in edges:
            raise UnsupportedParameterTerm(
                "harmonic_bonds", "Repeated chemical bond in the ParmEd inventory."
            )
        edges[pair] = bond
    lengths = _column(bonds, "length", "angstrom")
    constants = _column(bonds, "force_constant", "kcal/mol/angstrom**2")
    for i, pair in enumerate(bonds["particle_indices"]):
        bond = edges.get(tuple(sorted(pair)))
        if bond is None or bond.type is not None:
            raise UnsupportedParameterTerm(
                "harmonic_bonds", "Require one harmonic stretch per chemical bond."
            )
        # ParmEd uses K x², while the native harmonic term is k x² / 2.
        bond.type = BondType(constants[i] / 2, lengths[i])
        target.bond_types.append(bond.type)
    if len(target.bond_types) != len(edges):
        raise UnsupportedParameterTerm(
            "harmonic_bonds", "Require one harmonic stretch per chemical bond."
        )
    target.bond_types.claim()
    return edges


def _assign_angles_and_torsions(target, atoms, edges, angles, torsions, active_pairs):
    import parmed as pmd

    def connected(a, b):
        return tuple(sorted((a, b))) in edges

    constants = _column(angles, "force_constant", "kcal/mol/radian**2")
    degrees = _column(angles, "angle", "degree")
    for i, (a, b, c) in enumerate(angles["particle_indices"]):
        if not (connected(a, b) and connected(b, c)):
            raise UnsupportedParameterTerm(
                "harmonic_angles", "Require angle endpoints bonded to the central atom."
            )
        parameter = pmd.AngleType(constants[i] / 2, degrees[i])
        target.angle_types.append(parameter)
        target.angles.append(pmd.Angle(atoms[a], atoms[b], atoms[c], type=parameter))
    target.angle_types.claim()

    phases = _column(torsions, "phase", "degree")
    amplitudes = _column(torsions, "amplitude", "kcal/mol")
    for i, (a, b, c, d) in enumerate(torsions["particle_indices"]):
        improper = bool(torsions["kind"][i] == "improper")
        if not (
            connected(a, c if improper else b) and connected(b, c) and connected(c, d)
        ):
            raise UnsupportedParameterTerm(
                "periodic_torsions",
                "Torsion connectivity disagrees with ParmEd's central atoms.",
            )
        parameter = pmd.DihedralType(
            amplitudes[i], int(torsions["periodicity"][i]), phases[i]
        )
        target.dihedral_types.append(parameter)
        # Structure uses explicit adjustments. AmberParm.from_structure instead
        # consumes one proper torsion per active 1–4 pair, even at zero amplitude.
        pair = tuple(sorted((a, d)))
        carrier = not improper and pair in active_pairs
        if carrier:
            active_pairs.remove(pair)
        target.dihedrals.append(
            pmd.Dihedral(
                atoms[a],
                atoms[b],
                atoms[c],
                atoms[d],
                improper=improper,
                ignore_end=not carrier,
                type=parameter,
            )
        )
    target.dihedral_types.claim()


def _charge_scale(first, second, product):
    """Reject effective products that a multiplier on the two charges cannot encode."""
    base = float(first.charge) * float(second.charge)
    if base == 0 and product == 0:
        return 0.0
    if not isfinite(base) or base == 0:
        raise UnsupportedParameterTerm(
            "exceptions", "Unrepresentable ParmEd exception charge product."
        )
    scale = float(product) / base
    if not isclose(base * scale, product, rel_tol=8 * np.finfo(float).eps):
        raise UnsupportedParameterTerm(
            "exceptions", "Unrepresentable ParmEd exception charge scale."
        )
    return scale


def _assign_pairs(target, atoms, edges, pairs):
    import parmed as pmd

    # ParmEd generates 1–2 and 1–3 exclusions before applying explicit overrides.
    required = short_range_pairs(len(atoms), edges)
    active_pairs = set()
    sigma = _column(pairs, "sigma", "angstrom")
    epsilon = _column(pairs, "epsilon", "kcal/mol")
    for i, (a, b) in enumerate(pairs["particle_pairs"]):
        pair = tuple(sorted((a, b)))
        if pair in required:
            required.remove(pair)
        elif pairs["charge_product"][i] != 0 or epsilon[i] != 0:
            active_pairs.add(pair)
        first, second = atoms[a], atoms[b]
        scale = _charge_scale(first, second, pairs["charge_product"][i])
        # A pair Rmin is the full distance, unlike an atom's stored Rmin/2.
        parameter = pmd.NonbondedExceptionType(
            sigma[i] * 2 ** (1 / 6), epsilon[i], scale
        )
        target.adjust_types.append(parameter)
        target.adjusts.append(pmd.NonbondedException(first, second, type=parameter))
    if required:
        raise UnsupportedParameterTerm(
            "exceptions", "ParmEd would exclude an ordinary 1–2 or 1–3 pair."
        )
    target.adjust_types.claim()
    return active_pairs


@dep_digest("parmed")
def build_parameterized_structure(source, block, chemical_state):
    """Map a validated particle block onto a coordinate-free Structure in atom order.

    Only the chosen chemistry and stable inventory come from the carrier.
    The result has effective parameters, without AMBER atom type definitions.
    """
    states = source.chemical_states
    n_atoms = source.topology.n_atoms
    _check_profile(block, n_atoms)
    if states is None or states.n_atoms != n_atoms:
        raise UnsupportedParameterTerm(
            "inventory", "Chemical and stable atom inventories disagree."
        )
    state = states._resolve_chemical_state(chemical_state)
    if "bond_type" in state.bonds and state.bonds.bond_type.eq("dative").any():
        raise UnsupportedParameterTerm(
            "connectivity",
            "Require covalent chemical bonds for the ParmEd potential.",
        )
    target = export_native(
        source.topology, chemical_states=states, chemical_state_index=chemical_state
    )

    if target.nrexcl != 3 or target.combining_rule != "lorentz":
        raise UnsupportedParameterTerm(
            "nonbonded", "Unexpected ParmEd nonbonded defaults."
        )
    particles = block["atom_to_particle"]
    atoms = [None] * n_atoms
    sigma = _column(block, "sigma", "angstrom")
    epsilon = _column(block, "epsilon", "kcal/mol")
    for atom, i in zip(target.atoms, particles, strict=True):
        atoms[i] = atom
        atom.mass, atom.charge = block["mass"][i], block["charge"][i]
        atom.sigma, atom.epsilon = sigma[i], epsilon[i]
    edges = _assign_bonds(target, particles, block["harmonic_bonds"])
    active_pairs = _assign_pairs(target, atoms, edges, block["exceptions"])
    _assign_angles_and_torsions(
        target,
        atoms,
        edges,
        block["harmonic_angles"],
        block["periodic_torsions"],
        active_pairs,
    )
    return target
