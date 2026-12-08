from numbers import Integral

from molsysmt._private.smonitor import ArgumentError


def digest_n_steps(n_steps, caller=None):
    if isinstance(n_steps, Integral) and not isinstance(n_steps, bool):
        if 1 <= n_steps <= 2**31 - 1:
            return int(n_steps)
    raise ArgumentError("n_steps", value=n_steps, caller=caller)
