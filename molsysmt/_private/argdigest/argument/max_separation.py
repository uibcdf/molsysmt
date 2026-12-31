from numbers import Integral

from molsysmt._private.smonitor import ArgumentError


def digest_max_separation(max_separation, caller=None):
    if max_separation is None:
        return None
    if (
        isinstance(max_separation, Integral)
        and not isinstance(max_separation, bool)
        and max_separation > 0
    ):
        return int(max_separation)
    raise ArgumentError("max_separation", value=max_separation, caller=caller)
