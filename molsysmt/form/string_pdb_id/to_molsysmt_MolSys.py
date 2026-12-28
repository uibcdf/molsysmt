from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_id")
def to_molsysmt_MolSys(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    get_missing_bonds=True,
):
    """
    Converting from string:pdb_id to molsysmt.MolSys.


    Parameters
    ----------
    item : str
        PDB accession such as ``1VII`` or ``pdb_id:1VII``.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    get_missing_bonds : bool, default=True
        Whether to infer missing connectivity. False retains only supported
        deposited chem_comp_bond/struct_conn declarations, without template,
        terminal-H, peptide-link or distance inference. It does not certify
        complete chemistry or change the previous enabled default.

    Returns
    -------
    molsysmt.MolSys or list
        Aligned models on a shared atom inventory, or separate systems
        when the deposited models have incompatible inventories.


    .. versionadded:: 1.0.0
    """

    from ..mmcif_PdbxContainers_DataContainer.to_molsysmt_MolSys import (
        to_molsysmt_MolSys as project,
    )
    from ._entry import container

    return project(
        container(item),
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        get_missing_bonds=get_missing_bonds,
        skip_digestion=True,
    )
