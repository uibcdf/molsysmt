from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.DCDTrajectoryFile")
@dep_digest("mdtraj")
def to_mdtraj_DCDTrajectoryFile(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Converting from mdtraj.DCDTrajectoryFile to mdtraj.DCDTrajectoryFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' to retain the complete atom axis.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' to retain every source structure.
    copy_if_all : bool, default=True
        Pass False to share the caller's reader. Independent copies require
        opening the original file again.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.DCDTrajectoryFile
        The same reader with its original owner and position.

    Raises
    ------
    NotImplementedMethodError
        If a subset or an independent copy of the open reader is requested.


    .. versionadded:: 1.0.0
    """

    import os

    from .extract import extract

    if isinstance(item, (str, os.PathLike)):
        from molsysmt.form.file_dcd.to_mdtraj_DCDTrajectoryFile import (
            to_mdtraj_DCDTrajectoryFile as open_reader,
        )

        return open_reader(
            item,
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            skip_digestion=True,
        )
    return extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=copy_if_all,
        skip_digestion=True,
    )
