from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:h5")
def to_mdtraj_Trajectory(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:h5 to mdtraj.Trajectory.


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

    from molsysmt.form.mdtraj_HDF5TrajectoryFile.to_mdtraj_Trajectory import (
        to_mdtraj_Trajectory as from_reader,
    )

    from .to_mdtraj_HDF5TrajectoryFile import to_mdtraj_HDF5TrajectoryFile

    with to_mdtraj_HDF5TrajectoryFile(item, skip_digestion=True) as source:
        return from_reader(
            source,
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            skip_digestion=True,
        )
