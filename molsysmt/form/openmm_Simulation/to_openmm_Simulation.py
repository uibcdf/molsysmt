from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Simulation")
def to_openmm_Simulation(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Reusing an unrestricted OpenMM Simulation.

    Parameters
    ----------
    item : molecular system
        OpenMM Simulation with a topology and a live Context.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' to retain the complete particle inventory.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' to reuse the original object.
    copy_if_all : bool, default=True
        Set to False to return the original object. Copies are unsupported.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.Simulation
        The original object, with shared identity and lifetime.

    Raises
    ------
    NotImplementedMethodError
        If a copy or any projection is requested.

    .. admonition:: User guide

        See :ref:`Tutorial_Form_openmm_Simulation`.

    .. versionadded:: 1.0.0
    """

    from ..openmm_Context._runtime import reuse

    return reuse(
        item, atom_indices, structure_indices, copy_if_all, "openmm.Simulation"
    )
