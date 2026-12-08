from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.HDF5TrajectoryFile")
@dep_digest("mdtraj")
def to_mdtraj_HDF5TrajectoryFile(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Converting from mdtraj.HDF5TrajectoryFile to mdtraj.HDF5TrajectoryFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' to retain the complete atom inventory.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' to retain the complete structure axis.
    copy_if_all : bool, default=True
        Accepted for compatibility. This route retains the caller's reader.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.HDF5TrajectoryFile
        The source reader, with its position unchanged.

    Raises
    ------
    NotImplementedMethodError
        If a selected reader is requested. Use extract() with an output
        filename to create a reader for a subset written to a new file.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import NotImplementedMethodError
    from molsysmt._private.variables import is_all

    if not (is_all(atom_indices) and is_all(structure_indices)):
        raise NotImplementedMethodError(
            method="mdtraj.HDF5TrajectoryFile to mdtraj.HDF5TrajectoryFile",
            message="Identity conversion retains the complete reader. Use extract() to select a subset.",
        )
    return item
