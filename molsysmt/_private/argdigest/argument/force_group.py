from numbers import Integral

from molsysmt._private.smonitor import ArgumentError


def digest_force_group(force_group, caller=None):
    if force_group is None:
        return None
    if (
        isinstance(force_group, Integral)
        and not isinstance(force_group, bool)
        and 0 <= force_group < 32
    ):
        return int(force_group)
    raise ArgumentError("force_group", value=force_group, caller=caller)
