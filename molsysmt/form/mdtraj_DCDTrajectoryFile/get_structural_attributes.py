import types

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

form = "mdtraj.DCDTrajectoryFile"


def _read_from_start(item, atom_indices=None):
    """Reading a DCD payload without changing the caller's file position."""

    position = item.tell()
    try:
        item.seek(0)
        return item.read(atom_indices=atom_indices)
    finally:
        item.seek(position)


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting coordinates from atom in form mdtraj.DCDTrajectoryFile.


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
    if not is_all(structure_indices) or (not is_all(indices) and not len(indices)):
        from .to_molsysmt_Structures import to_molsysmt_Structures

        return to_molsysmt_Structures(
            item,
            atom_indices=indices,
            structure_indices=structure_indices,
            skip_digestion=True,
        ).coordinates
    atoms = None if is_all(indices) else indices
    return puw.quantity(_read_from_start(item, atoms)[0], "angstrom", standardized=True)


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """Getting all atom coordinates for selected structures.

    Parameters
    ----------
    item : molecular system
        Open MDTraj reader.
    structure_indices : int or array-like, default='all'
        Source positions in the requested order.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    quantity
        Coordinates with shape (n_structures, n_atoms, 3) in standard length units.
    """
    return get_coordinates_from_atom(
        item,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box from system in form mdtraj.DCDTrajectoryFile.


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
    tmp_item = _read_from_start(item)
    if tmp_item[1] is not None:  # cell_lengths
        from molsysmt.pbc import get_box_from_lengths_and_angles

        lengths = tmp_item[1] * puw.unit("angstrom")
        angles = tmp_item[2] * puw.unit("degree")
        output = get_box_from_lengths_and_angles(lengths, angles)
        if not is_all(structure_indices):
            output = output[structure_indices, :, :]
        return output
    return None


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting n structures from system in form mdtraj.DCDTrajectoryFile.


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
    if is_all(structure_indices):
        return len(item)
    else:
        return len(structure_indices)


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
