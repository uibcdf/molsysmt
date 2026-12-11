#######################################################################################
########### THE FOLLOWING LINES NEED TO BE CUSTOMIZED FOR EVERY CLASS  ################
#######################################################################################

import types

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

form = "openmm.Context"


## From atom


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Reading particle positions from an OpenMM Context.

    Parameters
    ----------
    item : molecular system
        Live OpenMM Context with a single current structure.
    indices : int, list, tuple, or numpy.ndarray, default='all'
        Keep selected particles in the requested order, including repeats.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select structure zero, repeat it or supply an empty sequence.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Positions of shape (n_structures, n_atoms, 3) in standard length units.

    .. versionadded:: 1.0.0
    """
    from ..openmm_State.get_structural_attributes import (
        get_coordinates_from_atom as query,
    )

    return query(
        item.getState(getPositions=True),
        indices=indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_velocities_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Reading particle velocities from an OpenMM Context.

    Parameters
    ----------
    item : molecular system
        Live OpenMM Context with a single current structure.
    indices : int, list, tuple, or numpy.ndarray, default='all'
        Keep selected particles in the requested order, including repeats.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select structure zero, repeat it or supply an empty sequence.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Velocities of shape (n_structures, n_atoms, 3) in standard units (default nm/ps).

    .. versionadded:: 1.0.0
    """
    from ..openmm_State.get_structural_attributes import (
        get_velocities_from_atom as query,
    )

    return query(
        item.getState(getVelocities=True),
        indices=indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


## From group

## From component

## From molecule

## From chain

## From entity

## From system


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Reading particle positions from an OpenMM Context.

    Parameters
    ----------
    item : molecular system
        Live OpenMM Context with a single current structure.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select structure zero, repeat it or supply an empty sequence.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Positions of shape (n_structures, n_atoms, 3) in standard length units.

    .. versionadded:: 1.0.0
    """
    return get_coordinates_from_atom(
        item, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_velocities_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Reading particle velocities from an OpenMM Context.

    Parameters
    ----------
    item : molecular system
        Live OpenMM Context with a single current structure.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select structure zero, repeat it or supply an empty sequence.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Velocities of shape (n_structures, n_atoms, 3) in standard units (default nm/ps).

    .. versionadded:: 1.0.0
    """
    return get_velocities_from_atom(
        item, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Reading box vectors from an OpenMM Context.

    Parameters
    ----------
    item : molecular system
        Live OpenMM Context with a single current structure.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select structure zero, repeat it or supply an empty sequence.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Box vectors of shape (n_structures, 3, 3) in standard length units.

    .. versionadded:: 1.0.0
    """
    from ..openmm_State.get_structural_attributes import get_box_from_system as query

    return query(
        item.getState(), structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_time_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Reading simulation time from an OpenMM Context.

    Parameters
    ----------
    item : molecular system
        Live OpenMM Context with a single current structure.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select structure zero, repeat it or supply an empty sequence.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Time per selected structure in standard time units (default ps).

    .. versionadded:: 1.0.0
    """
    from ..openmm_State.get_structural_attributes import get_time_from_system as query

    return query(
        item.getState(), structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_temperature_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting temperature from system in form openmm.Context.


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
    if structure_indices is None:
        return None

    integrator = item.getIntegrator()
    getter = getattr(integrator, "getTemperature", None)
    if getter is None:
        return None

    temperature = getter()
    output = puw.standardize(
        np.asarray([puw.get_value(temperature)]) * puw.get_unit(temperature)
    )
    if not is_all(structure_indices):
        output = output[structure_indices]
    return output


@arg_digest(form=form)
def get_structure_id_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting structure id from system in form openmm.Context.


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
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Reading the number of selected structures from an OpenMM Context.

    Parameters
    ----------
    item : molecular system
        Live OpenMM Context with a single current structure.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select structure zero, repeat it or supply an empty sequence.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Number of occurrences of structure zero, including repetitions.

    .. versionadded:: 1.0.0
    """
    if structure_indices is None:
        return 0
    return 1 if is_all(structure_indices) else len(structure_indices)


## From bond

# List of functions to be imported

__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
