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


def _evaluate(block, xyz, rows, columns, caller):
    exceptions = tuple(
        classify_exceptions(native_exceptions(block["exceptions"]), caller)
    )
    parameters = np.column_stack((block["charge"], block["sigma"], block["epsilon"]))
    recipe = dict(cutoff_distance_nm=None, combining_rule=block["combining_rule"])

    def total(left, right, *, internal=False):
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
        return arrays[2]

    if columns is None:
        return total(rows, rows, internal=True)[0, 0]

    left, row_index = _distinct_sets(rows)
    right, col_index = _distinct_sets(columns)
    if _disjoint(left) and _disjoint(right):
        values = total(left, right)
    else:
        # A particle can contribute to more than one cell. Evaluate each
        # distinct pair of sets without allocating pair membership arrays.
        values = np.zeros((len(left), len(right)))
        for i, row in enumerate(left):
            for j, column in enumerate(right):
                if row and column:
                    values[i, j] = total([row], [column])[0, 0]
    return values[np.ix_(row_index, col_index)]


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
            values = _evaluate(block, xyz, rows, columns, caller)
    except (FloatingPointError, OverflowError):
        _reject(
            request,
            caller,
            "singular_or_nonfinite_interaction",
            "A selected particle pair has a singular or nonfinite interaction.",
        )
    if captures_outputs():
        record_execution("particle_model", **model_evidence(source, request, unused))
        record_execution(
            "non_bonded_geometry",
            virtual_site_policy="recompute",
            coordinates_nm_sha256=coordinates_nm_sha256(xyz),
        )
    return values, rows, columns
