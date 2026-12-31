"""Converting an RDKit molecule into normalized native chemical-state storage."""

import pandas as pd

_RDKIT_BOND_STEREOCHEMISTRY = {
    "STEREOE": "E",
    "STEREOZ": "Z",
    "STEREOCIS": "cis",
    "STEREOTRANS": "trans",
}


def _rdkit_atom_stereochemistry(atom):
    if atom.HasProp("_CIPCode"):
        value = atom.GetProp("_CIPCode")
        if value in {"R", "S", "r", "s"}:
            return value
    return "unspecified"


def _rdkit_bond_metadata(bond):
    """Return independent canonical values supplied by one RDKit bond."""

    from ._annotations import explicit_fractional_order

    bond_type_name = str(bond.GetBondType()).upper()
    numeric_order = float(bond.GetBondTypeAsDouble())
    is_aromatic = bool(bond.GetIsAromatic())
    is_dative = bond_type_name.startswith("DATIVE")

    if is_aromatic or not numeric_order.is_integer():
        bond_order = pd.NA
        fractional_order = numeric_order
    else:
        bond_order = int(numeric_order)
        fractional_order = pd.NA

    supplied = explicit_fractional_order(bond)
    if supplied is not None:
        fractional_order = supplied
        if bond_type_name == "UNSPECIFIED":
            bond_order = pd.NA

    stereochemistry = _RDKIT_BOND_STEREOCHEMISTRY.get(str(bond.GetStereo()))
    stereo_atoms = list(bond.GetStereoAtoms())
    if stereochemistry is None or len(stereo_atoms) != 2:
        stereochemistry = pd.NA
        stereo_atoms = [pd.NA, pd.NA]

    donor = bond.GetBeginAtomIdx() if is_dative else pd.NA
    acceptor = bond.GetEndAtomIdx() if is_dative else pd.NA
    return {
        "bond_id": str(bond.GetIdx()),
        "bond_order": bond_order,
        "fractional_bond_order": fractional_order,
        "bond_type": "dative" if is_dative else "covalent",
        "is_aromatic": is_aromatic,
        "is_conjugated": bool(bond.GetIsConjugated()),
        "stereochemistry": stereochemistry,
        "stereo_atom1_index": stereo_atoms[0],
        "stereo_atom2_index": stereo_atoms[1],
        "donor_atom_index": donor,
        "acceptor_atom_index": acceptor,
        "evidence": "explicit",
    }


def read_native(
    item, atom_indices="all", skip_digestion=False, *, multiplicity_basis=None
):
    """Read the stable inventory and chemical state from a private RDKit copy."""
    from rdkit import Chem

    from molsysmt._private.stereochemistry import assign_cip
    from molsysmt._private.variables import is_all
    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.native import MolSys

    item = Chem.Mol(item)
    Chem.AssignStereochemistry(item, cleanIt=False, force=True)
    declared_bond_stereo = [
        (bond.GetStereo(), list(bond.GetStereoAtoms())) for bond in item.GetBonds()
    ]
    assign_cip(item)
    # Accurate CIP labeling can normalize E/Z tags into reference-relative
    # cis/trans. Preserve the input adapter's declared bond representation;
    # atom labels above still come from the accurate labeler.
    for bond, (stereo, references) in zip(item.GetBonds(), declared_bond_stereo):
        if len(references) == 2:
            bond.SetStereoAtoms(*references)
        bond.SetStereo(stereo)
    native = MolSys(n_atoms=item.GetNumAtoms())

    tmp_item = native.topology

    atoms = list(item.GetAtoms())
    tmp_item.atoms["atom_id"] = [
        atom.GetProp("_MolSysMTAtomID")
        if atom.HasProp("_MolSysMTAtomID")
        else str(atom.GetIdx())
        for atom in atoms
    ]
    tmp_item.atoms["atom_name"] = [
        atom.GetProp("_MolSysMTAtomName")
        if atom.HasProp("_MolSysMTAtomName")
        else (
            atom.GetPDBResidueInfo().GetName().strip()
            if atom.GetPDBResidueInfo() is not None
            else atom.GetProp("_Name")
            if atom.HasProp("_Name") and atom.GetProp("_Name")
            else f"{atom.GetSymbol()}{atom.GetIdx()}"
        )
        for atom in atoms
    ]
    tmp_item.atoms["atom_type"] = [atom.GetSymbol() for atom in atoms]
    tmp_item.atoms["isotope"] = pd.array(
        [atom.GetIsotope() or pd.NA for atom in atoms], dtype="UInt16"
    )

    atom_attributes = {
        "formal_charge": [atom.GetFormalCharge() for atom in atoms],
        "is_aromatic": [atom.GetIsAromatic() for atom in atoms],
        "n_unpaired_electrons": [atom.GetNumRadicalElectrons() for atom in atoms],
        "n_implicit_hydrogens": [atom.GetNumImplicitHs() for atom in atoms],
        "n_explicit_hydrogens": [atom.GetNumExplicitHs() for atom in atoms],
        "allows_implicit_hydrogens": [not atom.GetNoImplicit() for atom in atoms],
        "stereochemistry": [_rdkit_atom_stereochemistry(atom) for atom in atoms],
    }
    for attribute, values in atom_attributes.items():
        native.chemical_states._set_chemical_state_atom_attribute(attribute, values)

    bonds = list(item.GetBonds())
    if bonds:
        metadata = [_rdkit_bond_metadata(bond) for bond in bonds]
        if multiplicity_basis is not None:
            from molsysmt.native._chemical_state import _MULTIPLICITY_ORIGINS

            for row, basis in zip(metadata, multiplicity_basis, strict=True):
                row["multiplicity_basis"] = basis
                row["bond_order_evidence"] = (
                    _MULTIPLICITY_ORIGINS.get(basis)
                    if pd.notna(row["bond_order"])
                    else None
                )
        native.chemical_states._append_chemical_state_bonds(
            [[bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()] for bond in bonds],
            **{field: [row[field] for row in metadata] for field in metadata[0]},
        )
    native.chemical_states._states[0].connectivity_completeness = "complete"

    native.rebuild_components()
    native.rebuild_molecules()
    tmp_item.rebuild_entities()

    if not is_all(atom_indices):
        native = native.extract(atom_indices=atom_indices, skip_digestion=True)

    if captures_outputs():
        selected = atoms if is_all(atom_indices) else [atoms[i] for i in atom_indices]
        mapped = sum(atom.GetAtomMapNum() != 0 for atom in selected)
        if mapped:
            record_conversion_result(
                "rdkit_atom_maps",
                status="omitted",
                n_mapped_atoms=mapped,
                n_selected_atoms=len(selected),
                scope="source_metadata",
            )

    return native
