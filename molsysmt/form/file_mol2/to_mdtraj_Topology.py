from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:mol2")
@dep_digest("parmed")
@dep_digest("mdtraj")
def to_mdtraj_Topology(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """
    Converting from file:mol2 to mdtraj.Topology.


    Parameters
    ----------
    item : molecular system
        Single Tripos MOL2 record with explicit atom identifiers.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain each selected atom once in file order, with its induced bonds.
    structure_indices : str or array-like of int, default='all'
        Only 'all' is supported. MDTraj Topology has no structure axis.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.Topology
        Resulting object in mdtraj.Topology form.


    Notes
    -----
    The native reader resolves bond endpoints by atom ID. The destination
    uses element symbols and omits MOL2 partial charges.
    Source atom identifiers and supported bond types are retained.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_MolSys.to_mdtraj_Topology import (
        to_mdtraj_Topology as export,
    )

    from ._projection import selected_native

    selected = selected_native(item, atom_indices, structure_indices, "mdtraj.Topology")
    return export(selected, skip_digestion=True)
