import types

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

form = "XYZ"


## From atom


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting coordinates from atom in form XYZ.


    Parameters
    ----------
    item : molecular system
        A length quantity with one to three axes ending in three coordinates.
    indices : object, default='all'
        Atom positions in request order, including repetitions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Coordinates shaped (n_structures, n_atoms, 3) in the input unit.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form._coordinate_files import select_coordinates

    from . import get_rank_3_XYZ

    if indices is None or structure_indices is None:
        return None
    return select_coordinates(get_rank_3_XYZ(item), indices, structure_indices)


## From group

## From component

## From molecule

## From chain

## From entity

## From system


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting n structures from system in form XYZ.


    Parameters
    ----------
    item : molecular system
        A length quantity with one to three axes ending in three coordinates.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Number of structures after rank normalization and selection.


    .. versionadded:: 1.0.0
    """
    if is_all(structure_indices):
        from . import get_rank_3_XYZ

        tmp_coordinates = get_rank_3_XYZ(item)

        return tmp_coordinates.shape[0]

    else:
        return len(structure_indices)


@arg_digest(form="XYZ")
def get_structure_index_from_system(
    item, structure_indices="all", skip_digestion=False
):
    """Getting structure positions in request order.

    Parameters
    ----------
    item : molecular system
        Source XYZ with a positional structure axis.
    structure_indices : str, int, list, tuple or numpy.ndarray, default='all'
        Positions to retain, including repetitions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list of int or none
        Zero-based positions, independent of any structure labels.

    .. versionadded:: 1.0.0
    """
    if structure_indices is None:
        return None
    if is_all(structure_indices):
        return list(range(get_n_structures_from_system(item, skip_digestion=True)))
    return list(structure_indices)


## From bond

# List of functions to be imported

__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
