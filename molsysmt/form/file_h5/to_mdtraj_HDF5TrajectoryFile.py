import os

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:h5")
def to_mdtraj_HDF5TrajectoryFile(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:h5 to mdtraj.HDF5TrajectoryFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' to open the complete atom inventory.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' to open the complete structure axis.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.HDF5TrajectoryFile
        Open reader for the file. The caller closes the reader.

    Raises
    ------
    NotImplementedMethodError
        If a selected reader is requested. Convert to mdtraj.Trajectory for
        an in-memory selection.

    .. versionadded:: 1.0.0
    """

    from mdtraj.formats import HDF5TrajectoryFile

    from molsysmt._private.smonitor import NotImplementedMethodError
    from molsysmt._private.variables import is_all

    if not (is_all(atom_indices) and is_all(structure_indices)):
        raise NotImplementedMethodError(
            method="file:h5 to mdtraj.HDF5TrajectoryFile",
            message="The reader opens the complete file. Convert to mdtraj.Trajectory for a selection.",
        )
    return HDF5TrajectoryFile(os.fspath(item), mode="r")
