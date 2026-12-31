from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mmcif.PdbxContainers.DataContainer")
def to_molsysmt_Topology(
    item,
    atom_indices="all",
    get_missing_bonds=True,
    skip_digestion=False,
    *,
    structure_indices="all",
):
    """
    Converting from mmcif.PdbxContainers.DataContainer to molsysmt.Topology.


    Parameters
    ----------
    item : mmcif.PdbxContainers.DataContainer
        Parsed categories for one deposited entry.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    get_missing_bonds : bool, default=True
        Whether to infer missing connectivity before constructing the stable
        inventory. False uses only supported deposited bond declarations.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : int, list, tuple, numpy.ndarray, or 'all', default='all'
        Deposited models that must share one stable atom inventory.

    Returns
    -------
    molsysmt.Topology
        Stable inventory shared by the deposited models.

    Raises
    ------
    StructuralInconsistencyError
        If the models have different atom inventories and cannot share one topology.

    .. versionadded:: 1.0.0
    """

    from ._model_axis import project_ensemble

    return project_ensemble(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        get_missing_bonds=get_missing_bonds,
    ).topology
