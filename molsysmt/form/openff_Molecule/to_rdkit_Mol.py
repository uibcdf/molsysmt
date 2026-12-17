from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openff.Molecule")
@dep_digest("rdkit")
def to_rdkit_Mol(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from openff.Molecule to rdkit.Mol.


    Parameters
    ----------
    item : molecular system
        OpenFF molecule supplying the chemical graph and optional conformers.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    rdkit.Mol
        Independent molecule in the requested atom and conformer order.
        Complete partial charges use the RDKit atom property ``PartialCharge``.
        OpenFF atom map labels follow the selected atoms as RDKit atom map
        numbers. Explicit fractional orders use the ``fractional_bond_order``
        double property independently of the graph bond type.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.variables import is_all
    from molsysmt.form.rdkit_Mol._annotations import record_molecule
    from molsysmt.form.rdkit_Mol.extract import extract

    from ._atom_data import atom_map, formal_charge_value, molecule_charges
    from ._read_native import _fractional_order_value

    labels = atom_map(item)
    molecule_charges(item)
    for atom in item.atoms:
        formal_charge_value(atom)
    for bond in item.bonds:
        _fractional_order_value(bond)
    molecule = item.to_rdkit()
    result = extract(
        molecule,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    # The Toolkit copies the dictionary as a string on the whole molecule.
    # Write labels after extraction so they do not affect stereo perception.
    result.ClearProp("atom_map")
    if labels:
        positions = range(item.n_atoms) if is_all(atom_indices) else atom_indices
        for atom, index in zip(result.GetAtoms(), positions, strict=True):
            if index in labels:
                atom.SetAtomMapNum(int(labels[index]))
    record_molecule(result, "openff.Molecule.to_rdkit", "PartialCharge")
    return result
