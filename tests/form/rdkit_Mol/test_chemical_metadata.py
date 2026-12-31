import numpy as np
import pandas as pd
import pytest

Chem = pytest.importorskip("rdkit.Chem")

import molsysmt as msm  # noqa: E402
from molsysmt import pyunitwizard as puw  # noqa: E402


def test_native_import_distinguishes_atom_maps_from_identifiers(tmp_path):
    source = Chem.MolFromSmiles("[CH3:1]CO")
    system, report = msm.convert(source, to_form="molsysmt.MolSys", return_report=True)
    assert report.outcome == "lossy"
    assert [(i.kind, i.scope) for i in report.issues if i.attribute == "atom_map"] == [
        ("unsupported", "source_metadata")
    ]
    with pytest.raises(msm.NotCompatibleConversionError, match="atom_map"):
        msm.convert(source, to_form="molsysmt.MolSys", selection=[2, 0], strict=True)
    fragment = msm.convert(
        source, to_form="molsysmt.MolSys", selection=[1, 2], strict=True
    )
    assert msm.get(fragment, element="atom", atom_id=True) == ["1", "2"]
    output = msm.convert(system, to_form=tmp_path / "labels.h5msm")
    for item in (system, msm.convert(output, to_form="molsysmt.MolSys")):
        assert msm.get(item, element="atom", atom_id=True) == ["0", "1", "2"]
        restored = msm.convert(item, to_form="rdkit.Mol")
        assert [atom.GetAtomMapNum() for atom in restored.GetAtoms()] == [0, 0, 0]
    assert [atom.GetAtomMapNum() for atom in source.GetAtoms()] == [1, 0, 0]


