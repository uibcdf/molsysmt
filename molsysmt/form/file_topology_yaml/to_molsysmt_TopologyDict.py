from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt.native import TopologyDict


@dep_digest("yaml")
@arg_digest(form="file:topology_yaml")
def to_molsysmt_TopologyDict(item, skip_digestion=False, *, atom_indices="all"):
    """
    Converting from file:topology_yaml to molsysmt.TopologyDict.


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

    from molsysmt._private.yaml_reader import read_document

    data = read_document(item)

    from molsysmt.form.molsysmt_TopologyDict.extract import extract

    source = TopologyDict(data=data)
    return extract(
        source, atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
    )
