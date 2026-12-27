from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mmcif.PdbxContainers.DataContainer")
def to_string_pdb_text(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from mmcif.PdbxContainers.DataContainer to string:pdb_text.


    Parameters
    ----------
    item : mmcif.PdbxContainers.DataContainer
        Parsed categories for one deposited entry.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    string:pdb_text
        PDB text for the selected models on one atom axis.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.molsysmt_MolSys.to_string_pdb_text import (
        to_string_pdb_text as molsysmt_MolSys_to_string_pdb_text,
    )

    from ._model_axis import project_ensemble

    tmp_item = project_ensemble(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
    )
    tmp_item = molsysmt_MolSys_to_string_pdb_text(tmp_item, skip_digestion=True)

    return tmp_item
