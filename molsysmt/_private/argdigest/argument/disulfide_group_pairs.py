"""Validating explicit zero-based residue pairs for disulfide assembly."""

import numpy as np

from molsysmt._private.smonitor import ArgumentError

from ._correspondence_axes import _has_units


def digest_disulfide_group_pairs(disulfide_group_pairs, caller=None):
    if disulfide_group_pairs is None:
        return np.empty((0, 2), dtype=np.int64)
    # NumPy otherwise turns True into the first residue index after ACE.
    invalid = _has_units(disulfide_group_pairs) or np.ma.is_masked(
        disulfide_group_pairs
    )
    if isinstance(disulfide_group_pairs, (list, tuple)):
        for row in disulfide_group_pairs:
            invalid |= _has_units(row) or np.ma.is_masked(row)
            if isinstance(row, (list, tuple)):
                invalid |= any(
                    isinstance(i, (bool, np.bool_)) or _has_units(i) for i in row
                )
            elif isinstance(row, np.ndarray):
                invalid |= row.dtype.kind == "b"
    if invalid:
        raise ArgumentError(
            "disulfide_group_pairs", value=disulfide_group_pairs, caller=caller
        )
    try:
        pairs = np.asarray(disulfide_group_pairs)
    except (TypeError, ValueError, OverflowError) as error:
        raise ArgumentError(
            "disulfide_group_pairs", value=disulfide_group_pairs, caller=caller
        ) from error
    if (
        pairs.ndim != 2
        or pairs.shape[1] != 2
        or pairs.dtype.kind not in "iu"
        or np.any(pairs < 0)
        or np.any(pairs > np.iinfo(np.int64).max)
        or np.any(pairs[:, 0] == pairs[:, 1])
    ):
        raise ArgumentError(
            "disulfide_group_pairs", value=disulfide_group_pairs, caller=caller
        )
    return pairs.astype(np.int64, copy=True)
