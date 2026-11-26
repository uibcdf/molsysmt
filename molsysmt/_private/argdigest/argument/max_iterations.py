from numbers import Integral

from molsysmt._private.smonitor import ArgumentError


def digest_max_iterations(max_iterations, caller=None):
    if (
        isinstance(max_iterations, Integral)
        and not isinstance(max_iterations, bool)
        and max_iterations >= 0
    ):
        return int(max_iterations)
    raise ArgumentError("max_iterations", value=max_iterations, caller=caller)
