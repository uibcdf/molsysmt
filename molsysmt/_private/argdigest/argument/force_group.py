from numbers import Integral

from molsysmt._private.smonitor import ArgumentError


def _is_force_group(value):
    return (
        isinstance(value, Integral) and not isinstance(value, bool) and 0 <= value < 32
    )


def digest_force_group(force_group, caller=None):
    if force_group is None:
        return None
    if _is_force_group(force_group):
        return int(force_group)
    raise ArgumentError("force_group", value=force_group, caller=caller)
