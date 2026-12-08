"""Guarding the particle axis shared by AMBER parameters and OpenMM."""

from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt._private.variables import is_all


def require_complete_inventory(topology, atom_indices, *, method):
    """Require every source particle in order for a parameterized route."""
    if not is_all(atom_indices) and (
        len(atom_indices) != topology.getNumAtoms()
        or any(index != position for position, index in enumerate(atom_indices))
    ):
        raise NotImplementedMethodError(
            method=method,
            message="The AMBER parameter reader requires the complete atom inventory in source order.",
        )
