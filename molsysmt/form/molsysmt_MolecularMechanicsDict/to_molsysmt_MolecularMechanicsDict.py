from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolecularMechanicsDict")
def to_molsysmt_MolecularMechanicsDict(
    item, copy_if_all=True, skip_digestion=False, *, atom_indices="all"
):
    """
    Converting from molsysmt.MolecularMechanicsDict to molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    copy_if_all : bool, default=True
        Return an independent copy of a full input. False permits sharing it.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    atom_indices : int, list, tuple or numpy.ndarray, default='all'
        Atom positions in output order. A selection owns independent values.

    Returns
    -------
    molsysmt.MolecularMechanicsDict
        Resulting object in molsysmt.MolecularMechanicsDict form.

    .. versionadded:: 1.0.0
    """

    from .extract import extract

    return extract(
        item, atom_indices=atom_indices, copy_if_all=copy_if_all, skip_digestion=True
    )
