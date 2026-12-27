from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.TopologyDict")
def to_molsysmt_Topology(item, skip_digestion=False, *, atom_indices="all"):
    """
    Converting from molsysmt.TopologyDict to molsysmt.Topology.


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

    from molsysmt.form._native_dict import decode_topology

    return decode_topology(item.data).extract(
        atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
    )
