from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="rdkit.Mol")
@dep_digest("openff.toolkit")
@dep_digest("rdkit")
def to_openff_Molecule(
    item, skip_digestion=False, *, atom_indices="all", structure_indices="all"
):
    """
    Converting from rdkit.Mol to openff.Molecule.


    Parameters
    ----------
    item : molecular system
        RDKit molecule with graph stereo and optional conformers and charges.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Unique source atoms in the desired RDKit order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Conformer positions in request order, including repeated positions.

    Returns
    -------
    openff.Molecule
        Independent OpenFF molecule with selected conformers. OpenFF expands
        implicit hydrogens. Use an explicit hydrogen inventory for an exact
        atom map and per-atom charge transfer.

    Raises
    ------
    NotCompatibleConversionError
        If an E/Z assignment cannot be verified or an explicit partial
        charge series is incomplete or would omit new hydrogen atoms.


    .. versionadded:: 1.0.0
    """

    from openff.toolkit.topology import Molecule
    from rdkit import Chem

    from molsysmt._private.smonitor import NotCompatibleConversionError
    from molsysmt._recorda import captures_outputs, record_conversion_result

    from .extract import extract
    from .get_mechanical_attributes import _partial_charge_series

    source = Chem.Mol(item)
    converted = _normalize_double_bonds(source)
    selected = extract(
        source,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )
    charge_source, charges = _partial_charge_series(selected)
    if charges is None and any(
        atom.HasProp("PartialCharge") or atom.HasProp("_MolSysMTPartialCharge")
        for atom in selected.GetAtoms()
    ):
        raise NotCompatibleConversionError(
            "rdkit.Mol",
            "openff.Molecule",
            {"partial_charge"},
            caller=to_openff_Molecule,
            message="OpenFF requires a complete finite partial charge series on the selected atoms.",
        )
    if charges is not None and any(
        atom.GetNumImplicitHs() or atom.GetNumExplicitHs()
        for atom in selected.GetAtoms()
    ):
        raise NotCompatibleConversionError(
            "rdkit.Mol",
            "openff.Molecule",
            {"partial_charge"},
            caller=to_openff_Molecule,
            message="OpenFF hydrogen expansion would add atoms without partial charges. Supply an explicit hydrogen inventory with charges.",
        )
    for index, atom in enumerate(selected.GetAtoms()):
        if charges is not None:
            atom.SetDoubleProp("PartialCharge", float(charges[index]))
        if atom.HasProp("_MolSysMTAtomName"):
            atom.SetProp("_Name", atom.GetProp("_MolSysMTAtomName"))
    result = Molecule.from_rdkit(selected)
    if captures_outputs():
        record_conversion_result(
            "openff_molecule",
            engine="openff.Molecule.from_rdkit",
            n_atoms=result.n_atoms,
            n_conformers=result.n_conformers,
            n_added_hydrogens=result.n_atoms - selected.GetNumAtoms(),
            partial_charge_source=charge_source,
            n_source_stereo_reassignments=converted,
        )
    return result


def _normalize_double_bonds(molecule):
    """Verify graph-based E/Z assignments for RDKit's relative stereo tags."""
    from rdkit import Chem

    from molsysmt._private.smonitor import NotCompatibleConversionError
    from molsysmt._private.stereochemistry import assign_cip

    relative = (Chem.BondStereo.STEREOCIS, Chem.BondStereo.STEREOTRANS)
    indices = [
        bond.GetIdx() for bond in molecule.GetBonds() if bond.GetStereo() in relative
    ]
    if not indices:
        return 0

    # Cis/trans refers to the stored neighbors. Either may be lower priority.
    # Never infer an absolute label from that tag or from the first conformer.
    reference = assign_cip(Chem.Mol(molecule))
    Chem.SetDoubleBondNeighborDirections(molecule)
    Chem.AssignStereochemistry(molecule, cleanIt=True, force=True)
    for index in indices:
        bond = reference.GetBondWithIdx(index)
        label = bond.GetProp("_CIPCode") if bond.HasProp("_CIPCode") else None
        stereo = molecule.GetBondWithIdx(index).GetStereo()
        expected = {"E": Chem.BondStereo.STEREOE, "Z": Chem.BondStereo.STEREOZ}
        if label not in expected or stereo != expected[label]:
            raise NotCompatibleConversionError(
                "rdkit.Mol",
                "openff.Molecule",
                {"bond_stereochemistry"},
                caller=to_openff_Molecule,
                message=f"Could not verify the E/Z assignment of bond {index} for OpenFF.",
            )
    return len(indices)
