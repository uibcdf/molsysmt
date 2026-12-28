"""Normalize a nonnegative dimensionless multiplier."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError


def digest_scale(scale, caller=None):
    value = scale
    if puw.is_quantity(scale):
        # Radians also have empty physical dimensions. Require an unscaled fraction.
        if puw.get_unit(puw.convert(scale, to_form="pint")) != puw.unit(
            "dimensionless"
        ):
            raise ArgumentError("scale", value=scale, caller=caller)
        value = puw.get_value(scale, to_unit="dimensionless")
    if np.ma.is_masked(value):
        raise ArgumentError("scale", value=scale, caller=caller)
    array = np.asarray(value)
    if (
        array.ndim
        or array.dtype.kind not in "iuf"
        or not np.isfinite(array)
        or array < 0
    ):
        raise ArgumentError("scale", value=scale, caller=caller)
    return float(array)
