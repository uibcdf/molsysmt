#######################################################################################
########### THE FOLLOWING LINES NEED TO BE CUSTOMIZED FOR EVERY CLASS  ################
#######################################################################################

import types

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

form = "openmm.CharmmCrdFile"


def _coordinates(item):
    values = np.asarray(puw.get_value(item.positions, to_unit="angstroms"))
    return puw.quantity(
        values.reshape(1, item.natom, 3), "angstroms", standardized=True
    )


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting coordinates from atom in form openmm.CharmmCrdFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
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
    if indices is None or structure_indices is None:
        return None
    output = _coordinates(item)
    if not is_all(structure_indices):
        output = output[structure_indices, :, :]
    if not is_all(indices):
        output = output[:, indices, :]
    return output


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting coordinates from system in form openmm.CharmmCrdFile.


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
    return get_coordinates_from_atom(
        item,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """Counting selected positions on the single CHARMM card structure.

    Parameters
    ----------
    item : molecular system
        CHARMM coordinate card with one structure.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Positions to count. Each occurrence of position zero counts once.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    int
        Selected count, including zero for an empty selection.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.variables import is_all
    from molsysmt.basic._index_validation import validate_structure_indices

    if structure_indices is None or is_all(structure_indices):
        return 1
    return len(
        validate_structure_indices(
            item,
            structure_indices,
            get_n_structures_from_system,
            count_getter=lambda _: 1,
        )
    )


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
