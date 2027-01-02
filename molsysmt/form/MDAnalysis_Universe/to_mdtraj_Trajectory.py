from molsysmt._private.argdigest import arg_digest


@arg_digest(form="MDAnalysis.Universe")
def to_mdtraj_Trajectory(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from MDAnalysis.Universe to mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.Trajectory
        Selected inventory and structures. Nonblank per-atom chain IDs
        identify chains and MDAnalysis segment labels follow the groups.


    .. versionadded:: 1.0.0
    """

    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.form.molsysmt_MolSys.to_mdtraj_Trajectory import (
        to_mdtraj_Trajectory as molsysmt_MolSys_to_mdtraj_Trajectory,
    )

    from .to_molsysmt_MolSys import to_molsysmt_MolSys

    tmp_item = to_molsysmt_MolSys(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    result = molsysmt_MolSys_to_mdtraj_Trajectory(tmp_item, skip_digestion=True)
    if hasattr(item._topology, "segids"):
        # Each retained chain belongs to one source segment. MDTraj stores
        # the segment label on its groups rather than on the chain.
        names = tmp_item.topology.chains["chain_name"].tolist()
        for residue in result.topology.residues:
            residue.segment_id = names[residue.chain.index]
    if captures_outputs():
        record_conversion_result(
            "mdanalysis_mdtraj",
            n_segment_labels=sum(
                bool(group.segment_id) for group in result.topology.residues
            ),
        )
    return result
