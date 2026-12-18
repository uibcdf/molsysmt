"""Read a nonperiodic SMIRNOFF potential in Interchange topology order."""

import networkx as nx
import numpy as np
from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt.molecular_mechanics._pair_parameters import mix
from molsysmt.native import _particle_parameters


def _check_scope(model):
    from openff.interchange import Interchange, smirnoff

    if (
        not isinstance(model, Interchange)
        or model.topology is None
        or not model.topology.n_atoms
    ):
        raise ValueError("Supply a populated OpenFF Interchange.")
    if model.box is not None or model.topology.box_vectors is not None:
        raise ValueError("Only nonperiodic Interchange potentials are supported.")

    fourier = "k*(1+cos(periodicity*theta-phase))"
    supported = {
        "Bonds": (smirnoff.SMIRNOFFBondCollection, "k/2*(r-length)**2"),
        "Angles": (smirnoff.SMIRNOFFAngleCollection, "k/2*(theta-angle)**2"),
        "ProperTorsions": (smirnoff.SMIRNOFFProperTorsionCollection, fourier),
        "ImproperTorsions": (smirnoff.SMIRNOFFImproperTorsionCollection, fourier),
        "Constraints": (smirnoff.SMIRNOFFConstraintCollection, ""),
        "vdW": (
            smirnoff.SMIRNOFFvdWCollection,
            "4*epsilon*((sigma/r)**12-(sigma/r)**6)",
        ),
        "Electrostatics": (smirnoff.SMIRNOFFElectrostaticsCollection, "coul"),
    }
    if model.collections.keys() != supported.keys():
        raise ValueError("Require exactly the reviewed SMIRNOFF collections.")
    for name, (cls, expression) in supported.items():
        terms = model[name]
        if (
            type(terms) is not cls
            or terms.is_plugin
            or terms.type != name
            or terms.expression != expression
        ):
            raise ValueError(f"Unsupported SMIRNOFF definition for {name}.")
    if model.topology.constrained_atom_pairs:
        raise ValueError(
            "Separate topology constraints are ambiguous. Supply only the assigned SMIRNOFF Constraints collection."
        )

    vdw, coulomb = model["vdW"], model["Electrostatics"]
    if any(
        key.associated_handler != "molecules_with_preset_charges"
        for key in coulomb.key_map.values()
    ):
        raise ValueError("Require explicit preset molecular charges.")
    if (
        vdw.mixing_rule != "lorentz-berthelot"
        or vdw.nonperiodic_method != "no-cutoff"
        or coulomb.nonperiodic_potential != "Coulomb"
        or coulomb.exception_potential != "Coulomb"
    ):
        raise ValueError("Require direct Coulomb and Lorentz-Berthelot 12-6 terms.")
    for terms in (vdw, coulomb):
        if (
            terms.scale_12 != 0
            or terms.scale_13 != 0
            or terms.scale_15 != 1
            or not np.isfinite(terms.scale_14)
            or terms.scale_14 < 0
        ):
            raise ValueError(
                "Only 1-4 scaling with excluded 1-2 and 1-3 pairs is supported."
            )


def _check_angular_units(model):
    """Pint can convert unitless numbers to radians and bare energy to stiffness."""
    from openff.units import unit

    angles = (unit.radian, unit.degree)
    energies = (
        unit.kilocalorie_per_mole,
        unit.kilojoule_per_mole,
        unit.kilocalorie / unit.mole,
        unit.kilojoule / unit.mole,
    )
    stiffness = {energy / angle**2 for energy in energies for angle in angles}
    for name in ("Angles", "ProperTorsions", "ImproperTorsions"):
        collection = model[name]
        field = "angle" if name == "Angles" else "phase"
        expected = stiffness if name == "Angles" else energies
        for assignment in set(collection.key_map.values()):
            potential = collection.potentials.get(assignment)
            params = potential.parameters if potential is not None else {}
            if (
                getattr(params.get(field), "units", None) not in angles
                or getattr(params.get("k"), "units", None) not in expected
            ):
                raise ValueError(f"Missing or incompatible angular units for {name}.")


