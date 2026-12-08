from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="mdtraj.HDF5TrajectoryFile")
@dep_digest("mdtraj")
def to_mdtraj_Trajectory(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
):
    """
    Converting from mdtraj.HDF5TrajectoryFile to mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include in stored topology order. Repeated
        indices select one copy of the stored atom.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include, retaining order and repetitions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.Trajectory
        Resulting object in mdtraj.Trajectory form.


    .. versionadded:: 1.0.0
    """

    import numpy as np
    from mdtraj import join

    from molsysmt._private.smonitor import ArgumentError

    mdtraj_atom_indices = None if is_all(atom_indices) else sorted(set(atom_indices))

    position = item.tell()
    try:
        if is_all(structure_indices):
            item.seek(0)
            return item.read_as_traj(atom_indices=mdtraj_atom_indices)

        total = len(item)
        requested = np.asarray(structure_indices)
        if requested.ndim != 1 or (requested.size and requested.dtype.kind not in "iu"):
            raise ArgumentError(
                "structure_indices",
                value=structure_indices,
                caller="molsysmt.form.mdtraj_HDF5TrajectoryFile.to_mdtraj_Trajectory",
            )
        if not requested.size:
            item.seek(0)
            return item.read_as_traj(n_frames=0, atom_indices=mdtraj_atom_indices)
        indices = np.where(requested < 0, requested + total, requested)
        if np.any((indices < 0) | (indices >= total)):
            raise ArgumentError(
                "structure_indices",
                value=structure_indices,
                caller="molsysmt.form.mdtraj_HDF5TrajectoryFile.to_mdtraj_Trajectory",
            )
        unique_indices, output_order = np.unique(indices, return_inverse=True)
        gaps = np.flatnonzero(np.diff(unique_indices) != 1) + 1
        batches = []
        for contiguous in np.split(unique_indices, gaps):
            item.seek(int(contiguous[0]))
            batches.append(
                item.read_as_traj(
                    n_frames=len(contiguous), atom_indices=mdtraj_atom_indices
                )
            )
        trajectory = (
            batches[0] if len(batches) == 1 else join(batches, check_topology=False)
        )
        if not hasattr(item.root, "time"):
            # A full MDTraj read synthesizes times from positions in the source trajectory.
            trajectory.time = unique_indices
        if not np.array_equal(indices, unique_indices):
            trajectory = trajectory.slice(output_order, copy=False)
        return trajectory
    finally:
        item.seek(position)
