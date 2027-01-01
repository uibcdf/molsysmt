from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Simulation")
def to_molsysmt_Topology(
    item, atom_indices="all", skip_digestion=False, *, get_missing_bonds=True
):
    """
    Reading a Simulation's declared inventory into a native topology.

    Parameters
    ----------
    item : molecular system
        OpenMM Simulation with a topology and a live Context.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain each selected atom once in topology order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    get_missing_bonds : bool, default=True
        Allow template inference when the source topology has no bonds.
        False keeps the declared graph for the native inventory.

    Returns
    -------
    molsysmt.Topology
        Stable inventory without coordinates or a simulation runtime.

    .. admonition:: User guide

        See :ref:`Tutorial_Form_openmm_Simulation`.

    .. versionadded:: 1.0.0
    """

    from ..openmm_Topology._selection import retained_atoms
    from ..openmm_Topology.to_molsysmt_Topology import to_molsysmt_Topology as project

    atoms = retained_atoms(item.topology, atom_indices, to_molsysmt_Topology)
    return project(
        item.topology,
        atom_indices=atoms,
        get_missing_bonds=get_missing_bonds,
        skip_digestion=True,
    )
