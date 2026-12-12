from os import fspath

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:pdb")
@dep_digest("mdtraj")
def to_mdtraj_PDBTrajectoryFile(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:pdb to mdtraj.PDBTrajectoryFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' to open the complete atom axis.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' to open the complete structure axis.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.PDBTrajectoryFile
        Open reader owned by the caller. Close it after use.

    Raises
    ------
    NotImplementedMethodError
        If a subset is requested. Convert to molsysmt.Structures to select data.


    .. versionadded:: 1.0.0
    """

    from mdtraj.formats.pdb import PDBTrajectoryFile

    from molsysmt.form._whole_reader import require_whole_reader

    require_whole_reader(
        atom_indices, structure_indices, method="file:pdb to mdtraj.PDBTrajectoryFile"
    )
    return PDBTrajectoryFile(fspath(item), mode="r")
