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
