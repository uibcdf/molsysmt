from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="MDAnalysis.topology.PDBParser")
@dep_digest("MDAnalysis")
def to_molsysmt_Topology(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """
    Converting from MDAnalysis.topology.PDBParser to molsysmt.Topology.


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
    molsysmt.Topology
        Resulting object in molsysmt.Topology form.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.resident_inventory import retained_atoms
    from molsysmt.form._whole_reader import require_topology_only
    from molsysmt.form.MDAnalysis_Topology.to_molsysmt_Topology import (
        to_molsysmt_Topology as convert_topology,
    )

    require_topology_only(structure_indices, method="parsing a native topology")
    topology = item.parse()
    atoms = retained_atoms(
        topology, atom_indices, to_molsysmt_Topology, provider="mdanalysis"
    )
    return convert_topology(topology, atom_indices=atoms, skip_digestion=True)
