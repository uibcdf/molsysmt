from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Context")
def to_openmm_System(item, atom_indices="all", skip_digestion=False):
    """
    Accessing the System associated with a live OpenMM Context.

    Parameters
    ----------
    item : molecular system
        Live OpenMM Context with a single current structure.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' to retain the complete particle inventory.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.System
        Borrowed System returned by the Context.

    .. admonition:: User guide

        See :ref:`Tutorial_Form_openmm_Context`.

    .. versionadded:: 1.0.0
    """

    from ._runtime import require_whole

    require_whole(item, atom_indices, "all", to_openmm_System)
    return item.getSystem()
