#######################################################################################
########### THE FOLLOWING LINES NEED TO BE CUSTOMIZED FOR EVERY CLASS  ################
#######################################################################################

import types

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

form = "openmm.Modeller"


def _coordinates_quantity(item, indices, structure_indices):
    """Select the coordinate axes in the units provided by OpenMM."""
    from ._positions import check_positions

    check_positions(item, _coordinates_quantity)
    positions = item.positions
    unit = puw.get_unit(positions)
    coordinates = np.array(puw.get_value(positions))
    if coordinates.shape == (0,):
        # OpenMM represents a pose with no atoms as a unit-bearing empty list.
        coordinates = coordinates.reshape(0, 3)
    if coordinates.shape != (len(positions), 3):
        from molsysmt._private.smonitor import ArgumentError

        raise ArgumentError(
            argument="positions",
            value=coordinates.shape,
            caller=_coordinates_quantity,
            message="OpenMM positions must have shape (n_atoms, 3).",
        )
    coordinates = coordinates[None, :, :]
    if not is_all(indices):
        coordinates = coordinates[:, indices, :]
    if not is_all(structure_indices):
        coordinates = coordinates[structure_indices, :, :]
    return coordinates * unit


## From atom


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting coordinates from atom in form openmm.Modeller.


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
    if indices is None or structure_indices is None or item.positions is None:
        return None
    return puw.standardize(_coordinates_quantity(item, indices, structure_indices))


## From system


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting n structures from system in form openmm.Modeller.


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
    from molsysmt.basic._index_validation import validate_structure_indices

    if structure_indices is None:
        return 0
    if is_all(structure_indices):
        return 1
    return len(
        validate_structure_indices(
            item, structure_indices, form, count_getter=lambda _: 1
        )
    )


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box from system in form openmm.Modeller.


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
    from molsysmt.form.openmm_Topology import get_box_from_system as aux_get

    output = aux_get(
        item.topology,
        structure_indices=structure_indices,
        skip_digestion=True,
    )

    return output


@arg_digest(form=form)
def get_time_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting time from system in form openmm.Modeller.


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
    Getting structure id from system in form openmm.Modeller.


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
