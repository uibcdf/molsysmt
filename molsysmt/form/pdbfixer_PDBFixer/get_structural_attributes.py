#######################################################################################
########### THE FOLLOWING LINES NEED TO BE CUSTOMIZED FOR EVERY CLASS  ################
#######################################################################################

import types

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

form = "pdbfixer.PDBFixer"


def _selected_structure_indices(item, structure_indices):
    """Resolve positions on PDBFixer's single structure axis."""
    from molsysmt.basic._index_validation import validate_structure_indices

    return validate_structure_indices(
        item, structure_indices, form, count_getter=lambda _: 1
    )


def _coordinates(item, indices, structure_indices):
    """Gather selected OpenMM positions with their source unit."""
    from molsysmt.basic._index_validation import validate_element_indices
    from molsysmt.form.openmm_Modeller.get_structural_attributes import (
        _coordinates_quantity,
    )

    atoms = validate_element_indices(
        item,
        indices,
        "atom",
        "indices",
        form,
        count_getter=lambda _: item.topology.getNumAtoms(),
    )
    if atoms is None or structure_indices is None or item.positions is None:
        return None
    from ._selection import check_positions

    check_positions(item, _coordinates)
    return _coordinates_quantity(item, atoms, structure_indices)


## From atom


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting coordinates from atom in form pdbfixer.PDBFixer.


    Parameters
    ----------
    item : molecular system
        PDBFixer source with one coordinate structure.
    indices : int or array_like or str, default='all'
        Source atom positions in request order, including repeated positions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions on the single-structure axis. Repeated zeros repeat the source
        structure, an empty list selects zero structures and None omits geometry.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Selected coordinates of shape (n_structures, n_atoms, 3) in the
        configured length unit.


    .. versionadded:: 1.0.0
    """
    coordinates = _coordinates(
        item, indices, _selected_structure_indices(item, structure_indices)
    )
    return None if coordinates is None else puw.standardize(coordinates)


## From system


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting n structures from system in form pdbfixer.PDBFixer.


    Parameters
    ----------
    item : molecular system
        PDBFixer source with one coordinate structure.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions on the single-structure axis. Repeated zeros repeat the source
        structure, an empty list selects zero structures and None omits geometry.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Number of selected entries on the structure axis.


    .. versionadded:: 1.0.0
    """
    if structure_indices is None:
        return 0
    if is_all(structure_indices):
        return 1
    return len(_selected_structure_indices(item, structure_indices))


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box from system in form pdbfixer.PDBFixer.


    Parameters
    ----------
    item : molecular system
        PDBFixer source with one coordinate structure.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions on the single-structure axis. Repeated zeros repeat the source
        structure, an empty list selects zero structures and None omits geometry.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Selected box vectors of shape (n_structures, 3, 3) in the configured
        length unit, or None if the source has no box or geometry is omitted.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.openmm_Topology import get_box_from_system as get_topology_box

    return get_topology_box(
        item.topology,
        structure_indices=_selected_structure_indices(item, structure_indices),
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_time_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting time from system in form pdbfixer.PDBFixer.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    return None


@arg_digest(form=form)
def get_structure_id_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting structure id from system in form pdbfixer.PDBFixer.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    return None


# List of functions to be imported

__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
