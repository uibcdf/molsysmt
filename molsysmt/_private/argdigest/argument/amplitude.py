import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError

from ._quantity_parsing import parse_quantity_string


def digest_amplitude(amplitude, caller=None):
    if amplitude is None:
        return None
    try:
        q = (
            parse_quantity_string("amplitude", amplitude, caller)
            if isinstance(amplitude, str)
            else amplitude
        )
        if not puw.is_quantity(q):
            raise ValueError
        raw = np.asanyarray(puw.get_value(q))
        if raw.dtype.kind not in "iuf" or np.ma.is_masked(raw):
            raise ValueError
        if raw.ndim or not puw.are_compatible(q, "1 kJ/mol"):
            raise ValueError
        value = float(puw.get_value(q, to_unit="kJ/mol"))
        if not np.isfinite(value) or value <= 0:
            raise ValueError
        return value
    except Exception as error:
        raise ArgumentError(
            "amplitude",
            value=amplitude,
            caller=caller,
            message="Supply a finite positive scalar energy per mole.",
            cause=error,
        ) from error
