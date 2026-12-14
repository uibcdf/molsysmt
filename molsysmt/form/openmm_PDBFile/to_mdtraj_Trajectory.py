from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.PDBFile")
@dep_digest("mdtraj")
def to_mdtraj_Trajectory(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """
    Converting from openmm.PDBFile to mdtraj.Trajectory.


    Parameters
    ----------
    item : openmm.app.PDBFile
        Parsed PDB models with their shared atom inventory.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions to retain once each in source order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : str or list of int, default='all'
        Keyword-only selector for PDB models, preserving order and repetitions.

    Returns
    -------
    mdtraj.Trajectory
        Selected positions and optional periodic cell in nm. Atom serials
        follow the source IDs. The input supplies no physical time.
        Time follows output order starting at zero.


    .. versionadded:: 0.6.5
    """

    from ..mdtraj_Trajectory._from_openmm import from_openmm
    from .to_molsysmt_Structures import to_molsysmt_Structures

    return from_openmm(
        item, atom_indices, structure_indices, to_molsysmt_Structures, single_pose=False
    )
