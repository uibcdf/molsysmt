from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Modeller")
@dep_digest("mdtraj")
@dep_digest("openmm")
def to_mdtraj_Trajectory(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from openmm.Modeller to mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.Trajectory
        Selected positions and optional periodic cell in nm. Atom serials
        follow the source IDs. The input supplies no physical time.
        Repeated poses have time zero.


    .. versionadded:: 1.0.0
    """

    from ..mdtraj_Trajectory._from_openmm import from_openmm
    from .to_molsysmt_Structures import to_molsysmt_Structures

    return from_openmm(
        item, atom_indices, structure_indices, to_molsysmt_Structures, single_pose=True
    )
