from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Simulation")
def to_openmm_Context(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Accessing a Simulation's live OpenMM Context.

    Parameters
    ----------
    item : molecular system
        OpenMM Simulation with a topology and a live Context.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' to retain the complete particle inventory.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' or select structure zero once.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.Context
        The same Context used for integration by the Simulation.

    .. admonition:: User guide

        See :ref:`Tutorial_Form_openmm_Simulation`.

    .. versionadded:: 1.0.0
    """

    from ..openmm_Context._runtime import require_whole

    require_whole(item, atom_indices, structure_indices, to_openmm_Context)
    return item.context
