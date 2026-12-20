"""Evaluate explicit native nonperiodic pair energies on the query's axes."""

from itertools import chain

import numpy as np

from molsysmt._private.mechanical_identity import coordinates_nm_sha256
from molsysmt._private.mechanical_model import disclose_unused_parameters
from molsysmt._private.particle_evaluation import (
    model_evidence,
    pair_atom_positions_nm,
)
from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt._recorda import captures_outputs, record_execution

from ._non_bonded_sum import partition_axis, partition_exceptions, sum_pair_terms
from ._pair_parameters import classify_exceptions, native_exceptions
from ._particle_partitions import particle_partitions
from ._particle_positions import particle_positions_nm

# Bound the intermediate group matrix to this many cells or the requested
# matrix size, whichever is larger.
_GROUP_MATRIX_CELLS = 65_536


def _reject(request, caller, reason, message):
    error = StructuralInconsistencyError(reason=message, caller=caller)
    error.extra["particle_selection"] = dict(reason=reason, **request.facts)
    raise error


def _distinct_sets(partitions):
    sets = {}
    for row in partitions:
        key = tuple(row)
        if key not in sets:
            sets[key] = len(sets)
    return list(sets), [sets[tuple(row)] for row in partitions]


def _disjoint(partitions):
    return len(set(chain.from_iterable(partitions))) == sum(map(len, partitions))


def _membership_groups(selections):
    """Group particles that belong to exactly the same output selections."""
    particle_memberships = {}
    for index, selection in enumerate(selections):
        for particle in selection:
            particle_memberships.setdefault(particle, []).append(index)
    groups = {}
    for particle, memberships in particle_memberships.items():
        groups.setdefault(tuple(memberships), []).append(particle)
    group_indices = [[] for _ in selections]
    for group_index, memberships in enumerate(groups):
        for selection_index in memberships:
            group_indices[selection_index].append(group_index)
    return list(groups.values()), group_indices


def _sum_group_rows(values, group_indices):
    return np.stack([values[indices].sum(axis=0) for indices in group_indices])


def _grouped_values(terms, left, right):
    """Sum each distinct particle pair once when grouping reduces the work."""
    groups_left, row_groups = _membership_groups(left)
    groups_right, col_groups = _membership_groups(right)
    nl, nr = len(groups_left), len(groups_right)
    if nl * nr > max(_GROUP_MATRIX_CELLS, len(left) * len(right)):
        return None

    left_first = len(left) * nr <= nl * len(right)
    row_memberships, col_memberships = (
        sum(map(len, row_groups)),
        sum(map(len, col_groups)),
    )
    additions = (
        row_memberships * nr + col_memberships * len(left)
        if left_first
        else col_memberships * nl + row_memberships * len(right)
    )
    unique_pairs = sum(map(len, groups_left)) * sum(map(len, groups_right))
    candidate_pairs = sum(map(len, left)) * sum(map(len, right))
    if unique_pairs + additions >= candidate_pairs:
        return None

    def reassemble(values):
        if left_first:
            return _sum_group_rows(_sum_group_rows(values, row_groups).T, col_groups).T
        return _sum_group_rows(_sum_group_rows(values.T, col_groups).T, row_groups)

    try:
        coulomb, lj, _ = terms(groups_left, groups_right)
        return reassemble(coulomb) + reassemble(lj)
    except (FloatingPointError, OverflowError):
        # Grouping changes the order of additions. Retry in the original
        # cell order if the grouped intermediate cannot be represented.
        return None


def _separate_values(terms, left, right):
    values = np.zeros((len(left), len(right)))
    for i, row in enumerate(left):
        for j, column in enumerate(right):
            if row and column:
                values[i, j] = terms([row], [column])[2][0, 0]
    return values


def _evaluate(block, xyz, rows, columns, caller):
    exceptions = tuple(
        classify_exceptions(native_exceptions(block["exceptions"]), caller)
    )
    parameters = np.column_stack((block["charge"], block["sigma"], block["epsilon"]))
    recipe = dict(cutoff_distance_nm=None, combining_rule=block["combining_rule"])

    def terms(left, right, *, internal=False):
        axes = partition_axis(left), partition_axis(right)
        a, b = (axis[0] for axis in axes)
        _, _, tiles, replacements = partition_exceptions(
            exceptions, a, b, internal=internal
        )
        arrays, _, _ = sum_pair_terms(
            xyz,
            parameters,
            axes,
            tiles,
            replacements,
            recipe,
            (len(left), len(right)),
            internal=internal,
        )
        return arrays

    if columns is None:
        return terms(rows, rows, internal=True)[2][0, 0], "internal"

    left, row_index = _distinct_sets(rows)
    right, col_index = _distinct_sets(columns)
    if not any(left) or not any(right):
        values, strategy = np.zeros((len(left), len(right))), "empty"
    elif _disjoint(left) and _disjoint(right):
        values, strategy = terms(left, right)[2], "disjoint"
    else:
        values = _grouped_values(terms, left, right)
        if values is None:
            values, strategy = (
                _separate_values(terms, left, right),
                "separate_set_pairs",
            )
        else:
            strategy = "membership_groups"
    return values[np.ix_(row_index, col_index)], strategy


def evaluate(source, request, rows, columns, caller):
    """Return values in kJ/mol and the effective particle axes."""
    atoms = pair_atom_positions_nm(source, request, caller)
    block, facts = request
    rows, columns = particle_partitions(block, facts, rows, columns, caller=caller)
    unused = disclose_unused_parameters(source, caller=caller)
    if "combining_rule" not in block:
        _reject(
            request,
            caller,
            "missing_pair_parameters",
            "Declare the combining rule and the complete nonbonded exception table.",
        )
    xyz, reason = particle_positions_nm(block, atoms)
    if reason is not None:
        _reject(request, caller, reason, "The virtual site positions are undefined.")
    try:
        with np.errstate(invalid="raise", divide="raise", over="raise"):
            values, strategy = _evaluate(block, xyz, rows, columns, caller)
    except (FloatingPointError, OverflowError):
        _reject(
            request,
            caller,
            "singular_or_nonfinite_interaction",
            "A selected particle pair has a singular or nonfinite interaction.",
        )
    if captures_outputs():
        record_execution("particle_model", **model_evidence(source, request, unused))
        record_execution("non_bonded_sum", strategy=strategy)
        record_execution(
            "non_bonded_geometry",
            virtual_site_policy="recompute",
            coordinates_nm_sha256=coordinates_nm_sha256(xyz),
        )
    return values, rows, columns
