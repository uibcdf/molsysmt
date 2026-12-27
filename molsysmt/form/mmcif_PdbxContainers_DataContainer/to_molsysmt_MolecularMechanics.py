from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mmcif.PdbxContainers.DataContainer")
def to_molsysmt_MolecularMechanics(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from mmcif.PdbxContainers.DataContainer to molsysmt.MolecularMechanics.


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
    molsysmt.MolecularMechanics
        Native mechanics domain. Reading a deposit does not parameterize it.


    .. versionadded:: 1.0.0
    """

    from ._model_axis import project_ensemble

    tmp_item = project_ensemble(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
    )

    return tmp_item.molecular_mechanics
