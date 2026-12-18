"""Read rigid three-atom waters with SMIRNOFF DivalentLonePair sites."""

from itertools import combinations
from math import cos, sin

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt.native._particle_geometry import check_triangle

from ._potential import magnitude, parameters


def _waters(model, graph, constraints):
    """Identify complete rigid waters before checking the site assignments."""
    topology = model.topology
    if not constraints:
        raise ValueError("Require three distances per rigid water.")
    targets = {
        tuple(sorted(pair)): distance
        for pair, distance in zip(
            constraints["particle_indices"],
            puw.get_value(constraints["distance"], to_unit="nm"),
            strict=True,
        )
    }
    waters = {}
    for molecule in topology.molecules:
        atoms = list(molecule.atoms)
        if len(atoms) != 3 or sorted(a.symbol for a in atoms) != ["H", "H", "O"]:
            if "Bonds" not in model.collections:
                raise ValueError("Solutes require complete valence collections.")
            continue
        if (
            any(a.formal_charge.m_as("elementary_charge") != 0 for a in atoms)
            or molecule.n_bonds != 2
            or any(b.bond_order != 1 for b in molecule.bonds)
        ):
            raise ValueError(
                "Virtual sites require neutral water with two single bonds."
            )
        oxygen = next(topology.atom_index(a) for a in atoms if a.symbol == "O")
        hydrogens = set(graph[oxygen])
        if len(hydrogens) != 2:
            raise ValueError("Require two oxygen-hydrogen bonds per water.")
        pairs = [tuple(sorted(pair)) for pair in combinations([oxygen, *hydrogens], 2)]
        if any(pair not in targets for pair in pairs):
            raise ValueError("Require both O-H and the H-H distances for each water.")
        check_triangle([targets.pop(pair) for pair in pairs])
        waters[oxygen] = hydrogens
    if not waters:
        raise ValueError("The VirtualSites collection requires rigid water.")
    if targets:
        # Only solute distances can remain after removing each rigid triangle.
        remaining = {i for pair in targets for i in pair}
        for oxygen, hydrogens in waters.items():
            if oxygen in remaining or not remaining.isdisjoint(hydrogens):
                raise ValueError(
                    "Water constraints must stay within each water molecule."
                )
    return waters


def _offset(params, match):
    """Convert the signed SMIRNOFF displacement to a local Cartesian vector in nm."""
    from openff.units import unit

    if params["inPlaneAngle"] is not None:
        raise ValueError("Unsupported divalent lone pair geometry.")
    angle = params["outOfPlaneAngle"]
    if getattr(angle, "units", None) not in (unit.degree, unit.radian):
        raise ValueError(
            "Require an explicit virtual site angle in degrees or radians."
        )
    d = magnitude(params["distance"], "nanometer")
    theta = magnitude(angle, "radian")
    if d == 0 or (match == "once" and theta != 0):
        raise ValueError(
            "Require a displaced water site and an in-plane position for a single site."
        )
    if match == "all_permutations" and not 0 < abs(theta) < np.pi / 2:
        raise ValueError("Require two distinct out-of-plane sites.")
    return [-d * cos(theta), 0.0, d * sin(theta)]


def read_water_sites(model, graph, constraints):
    """Resolve the declared particle indices independently of molecule-local IDs."""
    from openff.interchange.models import SMIRNOFFVirtualSiteKey

    collection = model["VirtualSites"]
    if collection.exclusion_policy != "parents":
        raise ValueError("Only the SMIRNOFF parents exclusion policy is supported.")
    waters = _waters(model, graph, constraints)
    sites = collection.virtual_site_key_topology_index_map
    if sites.keys() != collection.key_map.keys():
        raise ValueError("Inconsistent virtual site index coverage.")
    by_oxygen = {o: [] for o in waters}
    for key in collection.key_map:
        if type(key) is not SMIRNOFFVirtualSiteKey or key.type != "DivalentLonePair":
            raise ValueError(
                "Only SMIRNOFF DivalentLonePair water sites are supported."
            )
        oxygen, h1, h2 = key.orientation_atom_indices
        if waters.get(oxygen) != {h1, h2}:
            raise ValueError(
                "A site must use the oxygen and both hydrogens of one water."
            )
        by_oxygen[oxygen].append(key)

    ordered = []
    for keys in by_oxygen.values():
        if len(keys) == 1 and keys[0].match == "once":
            ordered.extend(keys)
        elif (
            len(keys) == 2
            and all(k.match == "all_permutations" for k in keys)
            and keys[0].orientation_atom_indices[1:]
            == keys[1].orientation_atom_indices[:0:-1]
            and collection.key_map[keys[0]] == collection.key_map[keys[1]]
        ):
            ordered.extend(keys)
        else:
            raise ValueError(
                "Require one bisector site or both hydrogen permutations per water."
            )

    if ordered != list(collection.key_map):
        raise ValueError("Virtual sites must follow their parent molecule order.")
    parents, positions = [], []
    for i, key in enumerate(ordered, start=model.topology.n_atoms):
        if type(sites[key]) is not int or sites[key] != i:
            raise ValueError(
                "Interchange site indices disagree with the molecule and site order."
            )
        params = parameters(
            collection,
            collection.key_map[key],
            {"distance", "outOfPlaneAngle", "inPlaneAngle"},
        )
        parents.append(key.orientation_atom_indices)
        positions.append(_offset(params, key.match))
    count = len(ordered)
    return sites, [
        dict(
            kind="local_coordinates",
            site_indices=np.arange(
                model.topology.n_atoms, model.topology.n_atoms + count
            ),
            parent_indices=parents,
            origin_weights=[[1.0, 0.0, 0.0]] * count,
            x_weights=[[-1.0, 0.5, 0.5]] * count,
            y_weights=[[-1.0, 1.0, 0.0]] * count,
            local_position=puw.quantity(positions, "nm"),
        )
    ]
