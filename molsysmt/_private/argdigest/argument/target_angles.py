import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError

from ._quantity_parsing import parse_quantity_string


def digest_target_angles(target_angles, caller=None):
    return _quartet_angles(target_angles, "target_angles", caller)


def _quartet_angles(angles, argument, caller):
    try:
        q = (
            parse_quantity_string(argument, angles, caller)
            if isinstance(angles, str)
            else angles
        )
        if not puw.is_quantity(q):
            raise ValueError
        raw = np.asanyarray(puw.get_value(q))
        if raw.dtype.kind not in "iuf" or np.ma.is_masked(raw):
            raise ValueError
        if (
            not (puw.has_unit(q, "degrees") or puw.has_unit(q, "radians"))
            or raw.ndim > 1
        ):
            raise ValueError
        values = np.atleast_1d(
            np.asarray(puw.get_value(q, to_unit="radians"), dtype=np.float64)
        )
        if not np.isfinite(values).all():
            raise ValueError
        return values
    except Exception as error:
        raise ArgumentError(
            argument,
            value=angles,
            caller=caller,
            message="Supply one finite angle per quartet in degrees or radians.",
            cause=error,
        ) from error
