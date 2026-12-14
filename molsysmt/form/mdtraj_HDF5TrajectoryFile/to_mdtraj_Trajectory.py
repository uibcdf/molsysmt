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

    from molsysmt.form._mdtraj_file import structure_runs

    from ._selection import atom_query, inventory

    # MDTraj also supports whole-axis reads of coordinate-only HDF5 files.
    atoms, read_atoms = atom_indices, None
    if not is_all(atom_indices):
        topology, atoms = inventory(item, atom_indices, to_mdtraj_Trajectory)
        read_atoms, _ = atom_query(atoms, topology.n_atoms)
    runs, unique_indices, output_order = structure_runs(
        item, structure_indices, to_mdtraj_Trajectory
    )
    position = item.tell()
    try:
        batches = []
        for start, count in runs or [(0, 0)]:
            item.seek(start)
            batches.append(item.read_as_traj(n_frames=count, atom_indices=read_atoms))
        trajectory = (
            batches[0] if len(batches) == 1 else join(batches, check_topology=False)
        )
        if unique_indices is not None and not hasattr(item.root, "time"):
            # A full MDTraj read synthesizes times from source positions.
            trajectory.time = unique_indices
        if output_order is not None:
            trajectory = trajectory.slice(output_order, copy=False)
        if not is_all(atoms) and len(atoms) == 0:
            trajectory = trajectory.atom_slice(np.empty(0, dtype=np.intp))
        return trajectory
    finally:
        item.seek(position)
