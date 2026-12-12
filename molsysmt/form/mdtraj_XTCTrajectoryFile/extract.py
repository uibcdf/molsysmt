from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt.form._whole_reader import borrow_reader


@arg_digest(form="mdtraj.XTCTrajectoryFile")
@dep_digest("mdtraj")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Sharing the complete open reader in form mdtraj.XTCTrajectoryFile.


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
    mdtraj.XTCTrajectoryFile
        The same reader with its original owner and position.

    Raises
    ------
    NotImplementedMethodError
        If a subset or an independent copy of the open reader is requested.


    .. versionadded:: 1.0.0
    """

    return borrow_reader(
        item,
        atom_indices,
        structure_indices,
        copy_if_all,
        method="mdtraj.XTCTrajectoryFile.extract",
    )
