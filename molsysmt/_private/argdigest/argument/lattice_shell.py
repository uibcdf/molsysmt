from numbers import Integral

from molsysmt._private.smonitor import ArgumentError


def digest_lattice_shell(lattice_shell, caller=None):
    if isinstance(lattice_shell, Integral) and not isinstance(lattice_shell, bool):
        if lattice_shell >= 0:
            return int(lattice_shell)
    raise ArgumentError("lattice_shell", value=lattice_shell, caller=caller)
