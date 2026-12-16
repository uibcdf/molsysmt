"""Resolve an optional saved mechanical parameter set by position."""

import numpy as np

from molsysmt._private.smonitor import ArgumentError


def digest_parameter_set_index(parameter_set_index, caller=None):
    if parameter_set_index is None:
        return None
    if (
        isinstance(parameter_set_index, (int, np.integer))
        and not isinstance(parameter_set_index, (bool, np.bool_))
        and parameter_set_index >= 0
    ):
        return int(parameter_set_index)
    raise ArgumentError("parameter_set_index", value=parameter_set_index, caller=caller)
