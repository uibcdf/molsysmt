from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.GromacsTopologyFile")
def to_molsysmt_Topology(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """
    Converting from parmed.GromacsTopologyFile to molsysmt.Topology.


    Parameters
    ----------
    item : molecular system
        Parsed GROMACS topology with its provider inventory.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Particle positions retained once in source order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : str, default='all'
        Only the complete structure axis applies to a topology.

    Returns
    -------
    molsysmt.Topology
        Resulting object in molsysmt.Topology form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form._whole_reader import require_topology_only

    require_topology_only(
        structure_indices, method="parmed_GromacsTopologyFile.to_molsysmt_Topology"
    )

    from molsysmt.form.parmed_Structure.to_molsysmt_Topology import (
        to_molsysmt_Topology as parmed_Structure_to_molsysmt_Topology,
    )

    return parmed_Structure_to_molsysmt_Topology(
        item, atom_indices=atom_indices, skip_digestion=True
    )
