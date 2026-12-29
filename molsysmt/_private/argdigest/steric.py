"""Shared validation for steric geometry screens and their callers."""

from numbers import Integral

import numpy as np

from molsysmt._private.smonitor import ArgumentError

from .argument._correspondence_axes import flat_axis
from .argument._quantity_parsing import parse_quantity_string
from .argument.molecular_system import digest_molecular_system
from .argument.pbc import digest_pbc
from .argument.return_recorda import digest_return_recorda
from .argument.skip_digestion import digest_skip_digestion
from .argument.syntax import digest_syntax

DIGEST_OPTIONS = {
    "digestion_source": __name__,
    "digestion_style": "registry",
    "strictness": "error",
}


def _axis(value, name, caller):
    if isinstance(value, str):
        return value
    return flat_axis(value, name, caller, allow_boolean=True)


def _integer(value, name, caller, minimum=0):
    if isinstance(value, Integral) and not isinstance(value, bool) and value >= minimum:
        return int(value)
    raise ArgumentError(name, value=value, caller=caller)


def _pairs(value, name, caller):
    if value is None:
        return []
    if isinstance(value, (tuple, list)) or (
        isinstance(value, np.ndarray) and value.ndim != 0
    ):
        result = set()
        for pair in value:
            axis = flat_axis(pair, name, caller)
            if not isinstance(axis, np.ndarray) or len(axis) != 2 or axis[0] == axis[1]:
                raise ArgumentError(name, value=pair, caller=caller)
            result.add(tuple(sorted(axis.tolist())))
        return sorted(result)
    raise ArgumentError(name, value=value, caller=caller)


def _threshold(overlap_threshold, caller=None):
    from molsysmt import pyunitwizard as puw

    value = overlap_threshold
    if isinstance(value, str):
        value = parse_quantity_string("overlap_threshold", value, caller)
    try:
        raw = np.asarray(puw.get_value(value, to_unit="nm"))
        if raw.ndim == 0 and raw.dtype.kind in "iuf" and np.isfinite(raw):
            return puw.quantity(float(raw), "nm")
    except Exception as error:
        raise ArgumentError("overlap_threshold", caller=caller, cause=error) from error
    raise ArgumentError("overlap_threshold", value=value, caller=caller)


def _depth(exclude_bonded_within, caller=None):
    depth = _integer(exclude_bonded_within, "exclude_bonded_within", caller)
    if depth <= 3:
        return depth
    raise ArgumentError("exclude_bonded_within", value=depth, caller=caller)


def _definition(radius_definition, caller=None):
    if isinstance(radius_definition, str) and radius_definition in ("vdw", "protor"):
        return radius_definition
    raise ArgumentError("radius_definition", value=radius_definition, caller=caller)


def _boolean(value, name, caller):
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    raise ArgumentError(name, value=value, caller=caller)


def _groups(group_indices, caller=None):
    axis = flat_axis(group_indices, "group_indices", caller)
    if not isinstance(axis, np.ndarray) or not len(axis) or len(set(axis)) != len(axis):
        raise ArgumentError("group_indices", value=group_indices, caller=caller)
    return axis.tolist()


ARGUMENT_DIGESTERS = {
    "group_indices": _groups,
    "move_existing": lambda move_existing, caller=None: _boolean(
        move_existing, "move_existing", caller
    ),
    "max_attempts": lambda max_attempts, caller=None: _integer(
        max_attempts, "max_attempts", caller, 1
    ),
    "max_candidates": lambda max_candidates, caller=None: _integer(
        max_candidates, "max_candidates", caller, 1
    ),
    "molecular_system": digest_molecular_system,
    "selection": lambda selection, caller=None: _axis(selection, "selection", caller),
    "selection_2": lambda selection_2, caller=None: _axis(
        selection_2, "selection_2", caller
    ),
    "mobile_selection": lambda mobile_selection, caller=None: _axis(
        mobile_selection, "mobile_selection", caller
    ),
    "structure_index": lambda structure_index, caller=None: _integer(
        structure_index, "structure_index", caller
    ),
    "radius_definition": _definition,
    "overlap_threshold": _threshold,
    "exclude_bonded_within": _depth,
    "excluded_pairs": lambda excluded_pairs, caller=None: _pairs(
        excluded_pairs, "excluded_pairs", caller
    ),
    "exception_pairs": lambda exception_pairs, caller=None: _pairs(
        exception_pairs, "exception_pairs", caller
    ),
    "include_hydrogens": lambda include_hydrogens, caller=None: _boolean(
        include_hydrogens, "include_hydrogens", caller
    ),
    "pair_minima": lambda pair_minima, caller=None: _boolean(
        pair_minima, "pair_minima", caller
    ),
    "pbc": digest_pbc,
    "max_witnesses": lambda max_witnesses, caller=None: _integer(
        max_witnesses, "max_witnesses", caller
    ),
    "syntax": digest_syntax,
    "return_recorda": digest_return_recorda,
    "skip_digestion": digest_skip_digestion,
}