def test_recorda_reports_only_selected_rdkit_map_omissions(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = Chem.MolFromSmiles("[CH3:1]CO")
    for indices in ([0, 1], [1, 2]):
        _, receipt = msm.convert(source, selection=indices, return_recorda=True)
        path = receipt.operations[0]["outputs"]["conversion_path"]
        omissions = [leg["rdkit_atom_maps"] for leg in path if "rdkit_atom_maps" in leg]
        if 0 in indices:
            assert omissions == [
                dict(
                    status="omitted",
                    n_selected_atoms=2,
                    n_mapped_atoms=1,
                    scope="source_metadata",
                )
            ]
        else:
            assert not omissions
        assert (
            recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
            == receipt
        )


def test_rdkit_mol_to_molsys_preserves_bond_order_and_formal_charge():
    mol = Chem.MolFromSmiles("[NH3+]C(=O)O")

    molsys = msm.convert(mol, to_form="molsysmt.MolSys")

    orders = (
        molsys.chemical_states._resolve_chemical_state().bonds["bond_order"].tolist()
    )
    formal_charge = msm.get(molsys, element="atom", formal_charge=True)

    assert 2 in orders
    assert formal_charge[0] == 1


def test_rdkit_mol_to_molsys_preserves_aromatic_bonds_in_viewerjson():
    mol = Chem.MolFromSmiles("c1ccccc1")

    molsys = msm.convert(mol, to_form="molsysmt.MolSys")
    viewer_json = molsys.to_form("molsysmt.ViewerJSON").to_dict()

    assert set(viewer_json["bonds"]["order"]) == {"aromatic"}
    assert set(viewer_json["bonds"]["type"]) == {"covalent"}
    assert viewer_json["atoms"]["formal_charge"] == [0] * mol.GetNumAtoms()
    assert all(msm.get(mol, element="bond", bond_is_aromatic=True))


def test_rdkit_rich_atom_and_bond_fields_remain_independent():
    mol = Chem.MolFromSmiles("[NH3+][C@H](C)C(=O)/N=C/C1=CC=CC=C1")

    topology = msm.convert(mol, to_form="molsysmt.MolSys")

    assert msm.get(topology, element="atom", formal_charge=True)[0] == 1
    assert "R" in msm.get(topology, element="atom", atom_stereochemistry=True)
    assert any(msm.get(topology, element="atom", atom_is_aromatic=True))
    assert any(msm.get(topology, element="bond", bond_is_conjugated=True))
    assert any(
        not pd.isna(value) and value == "E"
        for value in msm.get(topology, element="bond", bond_stereochemistry=True)
    )
    aromatic = msm.select(topology, "bond_is_aromatic==True", element="bond")
    assert aromatic
    assert all(
        value == pytest.approx(1.5)
        for value in msm.get(
            topology,
            element="bond",
            selection=aromatic,
            fractional_bond_order=True,
        )
    )
    assert all(
        pd.isna(value)
        for value in msm.get(
            topology, element="bond", selection=aromatic, bond_order=True
        )
    )


def test_rdkit_dative_direction_is_preserved_without_joining_components():
    mol = Chem.MolFromSmiles("[NH3]->[Cu+2]")

    topology = msm.convert(mol, to_form="molsysmt.MolSys")

    assert msm.get(topology, element="bond", bond_type=True) == ["dative"]
    assert msm.get(topology, element="bond", bond_donor_atom_index=True) == [0]
    assert msm.get(topology, element="bond", bond_acceptor_atom_index=True) == [1]
    assert msm.get(topology, element="bond", bond_joins_components=True) == [False]
    assert msm.get(topology, element="system", n_components=True) == 2


def test_rdkit_native_conversion_report_is_equivalent_for_supported_subset():
    mol = Chem.MolFromSmiles("c1ccccc1")

    _, report = msm.convert(mol, to_form="molsysmt.MolSys", return_report=True)

    assert report.outcome == "equivalent"
    assert report.issues == ()


def test_rdkit_isotope_is_preserved_and_no_longer_reported_as_loss():
    mol = Chem.MolFromSmiles("[13CH4]")

    topology, report = msm.convert(mol, to_form="molsysmt.MolSys", return_report=True)

    assert msm.get(topology, element="atom", isotope=True) == [13]
    assert report.outcome == "equivalent"
    assert report.issues == ()


def test_rdkit_native_roundtrip_preserves_supported_chemical_semantics():
    smiles = "C[N+](C)(C)C.F[13C@](Cl)(Br)I.C/C=C/C.c1ccccc1"
    molecule = Chem.MolFromSmiles(smiles)
    charges = np.linspace(-0.4, 0.4, molecule.GetNumAtoms())
    for atom, charge in zip(molecule.GetAtoms(), charges):
        atom.SetDoubleProp("_MolSysMTPartialCharge", float(charge))

    native = msm.convert(molecule, to_form="molsysmt.MolSys")
    recovered = msm.convert(native, to_form="rdkit.Mol")

    assert Chem.MolToSmiles(recovered, isomericSmiles=True) == Chem.MolToSmiles(
        molecule, isomericSmiles=True
    )
    recovered_charges = msm.get(recovered, element="atom", partial_charge=True)
    np.testing.assert_allclose(
        puw.get_value(recovered_charges, to_unit="elementary_charge"), charges
    )


def test_rdkit_native_roundtrip_preserves_namespaced_atom_identity():
    molecule = Chem.MolFromSmiles("CO")
    molecule.GetAtomWithIdx(0).SetProp("_MolSysMTAtomID", "carbon-alpha")
    molecule.GetAtomWithIdx(0).SetProp("_MolSysMTAtomName", "CA")

    native = msm.convert(molecule, to_form="molsysmt.MolSys")
    recovered = msm.convert(native, to_form="rdkit.Mol")
    second_native = msm.convert(recovered, to_form="molsysmt.MolSys")

    assert native.topology.atoms["atom_id"].tolist() == ["carbon-alpha", "1"]
    assert second_native.topology.atoms["atom_id"].tolist() == ["carbon-alpha", "1"]
    assert second_native.topology.atoms["atom_name"].tolist() == ["CA", "O1"]


@pytest.mark.parametrize("smiles, label", [("F/C=C/Cl", "E"), (r"F/C=C\Cl", "Z")])
@pytest.mark.parametrize(
    "order, references", [([3, 2, 1, 0], [0, 3]), ([0, 2, 1, 3], [3, 0])]
)
def test_stereo_neighbors_follow_their_bond_endpoints(
    smiles, label, order, references, tmp_path
):
    source = Chem.MolFromSmiles(smiles)
    renumbered = Chem.RenumberAtoms(source, order)
    native = msm.convert(renumbered, to_form="molsysmt.MolSys")
    permuted = msm.permute_atoms(msm.convert(source), atom_indices=order)
    stored = msm.convert(native, to_form=str(tmp_path / "stereo.h5msm"))
    for item in (native, permuted, msm.convert(stored)):
        bonds = item.chemical_states.get_bonds()
        double = bonds.loc[bonds.bond_order == 2].iloc[0]
        assert (double.atom1_index, double.atom2_index) == (1, 2)
        assert double.stereochemistry == label
        assert [double.stereo_atom1_index, double.stereo_atom2_index] == references
        rebuilt = msm.convert(item, to_form="rdkit.Mol")
        assert Chem.MolToSmiles(rebuilt, isomericSmiles=True) == smiles

    for selection in ([0, 1, 2], [1, 2, 3]):
        cut = msm.extract(native, selection=selection).chemical_states.get_bonds()
        assert (cut.bond_order == 2).sum() == 1
        for field in ("stereochemistry", "stereo_atom1_index", "stereo_atom2_index"):
            assert field not in cut or cut[field].isna().all()
    assert Chem.MolToSmiles(renumbered, isomericSmiles=True) == smiles


def test_aromatic_graph_order_does_not_invent_a_calculated_order():
    source = Chem.MolFromSmiles("c1ccccc1")
    native = msm.convert(source, to_form="molsysmt.MolSys")
    result = msm.convert(native, to_form="rdkit.Mol")
    for bond in result.GetBonds():
        assert bond.GetIsAromatic()
        assert not bond.HasProp("fractional_bond_order")


@pytest.mark.parametrize("value", ["bad", float("inf"), float("nan")])
def test_invalid_fractional_annotation_is_not_replaced_by_graph_order(value):
    from molsysmt._private.smonitor import StructuralInconsistencyError

    source = Chem.MolFromSmiles("C=O")
    bond = source.GetBondWithIdx(0)
    if isinstance(value, str):
        bond.SetProp("fractional_bond_order", value)
    else:
        bond.SetDoubleProp("fractional_bond_order", value)
    with pytest.raises(StructuralInconsistencyError, match="fractional_bond_order"):
        msm.convert(source, to_form="molsysmt.MolSys")


def test_reordered_native_fragment_exports_the_requested_rdkit_axis():
    source = Chem.CombineMols(
        Chem.AddHs(Chem.MolFromSmiles("C")), Chem.AddHs(Chem.MolFromSmiles("O"))
    )
    native = msm.convert(source, to_form="molsysmt.MolSys")
    rd = msm.convert(native, to_form="rdkit.Mol", selection=[7, 5, 6])
    assert [atom.GetProp("_MolSysMTAtomID") for atom in rd.GetAtoms()] == [
        "7",
        "5",
        "6",
    ]
    assert [atom.GetSymbol() for atom in rd.GetAtoms()] == ["H", "O", "H"]
    assert rd.GetBondBetweenAtoms(0, 1) and rd.GetBondBetweenAtoms(1, 2)
    with pytest.raises(msm.ArgumentError, match="unique"):
        msm.convert(native, to_form="rdkit.Mol", selection=[7, 5, 7])


@pytest.mark.parametrize("value", ["bad", float("nan")])
def test_invalid_native_charge_cannot_switch_to_external_properties(value):
    from molsysmt._private.smonitor import StructuralInconsistencyError

    source = Chem.MolFromSmiles("CO")
    for atom in source.GetAtoms():
        atom.SetDoubleProp("PartialCharge", 0.0)
    atom = source.GetAtomWithIdx(0)
    if isinstance(value, str):
        atom.SetProp("_MolSysMTPartialCharge", value)
    else:
        atom.SetDoubleProp("_MolSysMTPartialCharge", value)
    with pytest.raises(StructuralInconsistencyError, match="_MolSysMTPartialCharge"):
        msm.convert(source, to_form="molsysmt.MolSys")


def test_composed_sdf_write_checks_loss_before_opening_path(tmp_path):
    mol = Chem.AddHs(Chem.MolFromSmiles("[CH2:7]=O"))
    pose = Chem.Conformer(mol.GetNumAtoms())
    for i in range(mol.GetNumAtoms()):
        pose.SetAtomPosition(i, (float(i), 0.25 * i, -0.5))
    mol.AddConformer(pose)
    destination = tmp_path / "selected.sdf"
    destination.write_bytes(b"existing data")
    report = msm.get_conversion_report(mol, to_form=destination)
    assert any(issue.attribute == "atom_map" for issue in report.issues)
    with pytest.raises(msm.NotCompatibleConversionError, match="atom_map"):
        msm.convert(mol, to_form=destination, strict=True)
    assert destination.read_bytes() == b"existing data"

    written, actual = msm.convert(
        mol, to_form=destination, ctfile_version="V3000", return_report=True
    )
    assert actual == report
    assert str(written) == str(destination)
    assert "V3000" in destination.read_text()
    restored = Chem.SDMolSupplier(str(destination), removeHs=False)[0]
    assert restored.GetNumAtoms() == mol.GetNumAtoms()
    assert restored.GetAtomWithIdx(0).GetAtomMapNum() == 0
    assert mol.GetAtomWithIdx(0).GetAtomMapNum() == 7
    np.testing.assert_allclose(
        restored.GetConformer().GetPositions(), mol.GetConformer().GetPositions()
    )


def test_builder_audits_only_assigned_charges_on_selected_rdkit_atoms():
    mol = Chem.AddHs(Chem.MolFromSmiles("O"))
    mol.GetAtomWithIdx(0).SetDoubleProp("_MolSysMTPartialCharge", -0.8)
    for atom in mol.GetAtoms():
        atom.SetDoubleProp("PartialCharge", 9.0)
    for indices, expected in [([1, 2], []), ([0, 2], ["partial_charge"])]:
        report = msm.get_conversion_report(
            mol, to_form="molsysmt.MolSysBuilder", selection=indices
        )
        assert [issue.attribute for issue in report.issues] == expected
