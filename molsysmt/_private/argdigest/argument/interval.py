from numbers import Integral

from molsysmt._private.smonitor import ArgumentError


def digest_interval(interval, caller=None):
    if (
        isinstance(interval, Integral)
        and not isinstance(interval, bool)
        and interval > 0
    ):
        return int(interval)
    raise ArgumentError("interval", value=interval, caller=caller)
