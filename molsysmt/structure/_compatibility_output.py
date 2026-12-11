"""Bound Python result packing independently of the native search workspace."""

import sys

import numpy as np

from molsysmt._private.smonitor import (
    MemoryBudgetExceededError,
    StructuralInconsistencyError,
)

_POINTER_BYTES = np.dtype(object).itemsize
_VIEW_BYTES = sys.getsizeof(np.empty(0, dtype=np.float64))
_PY_INT_BYTES = sys.getsizeof(int(np.iinfo(np.int64).max))
_PAIR_BYTES = sys.getsizeof([0, 0]) + 2 * _PY_INT_BYTES + 2 * _POINTER_BYTES
_INDEX_BYTES = _PY_INT_BYTES + 2 * _POINTER_BYTES
# Account for a tuple and two labels, plus hash-table space during growth.
_GROUP_PAIR_KEY_BYTES = sys.getsizeof((0, 0)) + 2 * _PY_INT_BYTES + 128
_BLOCK_ENTRIES = 16384


def require_output_budget(predicted, budget, caller):
    """Reject a known representation cost before constructing Python payloads."""
    if predicted > budget:
        raise MemoryBudgetExceededError(
            reason="Estimated Python compatibility output exceeds the numerical budget. "
            "Use smaller structure/atom blocks; eligible get_neighbors CSR output "
            "avoids per-row object arrays and boxed pair lists.",
            predicted_bytes=int(predicted),
            available_bytes=int(budget),
            caller=caller,
        )


def neighbor_object_bytes(n_rows):
    """Allow for two view headers/slots per row and fixed container overhead."""
    return 4096 + int(n_rows) * (2 * _VIEW_BYTES + 2 * _POINTER_BYTES)


def neighbor_object_arrays(offsets, indices, distances, units, shape, budget, caller):
    """Keep CSR payloads alive through row views and the public unit constructor."""
    from molsysmt import pyunitwizard as puw

    require_output_budget(
        neighbor_object_bytes(shape[0] * shape[1])
        + offsets.nbytes
        + indices.nbytes
        + distances.nbytes,
        budget,
        caller,
    )
    neighbors = np.empty(shape, dtype=object)
    values = np.empty(shape, dtype=object)
    for structure in range(shape[0]):
        for atom in range(shape[1]):
            row = structure * shape[1] + atom
            neighbors[structure, atom] = indices[offsets[row] : offsets[row + 1]]
            values[structure, atom] = distances[offsets[row] : offsets[row + 1]]
    return neighbors, puw.quantity(values, units, form=puw.get_form(units))


