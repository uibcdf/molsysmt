from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Simulation")
def to_file_pdb(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Writing the current Simulation pose to a PDB file.

    Parameters
    ----------
    item : molecular system
        OpenMM Simulation with a topology and a live Context.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain each selected atom once in topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' or select structure zero once.
    output_filename : str or pathlib.Path, default=None
        Required path for the selected pose in PDB format.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:pdb
        Path of the caller-owned PDB file.

    Raises
    ------
    ArgumentError
        If the destination path is missing.
    NotCompatibleConversionError
        If the selection contains no atoms.

    Notes
    -----
    One snapshot supplies the coordinates and box of the selected atoms.
    The original topology stays unchanged. Time and velocities are omitted.
    The selection must retain at least one atom. OpenMM writes positions and
    box lengths in angstroms with the precision of the PDB format.

    .. admonition:: User guide

        See :ref:`Tutorial_Form_openmm_Simulation`.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import ArgumentError, NotCompatibleConversionError

    from ..openmm_Topology.to_file_pdb import to_file_pdb as write
    from ._pose import selected_pose

    if output_filename is None:
        raise ArgumentError(
            "output_filename",
            caller=to_file_pdb,
            message="Supply a destination PDB path.",
        )
    topology, positions = selected_pose(
        item, atom_indices, structure_indices, to_file_pdb
    )
    if not topology.getNumAtoms():
        raise NotCompatibleConversionError(
            "openmm.Simulation",
            "file:pdb",
            {"coordinates"},
            caller=to_file_pdb,
            message="PDB export requires at least one atom.",
        )
    return write(
        topology,
        coordinates=positions[None],
        output_filename=output_filename,
        skip_digestion=True,
    )
