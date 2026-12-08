from numbers import Integral

import numpy as np

from molsysmt._private.smonitor import ArgumentError

from .force_group import _is_force_group


def digest_force_groups(force_groups, caller=None):
    if force_groups is None:
        return None
    values = (force_groups,) if isinstance(force_groups, Integral) else force_groups
    if isinstance(values, (list, tuple, set, frozenset, np.ndarray)) and (
        not isinstance(values, np.ndarray) or values.ndim == 1
    ):
        if all(_is_force_group(value) for value in values):
            return {int(value) for value in values}
    raise ArgumentError(
        "force_groups",
        value=force_groups,
        caller=caller,
        message="force_groups must contain integer OpenMM group indices from 0 to 31.",
    )
