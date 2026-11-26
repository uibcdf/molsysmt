from numbers import Integral

from molsysmt._private.smonitor import ArgumentError


def digest_force_index(force_index, caller=None):
    if (
        isinstance(force_index, Integral)
        and not isinstance(force_index, bool)
        and force_index >= 0
    ):
        return int(force_index)
    raise ArgumentError("force_index", value=force_index, caller=caller)
