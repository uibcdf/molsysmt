import types

import numpy as np
from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all
from molsysmt.form._coordinate_files import select_coordinates

form = "mdtraj.Trajectory"

## From atom


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting coordinates from atom in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Resident MDTraj trajectory.
    indices : object, default='all'
        Atom positions in output order, including repetitions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Cartesian positions with shape (n_structures, n_atoms, 3) in nm.


    .. versionadded:: 1.0.0
    """
    if indices is None or structure_indices is None:
        return None
    data = select_coordinates(item.xyz, indices, structure_indices)
    if data is item.xyz:
        data = data.copy()
    return puw.quantity(data, "nm")


## From system


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting n structures from system in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Resident MDTraj trajectory.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Count of requested structures, including repetitions.


    .. versionadded:: 1.0.0
    """
    if is_all(structure_indices):
        return item.n_frames
    else:
        return len(structure_indices)


@arg_digest(form=form)
@dep_digest("mdtraj")
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box from system in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Resident MDTraj trajectory.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Cell vectors in standard length units, or None if the cell is absent.


    .. versionadded:: 1.0.0
    """
    if structure_indices is None:
        return None

    from mdtraj.utils import lengths_and_angles_to_box_vectors

    lengths, angles = item.unitcell_lengths, item.unitcell_angles
    if lengths is None or angles is None:
        return None
    if not is_all(structure_indices):
        lengths, angles = lengths[structure_indices], angles[structure_indices]
    if len(lengths) == 0:
        return puw.standardize(puw.quantity(np.empty((0, 3, 3)), "nm"))
    vectors = lengths_and_angles_to_box_vectors(*lengths.T, *angles.T)
    return puw.standardize(puw.quantity(np.stack(vectors, axis=1), "nm"))


@arg_digest(form=form)
def get_time_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting time from system in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Resident MDTraj trajectory.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        MDTraj times converted from picoseconds to standard time units.


    .. versionadded:: 1.0.0
    """
    if item.time is None or structure_indices is None:
        return None
    times = (
        item.time.copy() if is_all(structure_indices) else item.time[structure_indices]
    )
    return puw.standardize(puw.quantity(times, "ps"))


@arg_digest(form=form)
def get_structure_id_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting structure id from system in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Resident MDTraj trajectory.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        MDTraj does not store independent structure labels.


    .. versionadded:: 1.0.0
    """
    return None


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
