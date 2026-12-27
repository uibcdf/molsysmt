from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt.native import MolSysDict


@dep_digest("yaml")
@arg_digest(form="file:molsys_yaml")
def to_molsysmt_MolSysDict(
    item, skip_digestion=False, *, atom_indices="all", structure_indices="all"
):
    """
    Converting from file:molsys_yaml to molsysmt.MolSysDict.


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

    from molsysmt._private.yaml_reader import read_document

    data = read_document(item)

    from molsysmt.form.molsysmt_MolSysDict.extract import extract

    source = MolSysDict(data=data)
    return extract(
        source,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )
