from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:bcif.gz")
def to_molsysmt_Topology(
    item,
    atom_indices="all",
    skip_digestion=False,
    *,
    get_missing_bonds=True,
    structure_indices="all",
):
    """
    Converting from file:bcif.gz to molsysmt.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    get_missing_bonds : bool, default=True
        Whether to infer missing connectivity. False retains only supported
        deposited chem_comp_bond/struct_conn declarations, without template,
        terminal-H, peptide-link or distance inference. It does not certify
        complete chemistry or change the previous enabled default.
    structure_indices : int, list, tuple, numpy.ndarray, or 'all', default='all'
        Deposited models that must share one stable atom inventory.

    Returns
    -------
    molsysmt.Topology
        Resulting object in molsysmt.Topology form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.mmcif_PdbxContainers_DataContainer.to_molsysmt_Topology import (
        to_molsysmt_Topology as mmcif_PdbxContainers_DataContainer_to_molsysmt_Topology,
    )

    from .to_mmcif_PdbxContainers_DataContainer import (
        to_mmcif_PdbxContainers_DataContainer,
    )

    tmp_item = to_mmcif_PdbxContainers_DataContainer(item, skip_digestion=True)
    tmp_item = mmcif_PdbxContainers_DataContainer_to_molsysmt_Topology(
        tmp_item,
        atom_indices=atom_indices,
        get_missing_bonds=get_missing_bonds,
        structure_indices=structure_indices,
        skip_digestion=True,
    )

    return tmp_item