def _contact_blocks(matrix, *, paired, strict_upper):
    """Yield row-major positions using bounded slabs, including non-C layouts."""
    if paired:
        flat = matrix.reshape(-1) if matrix.flags.c_contiguous else matrix.flat
        for start in range(0, matrix.size, _BLOCK_ENTRIES):
            positions = np.flatnonzero(flat[start : start + _BLOCK_ENTRIES])
            positions += start
            yield positions
        return
    if matrix.shape[1] == 0:
        return
    rows_per_block = max(1, _BLOCK_ENTRIES // matrix.shape[1])
    for first_row in range(0, matrix.shape[0], rows_per_block):
        # Multiple column blocks occur only for a single row, preserving order.
        first_column = first_row + 1 if strict_upper else 0
        for column in range(first_column, matrix.shape[1], _BLOCK_ENTRIES):
            rows, columns = np.nonzero(
                matrix[
                    first_row : first_row + rows_per_block,
                    column : column + _BLOCK_ENTRIES,
                ]
            )
            rows += first_row
            columns += column
            if strict_upper:
                selected = rows < columns
                rows, columns = rows[selected], columns[selected]
            yield rows, columns


def contact_pairs(
    contact_map,
    *,
    paired,
    strict_upper,
    atom_indices,
    atom_indices_2,
    output_indices,
    sorted_pairs,
    budget,
    caller,
):
    """Pack the existing contact-list contract without whole-map temporaries."""
    if paired and output_indices not in {"selection", "atom"}:
        return []
    positional = paired and output_indices == "selection"
    # Includes list overallocation and sorting references. These Python payload
    # estimates do not reserve allocator arenas or bound the process's RSS.
    item_bytes = _INDEX_BYTES if positional else _PAIR_BYTES
    containers = 4096 + len(contact_map) * (sys.getsizeof([]) + 2 * _POINTER_BYTES)
    slab_size = min(_BLOCK_ENTRIES, max((m.size for m in contact_map), default=0))
    scratch = 4096 + 80 * slab_size
    label_bytes = (
        np.dtype(np.int64).itemsize
        * (
            len(atom_indices)
            + (len(atom_indices_2) if atom_indices_2 is not None else 0)
        )
        if output_indices == "atom"
        else 0
    )
    fixed_bytes = contact_map.nbytes + containers + scratch + label_bytes
    require_output_budget(fixed_bytes, budget, caller)
    n_items = 0
    for matrix in contact_map:
        if strict_upper and not paired:
            n_items += sum(
                np.count_nonzero(matrix[row, row + 1 :])
                for row in range(min(matrix.shape))
            )
        else:
            n_items += np.count_nonzero(matrix)
        require_output_budget(fixed_bytes + n_items * item_bytes, budget, caller)

    query = (
        np.asarray(atom_indices, dtype=np.int64) if output_indices == "atom" else None
    )
    target = (
        (
            query
            if atom_indices_2 is None
            else np.asarray(atom_indices_2, dtype=np.int64)
        )
        if query is not None
        else None
    )
    output = []
    for matrix in contact_map:
        entries = []
        for block in _contact_blocks(matrix, paired=paired, strict_upper=strict_upper):
            if positional:
                entries.extend(block.tolist())
                continue
            rows, columns = (block, block) if paired else block
            if query is not None:
                rows, columns = query[rows], target[columns]
            packed = np.empty((len(rows), 2), dtype=np.int64)
            packed[:, 0], packed[:, 1] = rows, columns
            entries.extend(packed.tolist())
        if sorted_pairs:
            entries.sort()
        output.append(entries)
    return output


def _contact_group_labels(molecular_system, atom_indices, caller):
    from pandas import isna

    from molsysmt.basic import get

    labels = get(
        molecular_system, element="atom", selection=atom_indices, group_index=True
    )
    if labels is None:
        return None
    if len(labels) != len(atom_indices):
        raise StructuralInconsistencyError(
            reason="Group membership does not match the contact endpoint axis.",
            caller=caller,
        )
    return np.fromiter(
        (-1 if isna(index) else index for index in labels),
        dtype=np.int64,
        count=len(labels),
    )


def group_contact_pairs(
    contact_map,
    molecular_system,
    *,
    paired,
    strict_upper,
    atom_indices,
    atom_indices_2,
    sorted_pairs,
    budget,
    caller,
):
    """Project bounded slabs directly onto unique pairs of source group labels."""
    containers = 4096 + len(contact_map) * (sys.getsizeof([]) + 2 * _POINTER_BYTES)
    if not contact_map.size:
        require_output_budget(containers, budget, caller)
        return [[] for _ in contact_map]

    slab_size = min(_BLOCK_ENTRIES, contact_map[0].size)
    scratch = 4096 + 128 * slab_size
    n_labels = len(atom_indices)
    if atom_indices_2 is not None:
        n_labels += len(atom_indices_2)
    # Include the membership query's boxed values and the packed labels.
    label_bytes = n_labels * (_INDEX_BYTES + np.dtype(np.int64).itemsize)
    fixed_bytes = contact_map.nbytes + containers + scratch + label_bytes
    require_output_budget(fixed_bytes, budget, caller)

    query = _contact_group_labels(molecular_system, atom_indices, caller)
    target = (
        query
        if atom_indices_2 is None
        else _contact_group_labels(molecular_system, atom_indices_2, caller)
    )
    if query is None or target is None:
        return [[] for _ in contact_map]

    output = []
    packed_bytes = 0
    for matrix in contact_map:
        seen = {}
        for block in _contact_blocks(matrix, paired=paired, strict_upper=strict_upper):
            rows, columns = (block, block) if paired else block
            for left, right in zip(
                query[rows].tolist(), target[columns].tolist(), strict=True
            ):
                if left < 0 or right < 0:
                    continue
                if strict_upper and left > right:
                    left, right = right, left
                pair = (left, right)
                if pair not in seen:
                    require_output_budget(
                        fixed_bytes
                        + packed_bytes
                        + (len(seen) + 1) * (_GROUP_PAIR_KEY_BYTES + _PAIR_BYTES),
                        budget,
                        caller,
                    )
                    seen[pair] = None
        entries = [list(pair) for pair in seen]
        del seen
        if sorted_pairs:
            entries.sort()
        output.append(entries)
        packed_bytes += len(entries) * _PAIR_BYTES
    return output
