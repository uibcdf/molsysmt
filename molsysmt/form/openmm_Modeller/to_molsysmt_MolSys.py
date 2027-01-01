from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Modeller")
def to_molsysmt_MolSys(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    get_missing_bonds=True,
):
    """
    Converting from openmm.Modeller to molsysmt.MolSys.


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
    get_missing_bonds : bool, default=True
        Allow template inference when the source topology has no bonds.
        False keeps the declared graph for the native inventory.

    Returns
    -------
    molsysmt.MolSys
        Resulting object in molsysmt.MolSys form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.openmm_Topology._read_native import read_native

    from ..openmm_Topology._selection import retained_atoms
    from .to_molsysmt_Structures import to_molsysmt_Structures

    atom_indices = retained_atoms(item.topology, atom_indices, to_molsysmt_MolSys)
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
