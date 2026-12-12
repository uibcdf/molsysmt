from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:pdb")
def to_MDAnalysis_Topology(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """
    Converting from file:pdb to MDAnalysis.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain unique atoms in source topology order.
    structure_indices : str, default='all'
        Only 'all' is supported. The result has no selectable structure axis.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    MDAnalysis.Topology
        Resulting object in MDAnalysis.Topology form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.MDAnalysis_topology_PDBParser.to_MDAnalysis_Topology import (
        to_MDAnalysis_Topology as MDAnalysis_topology_PDBParser_to_MDAnalysis_Topology,
    )

    from .to_MDAnalysis_topology_PDBParser import to_MDAnalysis_topology_PDBParser

    tmp_item = to_MDAnalysis_topology_PDBParser(item, skip_digestion=True)
    tmp_item = MDAnalysis_topology_PDBParser_to_MDAnalysis_Topology(
        tmp_item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )

    return tmp_item
