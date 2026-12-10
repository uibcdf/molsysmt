from molsysmt._private.argdigest import arg_digest


@arg_digest(form="pdbfixer.PDBFixer")
def to_molsysmt_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Converting from pdbfixer.PDBFixer to molsysmt.Topology.


    Parameters
    ----------
    item : molecular system
        PDBFixer source with an OpenMM atom inventory.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Unique source atom positions. The native inventory retains source order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Topology
        Resulting object in molsysmt.Topology form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.openmm_Topology.to_molsysmt_Topology import (
        to_molsysmt_Topology as openmm_Topology_to_molsysmt_Topology,
    )

    tmp_item = item.topology
    tmp_item = openmm_Topology_to_molsysmt_Topology(
        tmp_item, atom_indices=atom_indices, skip_digestion=True
    )

    return tmp_item
