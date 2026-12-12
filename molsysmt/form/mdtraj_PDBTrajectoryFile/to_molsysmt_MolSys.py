from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.PDBTrajectoryFile")
def to_molsysmt_MolSys(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from mdtraj.PDBTrajectoryFile to molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atoms to retain once each, in PDB topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSys
        Resulting object in molsysmt.MolSys form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.mdtraj_Topology._read_native import read_native

    from .to_mdtraj_Topology import _selected_topology
    from .to_molsysmt_Structures import to_molsysmt_Structures

    topology, atoms = _selected_topology(
        item, atom_indices, to_molsysmt_MolSys, copy_if_all=False
    )
    output = read_native(topology, skip_digestion=True)
    output.structures = to_molsysmt_Structures(
        item,
        atom_indices=atoms,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    return output
