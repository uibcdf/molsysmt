from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSysDict")
def to_molsysmt_MolSysDict(
    item, skip_digestion=False, *, atom_indices="all", structure_indices="all"
):
    """
    Converting from molsysmt.MolSysDict to molsysmt.MolSysDict.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : str or array-like of int, default='all'
        Atom positions to keep in canonical source order.
    structure_indices : str or array-like of int, default='all'
        Structure positions in request order, including repetitions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSysDict
        Resulting object in molsysmt.MolSysDict form.


    .. versionadded:: 1.0.0
    """
    from .extract import extract

    return extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=True,
        skip_digestion=True,
    )
