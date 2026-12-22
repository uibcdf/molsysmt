from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mmcif.PdbxContainers.DataContainer")
def to_molsysmt_Topology(
    item, atom_indices="all", get_missing_bonds=True, skip_digestion=False
):
    """
    Converting from mmcif.PdbxContainers.DataContainer to molsysmt.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    get_missing_bonds : bool, default=True
        Whether to infer missing connectivity before constructing the stable
        inventory. False uses only supported deposited bond declarations.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Topology
        Resulting object in molsysmt.Topology form.

    Raises
    ------
    StructuralInconsistencyError
        If the models have different atom inventories and cannot share one topology.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import StructuralInconsistencyError

    from .to_molsysmt_MolSys import to_molsysmt_MolSys

    tmp_item = to_molsysmt_MolSys(
        item,
        atom_indices=atom_indices,
        get_missing_bonds=get_missing_bonds,
        skip_digestion=True,
    )

    if isinstance(tmp_item, list):
        raise StructuralInconsistencyError(
            reason="CIF models have different atom inventories. Convert the requested model to MolSys before querying a topology.",
            caller=__name__ + ".to_molsysmt_Topology",
        )
    return tmp_item.topology
