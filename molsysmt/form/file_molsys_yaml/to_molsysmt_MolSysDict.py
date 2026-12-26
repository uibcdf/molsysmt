from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt.native import MolSysDict


@dep_digest("yaml")
@arg_digest(form="file:molsys_yaml")
def to_molsysmt_MolSysDict(item, skip_digestion=False):
    """
    Converting from file:molsys_yaml to molsysmt.MolSysDict.


    Parameters
    ----------
    item : molecular system
        Argument item.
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

    return MolSysDict(data=data)
