"""Expose a static periodic cell when supplied to the OpenMM reader."""

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

__all__ = ["get_box_from_system", "get_n_structures_from_system"]


@arg_digest(form="openmm.GromacsTopFile")
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """Reading the optional OpenMM cell in the active length unit, nm by default.

    Parameters
    ----------
    item : openmm.GromacsTopFile
        Parsed GROMACS topology.
    structure_indices : array-like of int or str, default='all'
        Structure positions in the requested order.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    quantity or None
        Periodic vectors with shape (n_structures, 3, 3), in nm by default.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.openmm_Topology.get_structural_attributes import (
        get_box_from_system as read,
    )

    return read(item.topology, structure_indices=structure_indices, skip_digestion=True)


@arg_digest(form="openmm.GromacsTopFile")
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """Counting selected occurrences of the optional static cell.

    Parameters
    ----------
    item : openmm.GromacsTopFile
        Parsed GROMACS topology.
    structure_indices : array-like of int or str, default='all'
        Structure positions in the requested order.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    int
        Selected structure count, zero when no structure data are attached.

    .. versionadded:: 1.0.0
    """
    if item.topology.getPeriodicBoxVectors() is None:
        return 0
    return 1 if is_all(structure_indices) else len(structure_indices)
