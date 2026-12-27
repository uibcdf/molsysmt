import types

import numpy as np

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all
from molsysmt.form._coordinate_files import binary_shape, quantity_nm, read_binary

form = "file:xyznpy"


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting n structures from system in form file:xyznpy.


    Parameters
    ----------
    item : molecular system
        NumPy shape record followed by a coordinate array in nm.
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
    if is_all(structure_indices):
        return binary_shape(item)[0]
    return len(structure_indices)


@arg_digest(form=form)
def get_structure_index_from_system(
    item, structure_indices="all", skip_digestion=False
):
    """
    Getting structure index from system in form file:xyznpy.


    Parameters
    ----------
    item : molecular system
        NumPy shape record followed by a coordinate array in nm.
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
    output = np.arange(binary_shape(item)[0], dtype=int)
    if not is_all(structure_indices):
        output = output[structure_indices]
    return output.tolist()


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting coordinates from atom in form file:xyznpy.


    Parameters
    ----------
    item : molecular system
        NumPy shape record followed by a coordinate array in nm.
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
    return quantity_nm(read_binary(item, indices, structure_indices))


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting coordinates from system in form file:xyznpy.


    Parameters
    ----------
    item : molecular system
        NumPy shape record followed by a coordinate array in nm.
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


__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
