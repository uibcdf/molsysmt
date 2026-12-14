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
        Argument item.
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


    .. versionadded:: 1.0.0
    """

    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.form.rdkit_Mol.extract import extract

    molecule = item.to_rdkit()
    result = extract(
        molecule,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    if captures_outputs():
        record_conversion_result(
            "rdkit_molecule",
            engine="openff.Molecule.to_rdkit",
            n_atoms=result.GetNumAtoms(),
            n_conformers=result.GetNumConformers(),
            partial_charges=item.partial_charges is not None,
        )
    return result
