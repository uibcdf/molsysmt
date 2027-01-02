import types

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all
from molsysmt.form._mdtraj_file import selected_structures

form = "mdtraj.GroTrajectoryFile"


def _read_complete_source(item, atom_indices=None, structure_indices="all"):
    """Read selected rows through a private cursor, preserving repetitions."""
    from molsysmt.basic._index_validation import validate_element_indices

    from .copy import _open_reader

    inverse = None
    if atom_indices is not None:
        atoms = validate_element_indices(
            item,
            atom_indices,
            "atom",
            "indices",
            _read_complete_source,
            count_getter=lambda _: item.n_atoms,
        )
        atom_indices, inverse = np.unique(
            np.asarray(atoms, dtype=np.intp), return_inverse=True
        )
    if not is_all(structure_indices) and np.any(np.asarray(structure_indices) < 0):
        size = _source_metadata(item)[0]
        rows, _ = selected_structures(structure_indices, size, _read_complete_source)
        structure_indices = rows % size
    with _open_reader(item) as reader:
        if is_all(structure_indices):
            xyz, time, box = reader.read(atom_indices=atom_indices)
        else:
            xyz, time, box = _selected_rows(reader, atom_indices, structure_indices)
    if inverse is not None:
        xyz = xyz[:, inverse, :]
    return xyz, time, box


def _structural_block(item, atoms, rows, fields):
    """Read the requested GRO series together through one private cursor."""
    if not fields:
        return {}
    if "coordinates" not in fields:
        atoms = []
    xyz, time, box = _read_complete_source(
        item, atom_indices=None if is_all(atoms) else atoms, structure_indices=rows
    )
    result = {}
    if "coordinates" in fields:
        result["coordinates"] = xyz * puw.unit("nanometer")
    if "box" in fields:
        result["box"] = None if box is None else box * puw.unit("nanometer")
    if "time" in fields:
        result["time"] = None if time is None else time * puw.unit("picosecond")
    return result


def project_query(item, element, selection, structure_indices, requested):
    """Avoid rescanning the same GRO records for each requested series."""
    fields = set(requested)
    if len(fields) < 2 or not fields <= {"coordinates", "time", "box"}:
        return None
    if selection is None or (isinstance(selection, str) and not is_all(selection)):
        return None
    from molsysmt.basic._index_validation import (
        validate_element_indices,
        validate_structure_indices,
    )

    atoms = validate_element_indices(
        item,
        selection,
        "atom",
        "selection",
        "molsysmt.get",
        count_getter=lambda _: item.n_atoms,
    )
    rows = validate_structure_indices(item, structure_indices, "molsysmt.get")
    return _structural_block(item, atoms, rows, fields)


def _source_metadata(item):
    """Count structures and check time coverage without retaining coordinate blocks."""
    from .copy import _open_reader

    size = 0
    complete_time = True
    with _open_reader(item) as reader:
        while True:
            xyz, time, _ = reader.read(n_frames=1, atom_indices=slice(0, 0))
            if not len(xyz):
                return size, complete_time
            size += 1
            complete_time &= time is not None


def _selected_rows(reader, atoms, rows):
    """Retain only requested structures while checking whole-file time coverage."""
    requested = np.asarray(rows)
    wanted = set(requested)
    saved = {}
    complete_time = True
    position = 0
    while True:
        frame = reader.read(
            n_frames=1, atom_indices=atoms if position in wanted else slice(0, 0)
        )
        if not len(frame[0]):
            break
        if position in wanted:
            saved[position] = frame
        complete_time &= frame[1] is not None
        position += 1
    indices, _ = selected_structures(requested, position, _selected_rows)
    if not len(indices):
        width = reader.n_atoms if atoms is None else len(atoms)
        return (
            np.empty((0, width, 3)),
            np.empty(0) if complete_time else None,
            np.empty((0, 3, 3)),
        )
    xyz = np.concatenate([saved[i][0] for i in indices])
    time = np.concatenate([saved[i][1] for i in indices]) if complete_time else None
    box = np.concatenate([saved[i][2] for i in indices])
    return xyz, time, box


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting coordinates from atom in form mdtraj.GroTrajectoryFile.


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
    return _structural_block(item, indices, structure_indices, {"coordinates"})[
        "coordinates"
    ]


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """Getting all atom coordinates without consuming a GRO reader.

    Parameters
    ----------
    item : mdtraj.GroTrajectoryFile
        Caller-owned readable GRO handler. Its current cursor is preserved.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process. Order and repetitions
        are retained.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    PyUnitWizard quantity
        Coordinates with shape (n_structures, n_atoms, 3), in nanometers.

    Notes
    -----
    Delegates to the atom-coordinate reader on the complete atom population.
    Independent read handles are closed on success and failure; this query
    neither changes the source topology nor advances its iteration position.

    Examples
    --------
    >>> import molsysmt as msm
    >>> reader = msm.convert(msm.systems['rhodopsin']['md_1u19.gro'],
    ...                      to_form='mdtraj.GroTrajectoryFile')
    >>> get_coordinates_from_system(reader).ndim
    3
    >>> reader.close()

    .. versionadded:: 1.0.0
    """
    return get_coordinates_from_atom(
        item, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box from system in form mdtraj.GroTrajectoryFile.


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
    return _structural_block(item, [], structure_indices, {"box"})["box"]


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting n structures from system in form mdtraj.GroTrajectoryFile.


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
        return _source_metadata(item)[0]
    else:
        return len(structure_indices)


@arg_digest(form=form)
def get_time_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting time from system in form mdtraj.GroTrajectoryFile.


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
    return _structural_block(item, [], structure_indices, {"time"})["time"]


@arg_digest(form=form)
def get_structure_id_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting structure id from system in form mdtraj.GroTrajectoryFile.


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
