import numpy as np

from molsysmt._private.smonitor import ArgumentError

from .target_angles import _quartet_angles


def digest_half_widths(half_widths, caller=None):
    if half_widths is None:
        return None
    angles = _quartet_angles(half_widths, "half_widths", caller)
    if np.any(angles < 0) or np.any(angles > np.pi):
        raise ArgumentError(
            "half_widths",
            value=half_widths,
            caller=caller,
            message="Each angular half-width must lie between zero and pi radians.",
        )
    return angles
