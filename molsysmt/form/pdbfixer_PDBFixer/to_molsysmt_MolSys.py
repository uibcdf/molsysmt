from molsysmt._private.argdigest import arg_digest


@arg_digest(form="pdbfixer.PDBFixer")
def to_molsysmt_MolSys(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    get_missing_bonds=True,
):
    """
    Converting from pdbfixer.PDBFixer to molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        PDBFixer source with an OpenMM atom inventory.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Unique source atom positions. The native inventory retains source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions on the single-structure axis. Use [0, 0] to repeat the pose
        and its periodic box, or [] to keep the inventory with zero structures.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    get_missing_bonds : bool, default=True
        Allow template inference when the source topology has no bonds.
        False keeps the declared graph for the native inventory.

    Returns
    -------
    molsysmt.MolSys
        Resulting object in molsysmt.MolSys form.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.variables import is_all

    # Match the canonical native topology order across every source domain.
    if not is_all(atom_indices):
        atom_indices = sorted(atom_indices)

    from molsysmt.form.openmm_Topology._read_native import read_native

    from .to_molsysmt_Structures import to_molsysmt_Structures

    output = read_native(
        item.topology,
        get_missing_bonds=get_missing_bonds,
        atom_indices=atom_indices,
        skip_digestion=True,
    )
    output.structures = to_molsysmt_Structures(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    return output
