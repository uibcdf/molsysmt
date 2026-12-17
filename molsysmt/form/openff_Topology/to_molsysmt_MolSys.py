from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openff.Topology")
def to_molsysmt_MolSys(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    use_first_conformers=False,
):
    """
    Converting from openff.Topology to molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        OpenFF Topology supplying atom identities and chemical assignments.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atom positions. Each selected atom appears once in source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    use_first_conformers : bool, default=False
        Accept the first conformers of multiple molecules as one positioned
        system. A single molecule supplies its first pose automatically.
        The periodic box is independent of coordinate availability.

    Returns
    -------
    molsysmt.MolSys
        Unique atoms in source order with any supplied partial charges.
        Contiguous atoms with matching OpenFF residue names and numbers
        form groups within a molecule. Chain and insertion labels delimit
        runs. Native groups keep the declared number and name.


    .. versionadded:: 1.0.0
    """
    from molsysmt._private.resident_inventory import retained_atoms

    from ..openff_Molecule._atom_data import native_mechanics
    from ..openff_Molecule._hierarchy import record_hierarchy
    from ._read_native import read_native
    from .to_molsysmt_Structures import to_molsysmt_Structures

    atom_indices = retained_atoms(
        item, atom_indices, to_molsysmt_MolSys, provider="openff"
    )
    tmp_item = read_native(item, atom_indices=atom_indices, skip_digestion=True)
    record_hierarchy(tmp_item.topology)
    tmp_item.structures = to_molsysmt_Structures(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        use_first_conformers=use_first_conformers,
        skip_digestion=True,
    )
    tmp_item.molecular_mechanics = native_mechanics(item, atom_indices)
    return tmp_item