def _entries(collection, fields):
    """Follow live assignments. Potential keys may be shared by many terms."""
    for key, assignment in collection.key_map.items():
        potential = collection.potentials.get(assignment)
        if potential is None or potential.parameters.keys() != fields:
            raise ValueError(f"Missing or unsupported {collection.type} parameters.")
        yield key.atom_indices, potential.parameters


def _atom_rows(model, name, fields):
    rows = [None] * model.topology.n_atoms
    for (index,), parameters in _entries(model[name], fields):
        if not 0 <= index < len(rows) or rows[index] is not None:
            raise ValueError(f"Ambiguous {name} atom index.")
        rows[index] = parameters
    if None in rows:
        raise ValueError(f"Incomplete {name} atom coverage.")
    return rows


class ChargeDisagreement(ValueError):
    """The raw potential and effective charge disagree for a provider atom."""

    def __init__(self, atom_index):
        self.atom_index = int(atom_index)
        super().__init__(
            f"Interchange reports a different charge at atom {atom_index}. "
            "Check the original units and supply charges in elementary_charge."
        )


def _charges(model):
    """Compare the supplied quantities with the charges used by the provider."""
    rows = _atom_rows(model, "Electrostatics", {"charge"})
    supplied = [row["charge"].m_as("elementary_charge") for row in rows]
    effective = {
        key.atom_indices: value.m_as("elementary_charge")
        for key, value in model["Electrostatics"].charges.items()
    }
    if len(effective) != len(supplied):
        raise ValueError("Incomplete effective charge coverage.")
    # Interchange 0.5.5 can relabel a raw magnitude after an in-place unit edit.
    observed = [effective.get((i,), np.nan) for i in range(len(rows))]
    mismatch = np.flatnonzero(~np.isclose(observed, supplied, rtol=1e-14, atol=0))
    if mismatch.size:
        raise ChargeDisagreement(mismatch[0])
    return supplied


def _distance_constraints(collection):
    """Keep assigned targets in provider order, including nonbonded pairs."""
    pairs, targets = [], []
    for atoms, params in _entries(collection, {"distance"}):
        value = params["distance"]
        magnitude = getattr(value, "m", None)
        if (
            np.ma.isMaskedArray(magnitude)
            or np.ndim(magnitude) != 0
            or np.asarray(magnitude).dtype.kind not in "iuf"
        ):
            raise ValueError("Each constraint requires a scalar distance quantity.")
        targets.append(value.m_as("nanometer"))
        pairs.append(atoms)
    if not pairs:
        return {}
    return dict(particle_indices=pairs, distance=puw.quantity(targets, "nm"))


def _harmonic(collection, field, unit, stiffness_unit, paths):
    indices, equilibria, constants = [], [], []
    for atoms, params in _entries(collection, {field, "k"}):
        indices.append(atoms)
        equilibria.append(params[field].m_as(unit))
        constants.append(params["k"].m_as(stiffness_unit))
    if len(indices) != len(paths) or {min(row, row[::-1]) for row in indices} != paths:
        raise ValueError(f"Inconsistent {collection.type} coverage for this topology.")
    if not indices:
        return {}
    return {
        "particle_indices": indices,
        field: puw.quantity(equilibria, unit),
        "force_constant": puw.quantity(constants, stiffness_unit),
        "pbc": False,
    }


