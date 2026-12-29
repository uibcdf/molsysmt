import types

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

form = "MDAnalysis.Universe"
_OPTIONAL_FIELDS = ("velocities", "forces", "time", "box")


def _source_frame(item):
    """Returning the active frame to restore after random access."""

    return item.trajectory.frame


def _timestep_has_time(timestep):
    """Returning whether MDAnalysis received time metadata from its reader."""

    data = getattr(timestep, "data", {})
    return any(key in data for key in ("time", "dt", "time_offset"))


def _usable_dimensions(timestep):
    cell = timestep.dimensions
    return None if cell is None or np.allclose(cell[:3], 0.0) else cell


def _count_fields(timestep, coverage):
    coverage["velocities"] += bool(timestep.has_velocities)
    coverage["forces"] += bool(timestep.has_forces)
    coverage["time"] += _timestep_has_time(timestep)
    coverage["box"] += _usable_dimensions(timestep) is not None


def _read_fields(item, indices, frames, fields, *, coverage=None):
    """Snapshot requested fields from each visit before the reader reuses its buffers."""
    from molsysmt.pbc import get_box_from_lengths_and_angles

    if getattr(item, "trajectory", None) is None:
        return dict.fromkeys(fields)
    shape = (len(frames), item.atoms.n_atoms if is_all(indices) else len(indices), 3)
    atoms = slice(None) if is_all(indices) else indices
    coordinates = np.empty(shape) if "coordinates" in fields else None
    times = np.empty(len(frames)) if "time" in fields else None
    dimensions = np.empty((len(frames), 6)) if "box" in fields else None
    velocities = None
    want_velocities = "velocities" in fields
    source_frame = _source_frame(item)
    try:
        for row, frame_index in enumerate(frames):
            ts = item.trajectory[frame_index]
            if coverage is not None:
                _count_fields(ts, coverage)
            if coordinates is not None:
                coordinates[row] = ts.positions[atoms, :]
            if want_velocities:
                if not ts.has_velocities:
                    want_velocities = False
                    velocities = None
                else:
                    if velocities is None:
                        velocities = np.empty(shape)
                    velocities[row] = ts.velocities[atoms, :]
            if times is not None:
                time = ts.time if _timestep_has_time(ts) else None
                if time is None:
                    times = None
                else:
                    times[row] = time
            if dimensions is not None:
                cell = _usable_dimensions(ts)
                if cell is None:
                    dimensions = None
                else:
                    dimensions[row] = cell
            if (
                coverage is None
                and coordinates is None
                and not want_velocities
                and times is None
                and dimensions is None
            ):
                break
    finally:
        if frames:
            item.trajectory[source_frame]

    box = None
    if dimensions is not None:
        if frames:
            box = get_box_from_lengths_and_angles(
                puw.quantity(dimensions[:, :3], "angstroms"),
                puw.quantity(dimensions[:, 3:], "degrees"),
                skip_digestion=True,
            )
        else:
            box = puw.quantity(np.empty((0, 3, 3)), "angstroms")
    if want_velocities and not frames:
        velocities = np.empty(shape)
    return dict(
        coordinates=None
        if coordinates is None
        else puw.quantity(coordinates, "angstroms", standardized=True),
        velocities=None
        if velocities is None
        else puw.quantity(velocities, "angstroms/picosecond", standardized=True),
        time=None
        if times is None
        else puw.quantity(times, "picosecond", standardized=True),
        box=box,
    )


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting coordinates from atom in form MDAnalysis.Universe.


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
    frames = _get_frame_indices(item, structure_indices)
    return _read_fields(item, indices, frames, ("coordinates",))["coordinates"]


@arg_digest(form=form)
def get_velocities_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting velocities from atom in form MDAnalysis.Universe.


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
    frames = _get_frame_indices(item, structure_indices)
    return _read_fields(item, indices, frames, ("velocities",))["velocities"]


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting coordinates from system in form MDAnalysis.Universe.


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
        item, indices="all", structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_velocities_from_system(item, structure_indices="all", skip_digestion=False):
    """Reading velocities of every atom in the selected structures.

    Parameters
    ----------
    item : MDAnalysis.Universe
        Source inventory and optional trajectory reader.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Zero-based frame positions to visit in the requested order.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    quantity or None
        Velocities of shape (n_structures, n_atoms, 3) in nm/ps, or None
        if the reader or any requested velocity array is unavailable.

    .. versionadded:: 1.0.0
    """
    return get_velocities_from_atom(
        item, indices="all", structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting n structures from system in form MDAnalysis.Universe.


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
    if not hasattr(item, "trajectory") or item.trajectory is None:
        return 0
    if is_all(structure_indices):
        reader = getattr(item, "trajectory", None)
        return len(reader) if reader is not None else 0
    return len(_get_frame_indices(item, structure_indices))


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box from system in form MDAnalysis.Universe.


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
    if not hasattr(item, "trajectory") or item.trajectory is None:
        return None
    frames = _get_frame_indices(item, structure_indices)
    return _read_fields(item, "all", frames, ("box",))["box"]


@arg_digest(form=form)
def get_time_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting time from system in form MDAnalysis.Universe.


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
    if not hasattr(item, "trajectory") or item.trajectory is None:
        return None
    frames = _get_frame_indices(item, structure_indices)
    return _read_fields(item, "all", frames, ("time",))["time"]


@arg_digest(form=form)
def get_structure_id_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting structure id from system in form MDAnalysis.Universe.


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
    frames = _get_frame_indices(item, structure_indices)
    return np.asarray(frames, dtype=np.int64)


def _get_frame_indices(item, structure_indices):
    if (
        structure_indices is None
        or not hasattr(item, "trajectory")
        or item.trajectory is None
    ):
        return []
    n_frames = len(item.trajectory)
    if is_all(structure_indices):
        return list(range(n_frames))
    if isinstance(structure_indices, (int, np.integer)):
        return [int(structure_indices)]
    return [int(ii) for ii in structure_indices]


def _selected_field_coverage(item, structure_indices):
    """Inspect distinct selected structures without fetching their vector arrays."""
    frames = _get_frame_indices(item, structure_indices)
    coverage = dict.fromkeys(_OPTIONAL_FIELDS, 0)
    if not frames:
        return frames, 0, coverage
    n_frames = len(item.trajectory)
    frames = [index + n_frames if -n_frames <= index < 0 else index for index in frames]
    distinct = list(dict.fromkeys(frames))
    _read_fields(item, [], distinct, (), coverage=coverage)
    return frames, len(distinct), coverage


__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
