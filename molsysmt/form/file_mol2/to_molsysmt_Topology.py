from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:mol2")
def to_molsysmt_Topology(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """
    Converting from file:mol2 to molsysmt.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain unique atoms in source topology order.
    structure_indices : str, default='all'
        Only 'all' is supported. The result has no selectable structure axis.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Topology
        Resulting object in molsysmt.Topology form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form._whole_reader import require_topology_only
    from molsysmt.form.molsysmt_MolSys.to_molsysmt_Topology import (
        to_molsysmt_Topology as molsysmt_MolSys_to_molsysmt_Topology,
    )

    from .to_molsysmt_MolSys import to_molsysmt_MolSys

    require_topology_only(structure_indices, method="reading a MOL2 topology")
    tmp_item = to_molsysmt_MolSys(item, atom_indices=atom_indices, skip_digestion=True)
    tmp_item = molsysmt_MolSys_to_molsysmt_Topology(tmp_item, skip_digestion=True)

    return tmp_item
