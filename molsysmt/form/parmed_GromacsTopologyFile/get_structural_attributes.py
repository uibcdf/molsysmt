"""Expose the attached ParmEd structure axis without using a topology pipe."""

from molsysmt._private.argdigest import arg_digest
from molsysmt.form.parmed_Structure import get_structural_attributes as _read

_FORM = "parmed.GromacsTopologyFile"
__all__ = [
    "get_coordinates_from_atom",
    "get_coordinates_from_system",
    "get_box_from_system",
    "get_b_factor_from_atom",
    "get_b_factor_from_system",
    "get_n_structures_from_system",
]


@arg_digest(form=_FORM)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """Reading attached coordinates in the active length unit, nm by default.

    Parameters
    ----------
    item : parmed.GromacsTopologyFile
        Parsed GROMACS topology.
    indices : array-like of int or str, default='all'
        Atom positions to query in order, including repetitions.
    structure_indices : array-like of int or str, default='all'
        Structure positions in the requested order.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    quantity or None
        Positions with shape (n_structures, n_atoms, 3), in nm by default.

    .. versionadded:: 1.0.0
    """
    return _read.get_coordinates_from_atom(
        item, indices=indices, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=_FORM)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """Reading all attached atomic positions in nm by default.

    Parameters
    ----------
    item : parmed.GromacsTopologyFile
        Parsed GROMACS topology.
    structure_indices : array-like of int or str, default='all'
        Structure positions in the requested order.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    quantity or None
        Positions in source atom order, in nm by default.

    .. versionadded:: 1.0.0
    """
    return get_coordinates_from_atom(
        item, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=_FORM)
def get_b_factor_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """Reading available displacement factors for selected positions in squared nm by default.

    Parameters
    ----------
    item : parmed.GromacsTopologyFile
        Parsed GROMACS topology.
    indices : array-like of int or str, default='all'
        Atom positions to query in order, including repetitions.
    structure_indices : array-like of int or str, default='all'
        Structure positions in the requested order.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    quantity or None
        Displacement factors in square nm by default. ParmEd supplies one
        value per atom. An all-zero column is treated as unavailable.

    .. versionadded:: 1.0.0
    """
    return _read.get_b_factor_from_atom(
        item, indices=indices, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=_FORM)
def get_b_factor_from_system(item, structure_indices="all", skip_digestion=False):
    """Reading the attached B factors of all atoms in the selected structures.

    Parameters
    ----------
    item : parmed.GromacsTopologyFile
        Parsed GROMACS topology with optional attached structures.
    structure_indices : array-like of int or str, default='all'
        Structure positions in the requested order.
    skip_digestion : bool, default=False
        Skip validation for checked arguments.

    Returns
    -------
    quantity or None
        B factors of shape (n_structures, n_atoms) in nm² when available.

    .. versionadded:: 1.0.0
    """
    return _read.get_b_factor_from_system(
        item, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=_FORM)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """Reading shared or per-structure cell vectors in nm by default.

    Parameters
    ----------
    item : parmed.GromacsTopologyFile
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
    return _read.get_box_from_system(
        item, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=_FORM)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """Counting the effective ParmEd coordinate or cell records.

    Parameters
    ----------
    item : parmed.GromacsTopologyFile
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
    return _read.get_n_structures_from_system(
        item, structure_indices=structure_indices, skip_digestion=True
    )
