from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:topology_yaml")
def to_molsysmt_Topology(item, skip_digestion=False, *, atom_indices="all"):
    """
    Converting from file:topology_yaml to molsysmt.Topology.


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
    molsysmt.Topology
        Resulting object in molsysmt.Topology form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.molsysmt_TopologyDict.to_molsysmt_Topology import (
        to_molsysmt_Topology as dict_to_topology,
    )

    from .to_molsysmt_TopologyDict import to_molsysmt_TopologyDict

    tmp_item = to_molsysmt_TopologyDict(item, skip_digestion=True)
    return dict_to_topology(tmp_item, atom_indices=atom_indices, skip_digestion=True)
