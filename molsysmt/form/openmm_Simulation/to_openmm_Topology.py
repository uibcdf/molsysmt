from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Simulation")
def to_openmm_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Copying the declared OpenMM topology of a Simulation.

    Parameters
    ----------
    item : molecular system
        OpenMM Simulation with a topology and a live Context.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain each selected atom once in topology order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.Topology
        Selected inventory with its declared topology box vectors.

    .. admonition:: User guide

        See :ref:`Tutorial_Form_openmm_Simulation`.

    .. versionadded:: 1.0.0
    """

    from ..openmm_Topology._selection import retained_atoms
    from ..openmm_Topology.to_openmm_Topology import to_openmm_Topology as project

    atoms = retained_atoms(item.topology, atom_indices, to_openmm_Topology)
    return project(item.topology, atom_indices=atoms, skip_digestion=True)
