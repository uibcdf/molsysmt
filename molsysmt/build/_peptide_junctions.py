"""Shared validation and atom addressing for peptide junctions."""

from numbers import Integral

import numpy as np
import pandas as pd

from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError


def valid_index(value):
    return isinstance(value, Integral) and not isinstance(value, (bool, np.bool_))


def pair_indices(value, caller=None):
    try:
        pairs = np.asarray(value, dtype=object)
    except (TypeError, ValueError) as error:
        raise ArgumentError("group_pairs", caller=caller) from error
    if pairs.shape == (0,):
        return np.empty((0, 2), dtype=np.int64)
    if pairs.shape == (2,):
        pairs = pairs.reshape(1, 2)
    if (
        pairs.ndim != 2
        or pairs.shape[1] != 2
        or any(not valid_index(index) for index in pairs.flat)
        or any(not 0 <= index <= np.iinfo(np.int64).max for index in pairs.flat)
    ):
        raise ArgumentError("group_pairs", caller=caller)
    return pairs.astype(np.int64)


def named_atoms(topology):
    """Return a name index for each stable group, retaining ambiguous names."""
    tables = [{} for _ in range(topology.n_groups)]
    for index, (group, name) in enumerate(
        topology.atoms[["group_index", "atom_name"]].itertuples(index=False, name=None)
    ):
        if pd.notna(group) and pd.notna(name):
            tables[group].setdefault(name, []).append(index)
    return tables


def group_atom(atoms, group, name, caller):
    indices = atoms[group].get(name, ())
    if len(indices) != 1:
        raise StructuralInconsistencyError(
            reason=f"Group {group} requires one unambiguous {name} atom.",
            caller=caller,
        )
    return indices[0]


def alpha_carbon_handedness(system, group_indices, caller):
    """Measure the handedness of the non-glycine C-alpha centers in order."""
    from molsysmt import pyunitwizard as puw
    from molsysmt.structure._tetrahedral_geometry import (
        signed_tetrahedral_volume_times_six,
    )

    names = system.topology.groups.group_name.iloc[group_indices].to_numpy()
    groups = np.asarray(group_indices, dtype=np.int64)[names != "GLY"]
    if groups.size == 0:
        return groups, np.empty(0, dtype=np.int8)
    atoms = named_atoms(system.topology)
    quartets = [
        [group_atom(atoms, group, name, caller) for name in ("CA", "N", "C", "CB")]
        for group in groups
    ]
    xyz = puw.get_value(system.structures.coordinates, to_unit="nm")[0, quartets]
    volume = signed_tetrahedral_volume_times_six(xyz)
    scale = np.prod(np.linalg.norm(xyz[:, 1:] - xyz[:, :1], axis=-1), axis=-1)
    roundoff = 32 * np.finfo(xyz.dtype).eps * scale
    signs = np.zeros(groups.size, dtype=np.int8)
    signs[volume > roundoff] = 1
    signs[volume < -roundoff] = -1
    return groups, signs


def junction_quartets(topology, group_pairs, atoms, caller):
    """Resolve ordered CA-C-N-CA coordinates for declared peptide junctions."""
    if np.any(group_pairs >= topology.n_groups) or np.any(
        group_pairs[:, 0] == group_pairs[:, 1]
    ):
        raise ArgumentError("group_pairs", caller=caller)
    group_types = topology.groups["group_type"]
    quartets = []
    for left, right in group_pairs:
        if any(str(group_types.iat[group]) != "amino acid" for group in (left, right)):
            raise StructuralInconsistencyError(
                reason="Peptide junctions require amino-acid groups.",
                caller=caller,
            )
        quartets.append(
            [
                group_atom(atoms, left, "CA", caller),
                group_atom(atoms, left, "C", caller),
                group_atom(atoms, right, "N", caller),
                group_atom(atoms, right, "CA", caller),
            ]
        )
    return np.asarray(quartets, dtype=np.int64).reshape(-1, 4)


def measure_junctions(molecular_system, quartets, structure_index=0, pbc=False):
    """Measure ordered CA-C-N-CA quartets on the supplied coordinate axis."""
    from molsysmt import pyunitwizard as puw
    from molsysmt.element.bond import bond_length_tolerance, max_expected_bond_length
    from molsysmt.structure import get_angles, get_dihedral_angles, get_distances

    structure = [structure_index]
    if len(quartets):
        lengths = puw.get_value(
            get_distances(
                molecular_system,
                selection=quartets[:, 1],
                selection_2=quartets[:, 2],
                structure_indices=structure,
                pbc=pbc,
                pairs=True,
            ),
            to_unit="nm",
        )[0]
        angles = (
            puw.get_value(
                get_angles(
                    molecular_system,
                    np.concatenate((quartets[:, :3], quartets[:, 1:]), axis=0),
                    structure_indices=structure,
                    pbc=pbc,
                ),
                to_unit="radian",
            )[0]
            .reshape(2, -1)
            .T
        )
        omega = puw.get_value(
            get_dihedral_angles(
                molecular_system,
                dihedral_quartets=quartets,
                structure_indices=structure,
                pbc=pbc,
            ),
            to_unit="radian",
        )[0]
    else:
        lengths, angles, omega = np.empty(0), np.empty((0, 2)), np.empty(0)

    reference = float(
        puw.get_value(max_expected_bond_length["protein"]["C"]["N"], to_unit="nm")
    )
    tolerance = float(puw.get_value(bond_length_tolerance, to_unit="nm"))
    bounds = np.array([reference - tolerance, reference + tolerance])
    return {
        "cn_distance": lengths,
        "cn_check_bounds": bounds,
        "cn_distance_within_bounds": (bounds[0] <= lengths) & (lengths <= bounds[1]),
        "adjacent_angles": angles,
        "omega": omega,
        "distance_unit": "nm",
        "angle_unit": "radian",
    }
