from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openff.Molecule")
def to_string_smiles(item, skip_digestion=False, *, atom_indices="all"):
    """
    Converting from openff.Molecule to string:smiles.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Unique selected positions. A changed atom inventory is serialized
        through RDKit. The OpenFF writer emits unmapped SMILES in both cases.

    Returns
    -------
    string:smiles
        Resulting object in string:smiles form.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import ArgumentError
    from molsysmt._recorda import captures_outputs, record_conversion_result

    from ._projection import has_full_atom_axis

    if has_full_atom_axis(atom_indices, item.n_atoms):
        if item.n_atoms == 0:
            raise ArgumentError(
                "atom_indices",
                caller=to_string_smiles,
                message="SMILES requires at least one selected atom.",
            )
        result = item.to_smiles()
        if captures_outputs():
            record_conversion_result(
                "smiles_projection",
                engine="openff.Molecule.to_smiles",
                n_atoms=item.n_atoms,
                n_atom_map_numbers=0,
                n_source_conformers=item.n_conformers,
            )
        return "smiles:" + result

    from molsysmt.form.rdkit_Mol.to_string_smiles import _record_smiles_projection

    from .to_rdkit_Mol import to_rdkit_Mol

    graph = to_rdkit_Mol(
        item, atom_indices=atom_indices, structure_indices=[], skip_digestion=True
    )
    from rdkit import Chem

    if graph.GetNumAtoms() == 0:
        raise ArgumentError(
            "atom_indices",
            caller=to_string_smiles,
            message="SMILES requires at least one selected atom.",
        )
    for atom in graph.GetAtoms():
        atom.SetAtomMapNum(0)
    result = Chem.MolToSmiles(graph, allHsExplicit=True)
    _record_smiles_projection(graph, item.n_conformers, "rdkit.Chem.MolToSmiles")
    return "smiles:" + result
