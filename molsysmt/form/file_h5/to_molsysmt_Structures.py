from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:h5")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:h5 to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions (0-based) in query order, including repeats.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source structure positions (0-based), preserving order and repetitions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Resulting object in molsysmt.Structures form.


    .. versionadded:: 1.0.0
    """

    import molsysmt as msm
    from molsysmt.form.mdtraj_HDF5TrajectoryFile.to_molsysmt_Structures import (
        to_molsysmt_Structures as mdtraj_HDF5TrajectoryFile_to_molsysmt_Structures,
    )

    from .to_mdtraj_HDF5TrajectoryFile import to_mdtraj_HDF5TrajectoryFile

    tmp_item = to_mdtraj_HDF5TrajectoryFile(item, skip_digestion=True)
    try:
        res_item = mdtraj_HDF5TrajectoryFile_to_molsysmt_Structures(
            tmp_item,
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            skip_digestion=True,
        )
    finally:
        msm.form.close(tmp_item)

    return res_item
