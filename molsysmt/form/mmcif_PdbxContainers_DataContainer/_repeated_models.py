"""Recognize consecutive coordinate models with identical projected inventories."""

import numpy as np
import pandas as pd


def _same_rows(table, count, *, omit=()):
    """Compare every remaining column, including its missing-value pattern."""
    if len(table) % count:
        return False
    for name in table.columns:
        if name in omit:
            continue
        # A column shares one dictionary across the models. Missing cells
        # receive the same sentinel even for nullable integer assignments.
        codes, _ = pd.factorize(table[name], sort=False)
        rows = codes.reshape(count, -1)
        if not np.all(rows == rows[0]):
            return False
    return True


def _local_rows(indices, count, total):
    """Require the same local references and rule out cross-model links."""
    if total % count or len(indices) % count or indices.hasnans:
        return False
    width = total // count
    rows = indices.to_numpy(dtype=np.int64).reshape(count, -1)
    if np.any(rows[0] < 0) or np.any(rows[0] >= width):
        return False
    return np.array_equal(rows, rows[0] + width * np.arange(count)[:, None])


def _repeated_inventory(system, count):
    """Prove a sufficient condition for reusing the first extracted inventory."""
    top = system.topology
    chemistry = system.chemical_states
    if chemistry.n_chemical_states != 1:
        return False
    state = chemistry._resolve_chemical_state()
    # Chain and molecule references must be identical in the global tables.
    # Group, component and bond references must be identical after rebasing.
    # Atom-site IDs label observations. The first model supplies native IDs.
    return (
        _same_rows(top.atoms, count, omit=("atom_id", "group_index"))
        and _local_rows(top.atoms["group_index"], count, len(top.groups))
        and _same_rows(top.groups, count)
        and _same_rows(state.atom_attributes, count)
        and _local_rows(state.component_indices, count, len(state.components))
        and _local_rows(state.bonds["atom1_index"], count, len(top.atoms))
        and _local_rows(state.bonds["atom2_index"], count, len(top.atoms))
        and _same_rows(state.bonds, count, omit=("atom1_index", "atom2_index"))
    )


def repeated_models(system, numbers, models, labels):
    """Project a regular ensemble once, deferring all other cases to extraction."""
    from molsysmt.native import Structures

    count = len(models)
    source = system.structures
    if source.alternate_location is not None or len(numbers) % count:
        return None
    if not np.all(numbers.reshape(count, -1) == models[:, None]):
        return None
    if not _repeated_inventory(system, count):
        return None

    width = len(numbers) // count
    result = system.extract(atom_indices=list(range(width)), skip_digestion=True)
    structures = Structures()
    structures.append(
        structure_id=np.asarray([labels[int(i)] for i in models], dtype=object),
        coordinates=source.coordinates.reshape(count, width, 3),
        box=None if source.box is None else source.box[np.zeros(count, dtype=int)],
        b_factor=None
        if source.b_factor is None
        else source.b_factor.reshape(count, width),
        occupancy=None
        if source.occupancy is None
        else source.occupancy.reshape(count, width),
        skip_digestion=True,
    )
    structures.bioassembly = result.structures.bioassembly
    result.structures = structures
    return result
