import types

import numpy as np

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all
from molsysmt.form._coordinate_files import quantity_nm, read_text, text_shape

form = "file:xyz"


@arg_digest(form=form)
def get_n_atoms_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting n atoms from system in form file:xyz.


    Parameters
    ----------
    item : molecular system
        ASCII dump with counts followed by one xyz triplet in nm per line.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Atom count declared by the coordinate stream.


    .. versionadded:: 1.0.0
    """
    _, n_atoms = text_shape(item)
    return n_atoms


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting n structures from system in form file:xyz.


    Parameters
    ----------
    item : molecular system
        ASCII dump with counts followed by one xyz triplet in nm per line.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Number of selected structures, counting repetitions.


    .. versionadded:: 1.0.0
    """
    n_structures, _ = text_shape(item)
    if not is_all(structure_indices):
        return len(structure_indices)
    return n_structures


@arg_digest(form=form)
def get_structure_index_from_system(
    item, structure_indices="all", skip_digestion=False
):
    """
    Getting structure index from system in form file:xyz.


    Parameters
    ----------
    item : molecular system
        ASCII dump with counts followed by one xyz triplet in nm per line.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list of int
        Selected zero-based structure positions, retaining repetitions.


    .. versionadded:: 1.0.0
    """
    n_structures, _ = text_shape(item)
    output = np.arange(n_structures, dtype=int)
    if not is_all(structure_indices):
        output = output[structure_indices]
    return output.tolist()


@arg_digest(form=form)
def get_atom_index_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting atom index from atom in form file:xyz.


    Parameters
    ----------
    item : molecular system
        ASCII dump with counts followed by one xyz triplet in nm per line.
    indices : object, default='all'
        Atom positions in request order, including repetitions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list of int
        Selected zero-based atom positions, retaining repetitions.


    .. versionadded:: 1.0.0
    """
    _, n_atoms = text_shape(item)
    output = np.arange(n_atoms)
    if not is_all(indices):
        output = output[indices]
    return output.tolist()


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting coordinates from atom in form file:xyz.


    Parameters
    ----------
    item : molecular system
        ASCII dump with counts followed by one xyz triplet in nm per line.
    indices : object, default='all'
        Atom positions in request order, including repetitions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Coordinates shaped (n_structures, n_atoms, 3) in the active length unit.


    .. versionadded:: 1.0.0
    """
    if indices is None or structure_indices is None:
        return None
    return quantity_nm(read_text(item, indices, structure_indices))


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting coordinates from system in form file:xyz.


    Parameters
    ----------
    item : molecular system
        ASCII dump with counts followed by one xyz triplet in nm per line.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Coordinates shaped (n_structures, n_atoms, 3) in the active length unit.


    .. versionadded:: 1.0.0
    """
    return get_coordinates_from_atom(
        item, structure_indices=structure_indices, skip_digestion=True
    )


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
