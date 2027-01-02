from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="MDAnalysis.AtomGroup")
@dep_digest("mdtraj")
def to_mdtraj_Trajectory(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """Converting selected AtomGroup positions to an MDTraj trajectory.

    Parameters
    ----------
    item : MDAnalysis.AtomGroup
        Source view of the parent universe.
    atom_indices : array_like or str, default='all'
        Local atom positions. Repeated positions retain one parent atom.
    structure_indices : array_like or str, default='all'
        Structure positions in the requested order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.Trajectory
        Selected structures and unique atoms in parent order, including
        available segment labels and chain IDs.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.variables import is_all
    from molsysmt.form.MDAnalysis_Universe.to_mdtraj_Trajectory import (
        to_mdtraj_Trajectory as convert_universe,
    )

    indices = item.indices if is_all(atom_indices) else item.indices[atom_indices]
    return convert_universe(
        item.universe,
        atom_indices=indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
