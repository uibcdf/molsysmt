from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mmcif.PdbxContainers.DataContainer")
def to_mdtraj_Trajectory(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Converting from mmcif.PdbxContainers.DataContainer to mdtraj.Trajectory.


    Parameters
    ----------
    item : mmcif.PdbxContainers.DataContainer
        Parsed categories for one deposited entry.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.Trajectory
        Selected structures sharing one MDTraj atom inventory.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.molsysmt_MolSys.to_mdtraj_Trajectory import (
        to_mdtraj_Trajectory as molsysmt_MolSys_to_mdtraj_Trajectory,
    )

    from ._model_axis import project_ensemble

    tmp_item = project_ensemble(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
    )
    tmp_item = molsysmt_MolSys_to_mdtraj_Trajectory(tmp_item, skip_digestion=True)

    return tmp_item
