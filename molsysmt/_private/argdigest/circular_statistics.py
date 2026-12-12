"""Validate one angular series without reshaping other angular operations."""

from numbers import Real

import numpy as np

from molsysmt._private.smonitor import ArgumentError

from .argument.return_recorda import digest_return_recorda
from .argument.skip_digestion import digest_skip_digestion

DIGEST_OPTIONS = {
    "digestion_source": __name__,
    "digestion_style": "registry",
    "strictness": "error",
}


def _angles(angles, caller=None):
    from molsysmt import pyunitwizard as puw

    try:
        if not puw.is_quantity(angles) or not (
            puw.has_unit(angles, "radians") or puw.has_unit(angles, "degrees")
        ):
            raise ValueError("Expected explicit radians or degrees.")
        raw = puw.get_value(angles)
        if np.ma.isMaskedArray(raw):
            raise ValueError("Represent missing angles as NaN.")
        values = np.asarray(raw)
        if values.dtype.kind not in "iuf" or (
            values.ndim > 1 and values.shape[1:] != (1,)
        ):
            raise ValueError("Expected one real angular series.")
        unit = puw.get_unit(angles)
        with np.errstate(over="raise"):
            series = puw.quantity(
                values.astype(np.float64, copy=False).reshape(-1), unit
            )
            radians = np.asarray(puw.get_value(series, to_unit="radians"))
        if np.any(np.isinf(radians)):
            raise ValueError("Infinite angles have no direction.")
        return radians, str(unit)
    except Exception as error:
        raise ArgumentError(
            "angles",
            caller=caller,
            message="Supply a scalar, vector or single column in degrees or radians. Use NaN for missing angles.",
            cause=error,
        ) from error


def _weights(weights, caller=None):
    if weights is None:
        return None
    from molsysmt import pyunitwizard as puw

    try:
        if (
            not isinstance(weights, (list, tuple, np.ndarray))
            or np.ma.isMaskedArray(weights)
            or puw.is_quantity(weights)
        ):
            raise ValueError("Expected unit-free weights.")
        if isinstance(weights, (list, tuple)) and any(
            isinstance(value, (bool, np.bool_)) or not isinstance(value, Real)
            for value in weights
        ):
            raise ValueError("Expected non-boolean real weights.")
        array = np.asarray(weights)
        if array.ndim != 1 or array.dtype.kind not in "iuf":
            raise ValueError("Expected a real vector.")
        with np.errstate(over="raise"):
            array = array.astype(np.float64, copy=False)
        if not np.isfinite(array).all() or np.any(array < 0):
            raise ValueError("Invalid weight.")
        return array
    except Exception as error:
        raise ArgumentError(
            "weights",
            caller=caller,
            message="Supply a vector of finite, non-negative, unit-free weights.",
            cause=error,
        ) from error


ARGUMENT_DIGESTERS = {
    "angles": _angles,
    "weights": _weights,
    "skip_digestion": digest_skip_digestion,
    "return_recorda": digest_return_recorda,
}
