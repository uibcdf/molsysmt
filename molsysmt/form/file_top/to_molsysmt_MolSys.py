from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:top")
def to_molsysmt_MolSys(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """Reading a GROMACS TOP into a native MolSys.

    Parameters
    ----------
    item : file:top
        Text topology with molecule definitions and an ordered molecule list.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Particle positions retained once in source order.
    structure_indices : str or empty sequence, default='all'
        The source has no structures. An empty request selects metadata only.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    molsysmt.MolSys
        Stable occurrence inventory with local atom and group labels.
        The system also carries partial connectivity, force-field type
        labels and available state A charges in elementary charge units.

    Notes
    -----
    ParmEd preprocesses includes and macros with FLEXIBLE defined. Keep the
    source for force-field terms and a compiled TPR for runtime choices.
    Repeated copies can share the same local ID. Select by position.

    .. versionadded:: 1.0.0
    """
    from molsysmt.basic._index_validation import validate_structure_indices

    from ._inventory import project

    validate_structure_indices(
        item, structure_indices, to_molsysmt_MolSys, count_getter=lambda _: 0
    )
    return project(item, atom_indices, topology_only=False)
