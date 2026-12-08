from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.AmberPrmtopFile")
@dep_digest("openmm")
def to_openmm_System(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from openmm.AmberPrmtopFile to openmm.System.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Complete particle inventory in source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Unused compatibility argument. The parameter reader has no structures.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.System
        Parameterized system with the original particle inventory.

    Raises
    ------
    NotImplementedMethodError
        If the selection drops, repeats or reorders source particles.

    .. versionadded:: 1.0.0
    """

    from ._particle_selection import require_complete_inventory

    require_complete_inventory(
        item.topology, atom_indices, method="openmm.AmberPrmtopFile to openmm.System"
    )
    return item.createSystem()
