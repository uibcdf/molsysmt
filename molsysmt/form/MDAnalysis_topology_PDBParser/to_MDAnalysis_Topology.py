from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="MDAnalysis.topology.PDBParser")
@dep_digest("MDAnalysis")
def to_MDAnalysis_Topology(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from MDAnalysis.topology.PDBParser to MDAnalysis.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain unique atoms in source topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is supported. A topology contains no coordinate axis.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    MDAnalysis.Topology
        Resulting object in MDAnalysis.Topology form.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.resident_inventory import retained_atoms
    from molsysmt._private.smonitor import NotImplementedMethodError
    from molsysmt._private.variables import is_all
    from molsysmt.form._whole_reader import require_topology_only

    require_topology_only(structure_indices, method="parsing an MDAnalysis topology")
    topology = item.parse()
    atoms = retained_atoms(
        topology, atom_indices, to_MDAnalysis_Topology, provider="mdanalysis"
    )
    if is_all(atoms):
        return topology
    if not atoms:
        raise NotImplementedMethodError(method="merging an empty MDAnalysis AtomGroup")
    from MDAnalysis import Universe

    from molsysmt.form.MDAnalysis_Universe._subset import subset_universe

    return subset_universe(
        Universe(topology, to_guess=()), atom_indices=atoms
    )._topology
