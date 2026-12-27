from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.TopologyDict")
def to_molsysmt_TopologyDict(item, skip_digestion=False, *, atom_indices="all"):
    """
    Converting from molsysmt.TopologyDict to molsysmt.TopologyDict.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : str or array-like of int, default='all'
        Atom positions to keep in canonical source order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.TopologyDict
        Resulting object in molsysmt.TopologyDict form.


    .. versionadded:: 1.0.0
    """
    from .extract import extract

    return extract(
        item, atom_indices=atom_indices, copy_if_all=True, skip_digestion=True
    )
