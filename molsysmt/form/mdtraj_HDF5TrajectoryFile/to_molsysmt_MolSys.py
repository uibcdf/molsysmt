from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.HDF5TrajectoryFile")
def to_molsysmt_MolSys(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from mdtraj.HDF5TrajectoryFile to molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Stored atom positions (0-based), retained once in topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source structure positions (0-based), preserving order and repetitions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSys
        Resulting object in molsysmt.MolSys form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.mdtraj_Topology._read_native import read_native
    from molsysmt.form.mdtraj_Topology.extract import extract

    from ._selection import inventory
    from .to_molsysmt_Structures import to_molsysmt_Structures

    topology, atoms = inventory(item, atom_indices, to_molsysmt_MolSys)
    selected = extract(
        topology, atom_indices=atoms, copy_if_all=False, skip_digestion=True
    )
    output = read_native(selected, skip_digestion=True)
    output.structures = to_molsysmt_Structures(
        item,
        atom_indices=atoms,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    return output
