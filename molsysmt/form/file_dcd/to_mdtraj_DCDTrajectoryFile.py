from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.files_and_directories import str_filename


@arg_digest(form="file:dcd")
@dep_digest("mdtraj")
def to_mdtraj_DCDTrajectoryFile(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:dcd to mdtraj.DCDTrajectoryFile.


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
    mdtraj.DCDTrajectoryFile
        Open reader owned by the caller. Close it after use.

    Raises
    ------
    NotImplementedMethodError
        If a subset is requested. Convert to molsysmt.Structures to select data.


    .. versionadded:: 1.0.0
    """

    from mdtraj.formats import DCDTrajectoryFile

    from molsysmt._private.backend_output import silence_backend_stdout
    from molsysmt.form._whole_reader import require_whole_reader

    require_whole_reader(
        atom_indices, structure_indices, method="file:dcd to mdtraj.DCDTrajectoryFile"
    )
    # MDTraj announces the detected DCD variant on stdout.
    with silence_backend_stdout():
        return DCDTrajectoryFile(str_filename(item), mode="r")
