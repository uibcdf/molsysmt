from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Topology")
def to_networkx_Graph(item, atom_indices="all", skip_digestion=False):
    """Exporting OpenMM atoms and their declared bonds to a NetworkX graph.

    Parameters
    ----------
    item : openmm.Topology
        Source inventory with explicit connectivity.
    atom_indices : int, list, tuple or numpy.ndarray, default='all'
        Atoms to keep in source order, together with their induced bonds.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    networkx.Graph
        Canonical node and edge attributes with contiguous node positions.
        No missing bonds are inferred.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.networkx_Graph._from_native import export_native

    from ._read_native import read_native

    native = read_native(
        item, atom_indices, get_missing_bonds=False, skip_digestion=True
    )
    return export_native(native.topology, chemical_states=native.chemical_states)
