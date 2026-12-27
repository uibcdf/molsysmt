from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:top")
def to_molsysmt_Topology(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """Reading a GROMACS TOP into a native Topology.

    Parameters
    ----------
    item : file:top
        Text topology with molecule definitions and an ordered molecule list.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Particle positions retained once in source order.
    structure_indices : str, default='all'
        A TOP has no structure axis. Only 'all' is accepted.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    molsysmt.Topology
        Stable occurrence inventory with local atom and group labels.

    Notes
    -----
    ParmEd preprocesses includes and macros with FLEXIBLE defined. Keep the
    source for force-field terms and a compiled TPR for runtime choices.
    Repeated copies can share the same local ID. Select by position.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form._whole_reader import require_topology_only

    from ._inventory import project

    require_topology_only(structure_indices, method="file:top to molsysmt.Topology")
    return project(item, atom_indices, topology_only=True)