def _torsions(model, graph):
    """Retain every Fourier term and the provider's exact improper ordering."""
    indices, kinds, periods, phases, amplitudes = [], [], [], [], []
    for name, kind in (("ProperTorsions", "proper"), ("ImproperTorsions", "improper")):
        for atoms, params in _entries(
            model[name], {"periodicity", "phase", "k", "idivf"}
        ):
            period = params["periodicity"].m_as("dimensionless")
            divisor = params["idivf"].m_as("dimensionless")
            if not (
                float(period).is_integer()
                and period > 0
                and float(divisor).is_integer()
                and divisor > 0
            ):
                raise ValueError("Require positive integer periodicity and idivf.")
            if kind == "improper" and not all(
                graph.has_edge(atoms[0], j) for j in atoms[1:]
            ):
                raise ValueError(
                    "Expected a central atom first in a SMIRNOFF improper."
                )
            indices.append(atoms)
            kinds.append(kind)
            periods.append(int(period))
            phases.append(params["phase"].m_as("radian"))
            amplitudes.append(params["k"].m_as("kilojoule / mole") / divisor)
    actual = {
        min(row, row[::-1])
        for row, kind in zip(indices, kinds, strict=True)
        if kind == "proper"
    }
    if actual != _paths(model.topology, model.topology.propers):
        raise ValueError("Inconsistent proper torsion coverage for this topology.")
    if not indices:
        return {}
    return dict(
        particle_indices=indices,
        pbc=False,
        periodicity=periods,
        kind=kinds,
        phase=puw.quantity(phases, "radian"),
        amplitude=puw.quantity(amplitudes, "kJ/mol"),
    )


def _paths(topology, paths):
    result = set()
    for path in paths:
        row = tuple(topology.atom_index(atom) for atom in path)
        result.add(min(row, row[::-1]))
    return result


def _exceptions(graph, particles, coulomb_scale, lj_scale):
    """Shortest bond distance takes precedence over any longer path around a ring."""
    pairs, products, sigmas, epsilons = [], [], [], []
    for i, distances in nx.all_pairs_shortest_path_length(graph, cutoff=3):
        for j, distance in distances.items():
            if j <= i:
                continue
            pairs.append((i, j))
            if distance == 3:
                product, sigma, epsilon = mix(particles[i], particles[j])
                products.append(product * coulomb_scale)
                sigmas.append(sigma)
                epsilons.append(epsilon * lj_scale)
            else:
                products.append(0.0)
                sigmas.append(0.0)
                epsilons.append(0.0)
    if not pairs:
        return {}
    return dict(
        particle_pairs=pairs,
        charge_product=puw.quantity(products, "elementary_charge**2"),
        sigma=puw.quantity(sigmas, "nm"),
        epsilon=puw.quantity(epsilons, "kJ/mol"),
    )


@dep_digest("openff.interchange")
def read_particle_block(model):
    """Detach a canonical block on this topology's global atom axis without running an engine."""
    _check_scope(model)
    _check_angular_units(model)
    topology = model.topology
    edges = _paths(topology, ((b.atom1, b.atom2) for b in topology.bonds))
    graph = nx.Graph()
    graph.add_nodes_from(range(topology.n_atoms))
    graph.add_edges_from(sorted(edges))
    charges = _charges(model)
    vdw = _atom_rows(model, "vdW", {"sigma", "epsilon"})
    particles = np.array(
        [
            (
                charge,
                lj["sigma"].m_as("nanometer"),
                lj["epsilon"].m_as("kilojoule / mole"),
            )
            for charge, lj in zip(charges, vdw, strict=True)
        ]
    )
    table = dict(
        atom_to_particle=np.arange(topology.n_atoms),
        mass=puw.quantity([atom.mass.m_as("dalton") for atom in topology.atoms], "Da"),
        charge=puw.quantity(particles[:, 0], "elementary_charge"),
        sigma=puw.quantity(particles[:, 1], "nm"),
        epsilon=puw.quantity(particles[:, 2], "kJ/mol"),
        combining_rule="lorentz-berthelot",
        exceptions=_exceptions(
            graph, particles, model["Electrostatics"].scale_14, model["vdW"].scale_14
        ),
        harmonic_bonds=_harmonic(
            model["Bonds"],
            "length",
            "nanometer",
            "kilojoule / mole / nanometer**2",
            edges,
        ),
        harmonic_angles=_harmonic(
            model["Angles"],
            "angle",
            "radian",
            "kilojoule / mole / radian**2",
            _paths(topology, topology.angles),
        ),
        periodic_torsions=_torsions(model, graph),
        distance_constraints=_distance_constraints(model["Constraints"]),
        virtual_sites=[],
    )
    return _particle_parameters.normalize(table, topology.n_atoms, __name__)
