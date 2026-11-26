import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError


def digest_force_tolerance(force_tolerance, caller=None):
    if force_tolerance is None:
        return None
    try:
        if isinstance(force_tolerance, str):
            force_tolerance = puw.parse.parse(force_tolerance)
        value = np.asarray(puw.get_value(force_tolerance, to_unit="kJ/(mol*nm)"))
        if value.ndim == 0 and np.isfinite(value) and value > 0:
            return puw.quantity(float(value), "kJ/(mol*nm)")
    except (TypeError, ValueError, AttributeError) as error:
        raise ArgumentError(
            "force_tolerance", value=force_tolerance, caller=caller
        ) from error
    raise ArgumentError("force_tolerance", value=force_tolerance, caller=caller)
