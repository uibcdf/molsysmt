import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError


def _length_values_nm(value, argname, caller):
    """Normalize a length before exposing its magnitude to a NumPy kernel."""
    if type(value) is np.ndarray:
        return np.asarray(value, dtype=np.float64)
    if isinstance(value, np.ndarray):
        # Some providers store the unit on an ndarray subclass. Coercing
        # first would silently discard the scale and even the dimension.
        if not puw.is_quantity(value):
            if hasattr(value, "units") or hasattr(value, "unit"):
                raise ArgumentError(argname, value=value, caller=caller, message=None)
            return np.asarray(value, dtype=np.float64)
        if not puw.check(value, dimensionality={"[L]": 1}):
            raise ArgumentError(argname, value=value, caller=caller, message=None)
        value = puw.convert(value, to_form="pint", to_unit="nm")
    elif puw.has_unit(value, "nm") is not True:
        if not puw.check(value, dimensionality={"[L]": 1}):
            raise ArgumentError(argname, value=value, caller=caller, message=None)
        value = puw.fast_track.to_nanometers(value)
    return np.asarray(puw.get_value(value), dtype=np.float64)


def normalize_lengths_to_nm_array(value, argname, caller=None):
    array = _length_values_nm(value, argname, caller)

    if array.ndim == 1:
        if array.shape[0] != 3:
            raise ArgumentError(argname, value=value, caller=caller, message=None)
        return np.expand_dims(array, axis=0)

    if array.ndim == 2 and array.shape[1] == 3:
        return array

    raise ArgumentError(argname, value=value, caller=caller, message=None)


def normalize_box_to_nm_array(value, argname, caller=None):
    if value is None:
        return None

    array = _length_values_nm(value, argname, caller)

    if array.ndim == 2:
        if array.shape != (3, 3):
            raise ArgumentError(argname, value=value, caller=caller, message=None)
        return np.expand_dims(array, axis=0)

    if array.ndim == 3 and array.shape[1:] == (3, 3):
        return array

    raise ArgumentError(argname, value=value, caller=caller, message=None)
