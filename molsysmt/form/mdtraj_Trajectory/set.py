import numpy as np
from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt.form._mdtraj_resident import destinations as _destinations

form = "mdtraj.Trajectory"
__all__ = [
    "set_atom_id_to_atom",
    "set_coordinates_to_atom",
    "set_coordinates_to_system",
    "set_box_to_system",
    "set_time_to_system",
]


def _values(name, value, unit, shape, dtype):
    try:
        if value is None:
            raise ValueError
        with np.errstate(over="raise", invalid="raise"):
            data = np.asarray(puw.get_value(value, to_unit=unit), dtype=dtype)
            if not np.isfinite(data).all():
                raise ValueError
            return np.broadcast_to(data, shape)
    except (TypeError, ValueError, FloatingPointError, OverflowError) as error:
        raise ArgumentError(
            name,
            caller="molsysmt.set",
            message=f"Supply finite values convertible to {unit} for shape {shape}.",
        ) from error


@arg_digest(form=form)
def set_atom_id_to_atom(item, indices="all", value=None, skip_digestion=False):
    """Setting atom serials on the topology attached to a trajectory.

    Parameters
    ----------
    item : mdtraj.Trajectory
        Trajectory sharing the topology to update.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct atom positions in assignment order.
    value : int, str or list, default=None
        Integer serials or text labels. A None entry clears a serial.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.mdtraj_Topology.set import set_atom_id_to_atom as assign

    assign(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_coordinates_to_atom(
    item, indices="all", structure_indices="all", value=None, skip_digestion=False
):
    """Setting positions on the Cartesian product of structures and atoms.

    Parameters
    ----------
    item : mdtraj.Trajectory
        Resident trajectory to update in place.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct atoms in assignment order.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct structures in assignment order.
    value : quantity, default=None
        Finite positions broadcastable to (n_structures, n_atoms, 3).
        MDTraj stores these positions in nanometers at single precision.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    rows = _destinations(structure_indices, item.n_frames, "structure_indices")
    atoms = _destinations(indices, item.n_atoms, "indices")
    if not len(rows) or not len(atoms):
        return
    xyz = item.xyz
    values = _values("coordinates", value, "nm", (len(rows), len(atoms), 3), xyz.dtype)
    if np.shares_memory(values, xyz):
        values = values.copy()
    xyz[np.ix_(rows, atoms)] = values
    # Publishing through MDTraj invalidates any precomputed RMSD traces.
    item.xyz = xyz


@arg_digest(form=form)
def set_coordinates_to_system(
    item, structure_indices="all", value=None, skip_digestion=False
):
    """Setting all atom positions on selected MDTraj structures.

    Parameters
    ----------
    item : mdtraj.Trajectory
        Resident trajectory to update in place.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct structures in assignment order.
    value : quantity, default=None
        Finite positions convertible to nanometers for all atoms.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    set_coordinates_to_atom(
        item, structure_indices=structure_indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_time_to_system(item, structure_indices="all", value=None, skip_digestion=False):
    """Setting MDTraj times in picoseconds.

    Parameters
    ----------
    item : mdtraj.Trajectory
        Resident trajectory to update in place.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct structures in assignment order.
    value : quantity, default=None
        One finite time or one time per selected structure.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    rows = _destinations(structure_indices, item.n_frames, "structure_indices")
    if not len(rows):
        return
    # MDTraj's default clock uses integer positions. Preserve fractional times.
    values = _values("time", value, "ps", (len(rows),), np.float64)
    times = item.time.astype(np.result_type(item.time.dtype, values.dtype))
    times[rows] = values
    item.time = times


@arg_digest(form=form)
@dep_digest("mdtraj")
def set_box_to_system(item, structure_indices="all", value=None, skip_digestion=False):
    """Setting representable MDTraj unit cells without rotating coordinates.

    Parameters
    ----------
    item : mdtraj.Trajectory
        Resident trajectory to update in place.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct structures. Creating or clearing cells requires full coverage.
    value : quantity or None, default=None
        One cell or one per selected structure in length units. Use the
        lower-triangular MDTraj orientation with positive diagonal entries.
        None clears the cell on all structures.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from mdtraj.utils import (
        box_vectors_to_lengths_and_angles,
        lengths_and_angles_to_box_vectors,
    )

    rows = _destinations(structure_indices, item.n_frames, "structure_indices")
    if not len(rows):
        return
    present = item.unitcell_lengths is not None and item.unitcell_angles is not None
    if len(rows) != item.n_frames and (value is None or not present):
        raise ArgumentError(
            "structure_indices",
            caller="molsysmt.set",
            message="MDTraj requires cells for every structure or none.",
        )
    if value is None:
        item.unitcell_vectors = None
        return
    vectors = _values("box", value, "nm", (len(rows), 3, 3), np.float64)
    if np.any(vectors.diagonal(axis1=1, axis2=2) <= 0) or np.any(
        np.abs(np.triu(vectors, 1)) > 1e-12
    ):
        raise ArgumentError(
            "box",
            caller="molsysmt.set",
            message="MDTraj requires lower-triangular cell vectors with positive diagonal.",
        )
    # MDTraj stores six parameters. Check their actual precision and orientation
    # before changing either array, including when cells already use float32.
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        params = box_vectors_to_lengths_and_angles(*vectors.swapaxes(0, 1))
        lengths = np.stack(params[:3], axis=1)
        angles = np.stack(params[3:], axis=1)
        if present:
            lengths = lengths.astype(item.unitcell_lengths.dtype)
            angles = angles.astype(item.unitcell_angles.dtype)
        rebuilt = np.stack(
            lengths_and_angles_to_box_vectors(*lengths.T, *angles.T), axis=1
        )
    if not np.allclose(rebuilt, vectors, rtol=2e-6, atol=2e-7):
        raise ArgumentError(
            "box",
            caller="molsysmt.set",
            message="The MDTraj lengths and angles cannot reproduce these cell vectors.",
        )
    if present:
        if (
            not item.unitcell_lengths.flags.writeable
            or not item.unitcell_angles.flags.writeable
        ):
            raise ArgumentError(
                "box",
                caller="molsysmt.set",
                message="The MDTraj cell arrays are read-only.",
            )
        item.unitcell_lengths[rows] = lengths
        item.unitcell_angles[rows] = angles
    else:
        item.unitcell_vectors = (
            vectors if isinstance(rows, range) else vectors[np.argsort(rows)]
        )
