from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.GroTrajectoryFile")
def to_molsysmt_MolSys(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting a GRO reader's shared inventory and selected structures to MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atoms to retain once each in topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSys
        Provider labels and retained bonds, with coordinates in the same
        atom order. The GRO file does not establish graph completeness.


    .. versionadded:: 1.0.0
    """

    from .get_topological_attributes import _topology

    return _assemble(item, _topology(item), atom_indices, structure_indices)


def _assemble(item, inventory, atom_indices, structure_indices, *, companion=False):
    """Apply the same retained atom axis to the provider graph and geometry."""
    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.form.mdtraj_Topology._read_native import read_native

    from .to_mdtraj_Topology import _selected_topology
    from .to_molsysmt_Structures import to_molsysmt_Structures

    topology, atoms = _selected_topology(inventory, atom_indices, to_molsysmt_MolSys)
    provider_graph = inventory is item.topology
    result = read_native(topology, provider_graph=provider_graph, skip_digestion=True)
    result.structures = to_molsysmt_Structures(
        item,
        atom_indices=atoms,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    if captures_outputs():
        record_conversion_result(
            "mdtraj_gro_topology",
            source="companion_topology" if companion else "reader_topology",
            source_bonds=inventory.n_bonds,
            retained_bonds=topology.n_bonds,
            coordinates_read=True,
            connectivity_completeness="partial" if provider_graph else "complete",
            bond_evidence="unknown" if provider_graph else "explicit",
        )
    return result
