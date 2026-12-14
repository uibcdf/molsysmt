from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:mol2")
@dep_digest("parmed")
@dep_digest("mdtraj")
def to_mdtraj_Trajectory(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:mol2 to mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Single Tripos MOL2 record with explicit atom identifiers.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain each selected atom once in file order, with its induced bonds.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Zero-based structure positions. Repeated zeros repeat the MOL2 pose.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.Trajectory
        Resulting object in mdtraj.Trajectory form.


    Notes
    -----
    The native reader resolves bond endpoints by atom ID. The destination
    uses element symbols and omits MOL2 partial charges.
    Source atom identifiers and supported bond types are retained.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_MolSys.to_mdtraj_Trajectory import (
        to_mdtraj_Trajectory as export,
    )

    from ._projection import selected_native

    selected = selected_native(
        item, atom_indices, structure_indices, "mdtraj.Trajectory"
    )
    return export(selected, skip_digestion=True)
