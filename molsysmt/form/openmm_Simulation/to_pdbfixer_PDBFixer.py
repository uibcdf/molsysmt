from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Simulation")
@dep_digest("pdbfixer")
def to_pdbfixer_PDBFixer(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Building a PDBFixer from the current Simulation pose.

    Parameters
    ----------
    item : molecular system
        OpenMM Simulation with a topology and a live Context.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain each selected atom once in topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' or select structure zero once.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    pdbfixer.PDBFixer
        In-memory fixer with a detached topology and current positions.

    Notes
    -----
    One snapshot supplies the coordinates and box of the selected atoms.
    The original topology stays unchanged. Time and velocities are omitted.
    The adapter passes positions and box vectors directly to a fresh fixer.
    This preserves OpenMM precision and avoids a temporary PDB file.

    .. admonition:: User guide

        See :ref:`Tutorial_Form_openmm_Simulation`.

    .. versionadded:: 1.0.0
    """

    from ..pdbfixer_PDBFixer._from_openmm import from_owned_openmm
    from ._pose import selected_pose

    topology, positions = selected_pose(
        item, atom_indices, structure_indices, to_pdbfixer_PDBFixer
    )
    return from_owned_openmm(topology, positions, to_pdbfixer_PDBFixer)
