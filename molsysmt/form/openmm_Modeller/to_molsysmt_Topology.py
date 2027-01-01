from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Modeller")
def to_molsysmt_Topology(
    item, atom_indices="all", skip_digestion=False, *, get_missing_bonds=True
):
    """
    Converting from openmm.Modeller to molsysmt.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    get_missing_bonds : bool, default=True
        Allow template inference when the source topology has no bonds.
        False keeps the declared graph for the native inventory.

    Returns
    -------
    molsysmt.Topology
        Resulting object in molsysmt.Topology form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.openmm_Topology.to_molsysmt_Topology import (
        to_molsysmt_Topology as openmm_Topology_to_molsysmt_Topology,
    )

    tmp_item = item.getTopology()
    tmp_item = openmm_Topology_to_molsysmt_Topology(
        tmp_item,
        atom_indices=atom_indices,
        get_missing_bonds=get_missing_bonds,
        skip_digestion=True,
    )

    return tmp_item
