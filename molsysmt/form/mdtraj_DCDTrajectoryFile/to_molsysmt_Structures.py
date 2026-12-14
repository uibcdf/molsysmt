from molsysmt._private.argdigest import arg_digest
from molsysmt.form._mdtraj_trajectory import read_trajectory


@arg_digest(form="mdtraj.DCDTrajectoryFile")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from mdtraj.DCDTrajectoryFile to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        Open MDTraj reader. The caller owns the handle and its cursor.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Selected coordinates and optional box in nm. Source structure
        positions supply the labels. DCD supplies no time series.

    Notes
    -----
    Distinct contiguous positions are read together. Output follows the
    requested order, including repeats. An empty atom list retains system
    fields. A box is available only if every selected structure has a cell.


    .. versionadded:: 1.0.0
    """

    return read_trajectory(
        item, atom_indices, structure_indices, format_name="dcd", record=True
    )
