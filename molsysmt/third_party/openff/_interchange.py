"""Read a nonperiodic SMIRNOFF potential in Interchange topology order."""

import networkx as nx
import numpy as np
from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt.molecular_mechanics._pair_parameters import mix
from molsysmt.native import _particle_parameters

from ._potential import magnitude, parameters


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

    supported = {
        "Constraints": (smirnoff.SMIRNOFFConstraintCollection, ""),
        "vdW": (
            smirnoff.SMIRNOFFvdWCollection,
            "4*epsilon*((sigma/r)**12-(sigma/r)**6)",
        ),
        "Electrostatics": (smirnoff.SMIRNOFFElectrostaticsCollection, "coul"),
    }
    if "VirtualSites" in model.collections:
        supported["VirtualSites"] = (smirnoff.SMIRNOFFVirtualSiteCollection, "")
    if "Bonds" in model.collections or "VirtualSites" not in model.collections:
        fourier = "k*(1+cos(periodicity*theta-phase))"
        supported.update(
            Bonds=(smirnoff.SMIRNOFFBondCollection, "k/2*(r-length)**2"),
            Angles=(smirnoff.SMIRNOFFAngleCollection, "k/2*(theta-angle)**2"),
            ProperTorsions=(smirnoff.SMIRNOFFProperTorsionCollection, fourier),
            ImproperTorsions=(smirnoff.SMIRNOFFImproperTorsionCollection, fourier),
        )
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
        yield key.atom_indices, parameters(collection, assignment, fields)


def _particle_index(key, n_atoms, sites):
    if key in sites:
        return sites[key]
    if key.atom_indices is None or len(key.atom_indices) != 1:
        raise ValueError("Unmapped virtual site or invalid particle key.")
    index = key.atom_indices[0]
    if not 0 <= index < n_atoms:
        raise ValueError("Invalid Interchange atom index.")
    return index


def _particle_rows(model, name, sites):
    """Align atomic potentials and any keyed site potentials on one axis."""
    n_atoms = model.topology.n_atoms
    rows = [None] * (n_atoms + len(sites))
    collection = model[name]
    if name == "Electrostatics":
        library_atoms = {i for key in sites for i in key.orientation_atom_indices}
    for key, assignment in collection.key_map.items():
        index = _particle_index(key, n_atoms, sites)
        if name == "Electrostatics":
            if index >= n_atoms:
                fields, handler = {"charge_increments"}, "Electrostatics"
            else:
                fields = {"charge"}
                handler = (
                    "LibraryCharges"
                    if index in library_atoms
                    else "molecules_with_preset_charges"
                )
            if assignment.associated_handler != handler:
                raise ValueError(f"Expected {handler} for particle {index}.")
        else:
            fields = {"sigma", "epsilon"}
        if rows[index] is not None:
            raise ValueError(f"Ambiguous {name} particle assignment.")
        rows[index] = parameters(collection, assignment, fields)
    if None in rows:
        raise ValueError(f"Incomplete {name} particle coverage.")
    return rows


class ChargeDisagreement(ValueError):
    """The raw potential and effective charge disagree for a provider particle."""

    def __init__(self, index, n_atoms):
        self.index = int(index)
        self.kind = "atom" if index < n_atoms else "virtual site"
        super().__init__(
            f"Interchange reports a different charge at {self.kind} {index}. "
            "Check the original units and supply charges in elementary_charge."
        )


def _charges(model, sites):
    """Reconstruct every charge in e and compare with the effective provider value."""
    n_atoms = model.topology.n_atoms
    rows = _particle_rows(model, "Electrostatics", sites)
    supplied = np.zeros(len(rows))
    for i in range(n_atoms):
        supplied[i] = magnitude(rows[i]["charge"], "elementary_charge")
    for key, i in sites.items():
        increments = rows[i]["charge_increments"]
        parents = key.orientation_atom_indices
        values = magnitude(increments, "elementary_charge", (len(parents),))
        supplied[list(parents)] += values
        supplied[i] = -np.sum(values)
    effective = model["Electrostatics"].charges
    observed = np.full(len(rows), np.nan)
    for key, value in effective.items():
        observed[_particle_index(key, n_atoms, sites)] = magnitude(
            value, "elementary_charge"
        )
    if len(effective) != len(rows) or not np.isfinite(observed).all():
        raise ValueError("Incomplete effective charge coverage.")
    # Interchange 0.5.5 can relabel a raw magnitude after an in-place unit edit.
    mismatch = np.flatnonzero(~np.isclose(observed, supplied, rtol=1e-14, atol=0))
    if mismatch.size:
        raise ChargeDisagreement(mismatch[0], n_atoms)
    return supplied


def _distance_constraints(collection):
    """Keep assigned targets in provider order, including nonbonded pairs."""
    pairs, targets = [], []
    for atoms, params in _entries(collection, {"distance"}):
        targets.append(magnitude(params["distance"], "nanometer"))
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


def _bonded(model, edges, graph):
    _check_angular_units(model)
    topology = model.topology
    return dict(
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
    )


@dep_digest("openff.interchange")
def read_particle_block(model):
    """Detach a canonical block in particle order without running an engine."""
    _check_scope(model)
    topology = model.topology
    edges = _paths(topology, ((b.atom1, b.atom2) for b in topology.bonds))
    graph = nx.Graph()
    graph.add_nodes_from(range(topology.n_atoms))
    graph.add_edges_from(sorted(edges))
    constraints = _distance_constraints(model["Constraints"])
    if "Bonds" in model.collections:
        bonded = _bonded(model, edges, graph)
    else:
        bonded = dict(harmonic_bonds={}, harmonic_angles={}, periodic_torsions={})

    if "VirtualSites" in model.collections:
        from ._water_sites import read_water_sites

        sites, geometry = read_water_sites(model, graph, constraints)
        # Only the mechanical exclusion graph includes the oxygen-to-site links.
        graph.add_edges_from(
            (key.orientation_atom_indices[0], i) for key, i in sites.items()
        )
    else:
        sites, geometry = {}, []

    charges = _charges(model, sites)
    vdw = _particle_rows(model, "vdW", sites)
    particles = np.array(
        [
            (
                charge,
                magnitude(lj["sigma"], "nanometer"),
                magnitude(lj["epsilon"], "kilojoule / mole"),
            )
            for charge, lj in zip(charges, vdw, strict=True)
        ]
    )
    table = dict(
        atom_to_particle=np.arange(topology.n_atoms),
        mass=puw.quantity(
            [atom.mass.m_as("dalton") for atom in topology.atoms] + [0.0] * len(sites),
            "Da",
        ),
        charge=puw.quantity(particles[:, 0], "elementary_charge"),
        sigma=puw.quantity(particles[:, 1], "nm"),
        epsilon=puw.quantity(particles[:, 2], "kJ/mol"),
        combining_rule="lorentz-berthelot",
        exceptions=_exceptions(
            graph, particles, model["Electrostatics"].scale_14, model["vdW"].scale_14
        ),
        **bonded,
        distance_constraints=constraints,
        virtual_sites=geometry,
    )
    return _particle_parameters.normalize(table, topology.n_atoms, __name__)
