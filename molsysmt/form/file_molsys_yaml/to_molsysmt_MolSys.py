from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:molsys_yaml")
def to_molsysmt_MolSys(
    item, skip_digestion=False, *, atom_indices="all", structure_indices="all"
):
    """Reading the selected inventory, chemistry and structures from MolSys YAML.

    Parameters
    ----------
    item : molecular system
        Source form supplying its declared atom inventory and connectivity.
    atom_indices : str or array-like of int, default='all'
        Source atom indices to retain together with their induced chemistry.
    structure_indices : str or array-like of int, default='all'
        Structure positions in request order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    molsysmt.MolSys
        Independent native domains retaining the selected observations.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_MolSysDict.to_molsysmt_MolSys import (
        to_molsysmt_MolSys as decode,
    )

    from .to_molsysmt_MolSysDict import to_molsysmt_MolSysDict

    return decode(
        to_molsysmt_MolSysDict(item, skip_digestion=True),
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
