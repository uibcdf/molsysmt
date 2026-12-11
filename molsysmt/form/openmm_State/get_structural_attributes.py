import types

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

from ._snapshot import has_vectors

form = "openmm.State"


def _as_rank_three(quantity):
    unit = puw.get_unit(quantity)
    values = np.array(puw.get_value(quantity), copy=True)
    return puw.standardize(values[np.newaxis, :, :] * unit)


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Reading particle positions from an OpenMM State.

    Parameters
    ----------
    item : molecular system
        OpenMM State with the fields requested at capture time.
    indices : int, list, tuple, or numpy.ndarray, default='all'
        Keep selected particles in the requested order, including repeats.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select structure zero, repeat it or supply an empty sequence.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Positions of shape (n_structures, n_atoms, 3) in standard length units.
        Missing particle data leaves the field unavailable.

    .. versionadded:: 1.0.0
    """
    if indices is None or structure_indices is None:
        return None

    if not has_vectors(item, "coordinates"):
        return None
    output = _as_rank_three(item.getPositions(asNumpy=True))
    if not is_all(structure_indices):
        output = output[structure_indices, :, :]
    if not is_all(indices):
        output = output[:, indices, :]
    return output


@arg_digest(form=form)
def get_velocities_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Reading particle velocities from an OpenMM State.

    Parameters
    ----------
    item : molecular system
        OpenMM State with the fields requested at capture time.
    indices : int, list, tuple, or numpy.ndarray, default='all'
        Keep selected particles in the requested order, including repeats.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select structure zero, repeat it or supply an empty sequence.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Velocities of shape (n_structures, n_atoms, 3) in standard units (default nm/ps).
        Missing particle data leaves the field unavailable.

    .. versionadded:: 1.0.0
    """
    if indices is None or structure_indices is None:
        return None

    if not has_vectors(item, "velocities"):
        return None
    output = _as_rank_three(item.getVelocities(asNumpy=True))
    if not is_all(structure_indices):
        output = output[structure_indices, :, :]
    if not is_all(indices):
        output = output[:, indices, :]
    return output


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Reading particle positions from an OpenMM State.

    Parameters
    ----------
    item : molecular system
        OpenMM State with the fields requested at capture time.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select structure zero, repeat it or supply an empty sequence.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Positions of shape (n_structures, n_atoms, 3) in standard length units.
        Missing particle data leaves the field unavailable.

    .. versionadded:: 1.0.0
    """
    return get_coordinates_from_atom(
        item,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_velocities_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Reading particle velocities from an OpenMM State.

    Parameters
    ----------
    item : molecular system
        OpenMM State with the fields requested at capture time.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select structure zero, repeat it or supply an empty sequence.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Velocities of shape (n_structures, n_atoms, 3) in standard units (default nm/ps).
        Missing particle data leaves the field unavailable.

    .. versionadded:: 1.0.0
    """
    return get_velocities_from_atom(
        item,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Reading box vectors from an OpenMM State.

    Parameters
    ----------
    item : molecular system
        OpenMM State with the fields requested at capture time.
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
    if structure_indices is None:
        return None

    output = _as_rank_three(item.getPeriodicBoxVectors(asNumpy=True))
    if not is_all(structure_indices):
        output = output[structure_indices, :, :]
    return output


@arg_digest(form=form)
def get_time_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Reading simulation time from an OpenMM State.

    Parameters
    ----------
    item : molecular system
        OpenMM State with the fields requested at capture time.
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
    if structure_indices is None:
        return None

    time = item.getTime()
    output = puw.standardize(np.asarray([puw.get_value(time)]) * puw.get_unit(time))
    if not is_all(structure_indices):
        output = output[structure_indices]
    return output


@arg_digest(form=form)
def get_structure_id_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting structure id from system in form openmm.State.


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
    Reading the number of selected structures from an OpenMM State.

    Parameters
    ----------
    item : molecular system
        OpenMM State with the fields requested at capture time.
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
    if is_all(structure_indices):
        return 1
    return len(structure_indices)


__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
