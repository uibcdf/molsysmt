"""Check graph stereo, per-atom properties and conformers on both routes."""

import numpy as np
import pytest

import molsysmt as msm

Chem = pytest.importorskip("rdkit.Chem")
Molecule = pytest.importorskip("openff.toolkit").Molecule
unit = pytest.importorskip("openff.units").unit


def _source(smiles):
    molecule = Molecule.from_smiles(smiles)
    for i, atom in enumerate(molecule.atoms):
        atom.name = f"E{i}"
    molecule.partial_charges = (
        np.linspace(-0.1, 0.2, molecule.n_atoms) * unit.elementary_charge
    )
    for offset in (0.0, 5.0, 20.0):
        coordinates = (
            np.arange(molecule.n_atoms * 3, dtype=float).reshape(-1, 3) / 10 + offset
        )
        molecule.add_conformer(coordinates * unit.angstrom)
    return molecule


@pytest.mark.parametrize(
    "smiles", ["F/C=C/[C@H](Cl)[NH3+]", "F/C=C\\Cl", "Br/C(F)=C(Cl)/I", "c1ccncc1"]
)
@pytest.mark.parametrize("native", [False, True])
def test_openff_roundtrip_preserves_chemistry_and_order(smiles, native):
    source = _source(smiles)
    intermediate = msm.convert(source, to_form="molsysmt.MolSys") if native else source
    rd = msm.convert(intermediate, to_form="rdkit.Mol")
    before = rd.ToBinary(Chem.PropertyPickleOptions.AllProps)
    order = list(reversed(range(source.n_atoms)))
    rows = [2, 0, 2]
    output = msm.convert(
        rd, to_form="openff.Molecule", selection=order, structure_indices=rows
    )
    assert output.n_atoms == source.n_atoms
    assert output.to_smiles() == source.to_smiles()
    assert [a.name for a in output.atoms] == [source.atoms[i].name for i in order]
    assert [a.stereochemistry for a in output.atoms] == [
        source.atoms[i].stereochemistry for i in order
    ]
    assert sorted(
        b.stereochemistry for b in output.bonds if b.stereochemistry
    ) == sorted(b.stereochemistry for b in source.bonds if b.stereochemistry)
    np.testing.assert_allclose(
        output.partial_charges.m_as("elementary_charge"),
        source.partial_charges.m_as("elementary_charge")[order],
    )
    for actual, i in zip(output.conformers, rows, strict=True):
        np.testing.assert_allclose(
            actual.m_as("angstrom"),
            source.conformers[i].m_as("angstrom")[order],
            atol=1e-12,
        )
    assert rd.ToBinary(Chem.PropertyPickleOptions.AllProps) == before


def test_ordered_selection_of_complete_component():
    source = Chem.CombineMols(
        Chem.AddHs(Chem.MolFromSmiles("O")), Chem.AddHs(Chem.MolFromSmiles("C"))
    )
    result = msm.convert(source, to_form="openff.Molecule", selection=[2, 0, 1])
    assert [atom.atomic_number for atom in result.atoms] == [1, 8, 1]
    with pytest.raises(msm.ArgumentError, match="unique"):
        msm.convert(source, to_form="openff.Molecule", selection=[0, 0, 1])


def test_incomplete_charge_series_never_becomes_an_implied_zero():
    rd = Chem.AddHs(Chem.MolFromSmiles("O"))
    rd.GetAtomWithIdx(2).SetDoubleProp("PartialCharge", 0.25)
    with pytest.raises(msm.NotCompatibleConversionError, match="complete finite"):
        msm.convert(rd, to_form="openff.Molecule")


def test_recorded_charge_source_and_conformer_count(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = _source("F/C=C/Cl")
    native = msm.convert(source, to_form="molsysmt.MolSys")
    for obj, prop in [(source, "PartialCharge"), (native, "_MolSysMTPartialCharge")]:
        rd = msm.convert(obj, to_form="rdkit.Mol")
        result, view = msm.convert(
            rd, to_form="openff.Molecule", structure_indices=[1], return_recorda=True
        )
        leg = view.operations[0]["outputs"]["conversion_path"][-1]
        facts = leg["openff_molecule"]
        assert facts["n_conformers"] == result.n_conformers == 1
        assert facts["partial_charge_source"] == prop
        assert facts["n_added_hydrogens"] == 0
        assert recorda.inspect_operation(view.journal_path, view.operation_id) == view


def test_charged_implicit_hydrogens_are_not_filled_with_zero():
    rd = Chem.MolFromSmiles("CO")
    for atom in rd.GetAtoms():
        atom.SetDoubleProp("PartialCharge", 0.0)
    with pytest.raises(msm.NotCompatibleConversionError, match="hydrogen expansion"):
        msm.convert(rd, to_form="openff.Molecule")
    assert rd.GetNumAtoms() == 2


def test_direct_openff_bridge_rejects_only_selected_isotopes():
    isotope = Chem.AddHs(Chem.MolFromSmiles("[13CH4]"))
    water = Chem.AddHs(Chem.MolFromSmiles("O"))
    rd = Chem.CombineMols(isotope, water)
    before = rd.ToBinary(Chem.PropertyPickleOptions.AllProps)
    report = msm.get_conversion_report(rd, to_form="openff.Molecule")
    assert report.outcome == "rejected"
    assert [issue.attribute for issue in report.issues] == ["isotope"]
    with pytest.raises(msm.NotCompatibleConversionError, match="explicit isotopes"):
        msm.convert(rd, to_form="openff.Molecule")
    selected = [7, 5, 6]
    output, report = msm.convert(
        rd,
        to_form="openff.Molecule",
        selection=selected,
        return_report=True,
        strict=True,
    )
    assert not report.issues and not report.is_exhaustive
    assert [atom.atomic_number for atom in output.atoms] == [1, 8, 1]
    assert rd.GetAtomWithIdx(0).GetIsotope() == 13
    assert rd.ToBinary(Chem.PropertyPickleOptions.AllProps) == before


def test_openff_bridge_reports_hydrogen_expansion_and_nonpositional_conformer_ids(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    rd = Chem.MolFromSmiles("CO")
    conformer = Chem.Conformer(rd.GetNumAtoms())
    conformer.SetId(52)
    rd.AddConformer(conformer, assignId=False)
    (output, report), view = msm.convert(
        rd,
        to_form="openff.Molecule",
        structure_indices=[0, 0],
        return_report=True,
        return_recorda=True,
    )
    assert {issue.attribute for issue in report.issues} == {"n_atoms", "structure_id"}
    assert output.n_atoms == 6 and output.n_conformers == 2
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["openff_molecule"]["source_conformer_ids"] == [52, 52]
    assert leg["openff_molecule"]["n_added_hydrogens"] == 4
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view


@pytest.mark.parametrize("source_form", ["openff.Molecule", "rdkit.Mol"])
def test_smiles_projection_selects_graph_and_reports_lost_observations(
    source_form, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = _source("[CH2:7]=[O:12]")
    source.bonds[0].fractional_bond_order = 1.82
    if source_form == "rdkit.Mol":
        source = msm.convert(source, to_form=source_form)
        before = source.ToBinary(Chem.PropertyPickleOptions.AllProps)

    selection = [3, 2]
    (text, report), view = msm.convert(
        source,
        to_form="string:smiles",
        selection=selection,
        return_report=True,
        return_recorda=True,
    )
    assert text == "smiles:[H].[H]"
    assert {issue.attribute for issue in report.issues} == {
        "partial_charge",
        "atom_name",
        "coordinates",
    }
    assert "structures" in report.audited_scopes
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["smiles_projection"]["n_atoms"] == 2
    assert leg["smiles_projection"]["n_source_conformers"] == 3
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view

    full, report = msm.convert(source, to_form="string:smiles", return_report=True)
    assert "fractional_bond_order" in {issue.attribute for issue in report.issues}
    assert (":7" in full and ":12" in full) == (source_form == "rdkit.Mol")
    assert ("atom_map" in {issue.attribute for issue in report.issues}) == (
        source_form == "openff.Molecule"
    )
    _, graph_report = msm.convert(
        source,
        to_form="string:smiles",
        selection=selection,
        structure_indices=[],
        return_report=True,
    )
    assert "coordinates" not in {issue.attribute for issue in graph_report.issues}
    if source_form == "rdkit.Mol":
        filename = tmp_path / "subset.smi"
        with pytest.raises(msm.NotCompatibleConversionError, match="partial_charge"):
            msm.convert(source, to_form=filename, selection=selection, strict=True)
        assert not filename.exists()
        msm.convert(source, to_form=filename, selection=selection)
        assert filename.read_text().split()[0] == "[H].[H]"
        assert source.ToBinary(Chem.PropertyPickleOptions.AllProps) == before


def test_legacy_positional_skip_preserves_full_molecule():
    from molsysmt.form.rdkit_Mol.to_openff_Molecule import to_openff_Molecule

    source = _source("F/C=C/Cl")
    result = to_openff_Molecule(source.to_rdkit(), True)
    assert result.to_smiles() == source.to_smiles()
    assert result.n_conformers == source.n_conformers == 3
    assert [atom.name for atom in result.atoms] == [atom.name for atom in source.atoms]


@pytest.mark.parametrize(
    "smiles", ["F/C=C/[C@H](Cl)[NH3+]", "Br/C(F)=C(Cl)/I", "c1ccncc1"]
)
def test_rdkit_delivery_follows_permuted_atoms_and_explicit_fractional_order(smiles):
    source = _source(smiles)
    source = source.remap({i: source.n_atoms - 1 - i for i in range(source.n_atoms)})
    bond = next(b for b in source.bonds if b.bond_order == 2)
    fractional = 1.43 if bond.is_aromatic else 1.82
    bond.fractional_bond_order = fractional
    order = list(range(1, source.n_atoms, 2)) + list(range(0, source.n_atoms, 2))
    pair = sorted([order.index(bond.atom1_index), order.index(bond.atom2_index)])
    native = msm.convert(source, to_form="molsysmt.MolSys")
    for obj in (source, native):
        rd = msm.convert(
            obj, to_form="rdkit.Mol", selection=order, structure_indices=[2, 0, 2]
        )
        assert all(a.GetNoImplicit() for a in rd.GetAtoms())
        assert sum(b.HasProp("fractional_bond_order") for b in rd.GetBonds()) == 1
        delivered = rd.GetBondBetweenAtoms(*pair)
        assert delivered.GetDoubleProp("fractional_bond_order") == fractional
        assert delivered.GetBondTypeAsDouble() == (1.5 if bond.is_aromatic else 2)
        pairs, fractions = msm.get(
            rd, element="bond", bonded_atom_pairs=True, fractional_bond_order=True
        )
        assert fractions[pairs.index(pair)] == fractional
        back = msm.convert(rd, to_form="openff.Molecule")
        assert back.to_smiles() == source.to_smiles()
        assert [a.name for a in back.atoms] == [source.atom(i).name for i in order]
        assert back.get_bond_between(*pair).fractional_bond_order == fractional
        np.testing.assert_allclose(
            back.partial_charges.m, source.partial_charges.m[order]
        )
        for actual, i in zip(back.conformers, [2, 0, 2], strict=True):
            np.testing.assert_allclose(
                actual.m_as("angstrom"),
                source.conformers[i].m_as("angstrom")[order],
                atol=1e-12,
            )


def test_partial_maps_follow_selected_atoms_without_molecule_text(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = _source("[CH2:7]=[O:12]")
    source.bonds[0].fractional_bond_order = 1.82
    rd, view = msm.convert(
        source, to_form="rdkit.Mol", selection=[3, 1, 0, 2], return_recorda=True
    )
    assert [a.GetAtomMapNum() for a in rd.GetAtoms()] == [0, 12, 7, 0]
    assert not rd.HasProp("atom_map")
    assert source.properties["atom_map"] == {0: 7, 1: 12}
    back = msm.convert(rd, to_form="openff.Molecule")
    assert back.properties["atom_map"] == {1: 12, 2: 7}
    assert back.get_bond_between(1, 2).fractional_bond_order == 1.82
    for indices, lost in [([0, 3], False), ([1, 3], True)]:
        report = msm.get_conversion_report(
            rd, to_form="molsysmt.MolSys", selection=indices
        )
        assert any(issue.attribute == "atom_map" for issue in report.issues) == lost
    facts = view.operations[0]["outputs"]["conversion_path"][-1]["rdkit_molecule"]
    assert facts["n_mapped_atoms"] == 2
    assert facts["n_assigned_charges"] == 4
    assert facts["n_fractional_bond_orders"] == 1
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view


@pytest.mark.parametrize(
    "field", ["atom_map", "formal_charge", "partial_charge", "fractional_bond_order"]
)
def test_invalid_openff_annotations_never_cross_the_direct_bridge(field):
    from molsysmt._private.smonitor import StructuralInconsistencyError

    source = _source("C=O")
    if field == "atom_map":
        source.properties["atom_map"] = "{0: 4}"
    elif field == "formal_charge":
        source.atom(0).formal_charge = 0.5 * unit.elementary_charge
    elif field == "partial_charge":
        source.partial_charges.m[0] = np.nan
    else:
        source.bonds[0].fractional_bond_order = float("nan")
    with pytest.raises(StructuralInconsistencyError):
        msm.convert(source, to_form="rdkit.Mol")


def test_sparse_native_charges_survive_rdkit_without_switching_models(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    from openff.toolkit import Topology

    ion = Molecule.from_smiles("[NH4+]")
    carbonyl = Molecule.from_smiles("C=O")
    carbonyl.partial_charges = (
        np.array([0.0, -0.4, 0.15, 0.25]) * unit.elementary_charge
    )
    source = Topology.from_molecules([ion, carbonyl])
    rd = msm.convert(source, to_form="rdkit.Mol")
    assert msm.has_attribute(rd, "partial_charge")
    expected = [np.nan] * 5 + [0.0, -0.4, 0.15, 0.25]
    for atom in rd.GetAtoms():
        atom.SetDoubleProp("PartialCharge", 9.0)
    result = msm.get(rd, element="atom", partial_charge=True)
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(result, to_unit="elementary_charge"), expected
    )
    native, view = msm.convert(rd, to_form="molsysmt.MolSys", return_recorda=True)
    np.testing.assert_allclose(
        msm.get(native, element="atom", partial_charge=True), expected
    )
    facts = view.operations[0]["outputs"]["conversion_path"][-1][
        "rdkit_partial_charges"
    ]
    assert (facts["property_name"], facts["n_assigned"], facts["n_missing"]) == (
        "_MolSysMTPartialCharge",
        4,
        5,
    )
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    with pytest.raises(msm.NotCompatibleConversionError, match="complete finite"):
        msm.convert(rd, to_form="openff.Molecule")
    ammonium = list(range(5))
    assert (
        msm.convert(rd, to_form="openff.Molecule", selection=ammonium).partial_charges
        is None
    )
    assert (
        msm.convert(
            rd, to_form="molsysmt.MolSys", selection=ammonium
        ).molecular_mechanics.partial_charge
        is None
    )
    selected = msm.convert(rd, to_form="openff.Molecule", selection=[8, 7, 6, 5])
    np.testing.assert_allclose(selected.partial_charges.m, [0.25, 0.15, -0.4, 0.0])
    assert rd.GetAtomWithIdx(0).GetDoubleProp("PartialCharge") == 9.0


def test_topology_route_reports_losses_on_the_intermediate_molsys(tmp_path):
    source = _source("[CH2:7]=[O:12]")
    for atom in source.atoms:
        atom.metadata.update(residue_name="LIG", residue_number=42, chain_id="C")
    topology = source.to_topology()
    topology.box_vectors = np.eye(3) * 2 * unit.nanometer
    rd, report = msm.convert(topology, to_form="rdkit.Mol", return_report=True)
    assert {issue.attribute for issue in report.issues} >= {
        "atom_map",
        "group",
        "chain_id",
        "coordinates",
        "box",
    }
    assert rd.GetNumConformers() == 1
    assert all(atom.GetAtomMapNum() == 0 for atom in rd.GetAtoms())
    direct, report = msm.convert(source, to_form="rdkit.Mol", return_report=True)
    assert not report.is_lossy
    assert direct.GetNumConformers() == 3
    assert direct.GetAtomWithIdx(0).GetAtomMapNum() == 7
    _, report = msm.convert(
        topology, to_form=tmp_path / "source.h5msm", return_report=True
    )
    assert {i.attribute for i in report.issues} == {"atom_map", "coordinates"}


def test_preflight_follows_registered_route_without_running_it(monkeypatch):
    from molsysmt.form import _dict_modules

    source = _source("[CH2:7]=[O:12]")
    routes = _dict_modules["openff.Molecule"]._convert_to
    monkeypatch.setitem(routes, "rdkit.Mol", "unloaded_direct_adapter")
    assert not msm.get_conversion_report(source, to_form="rdkit.Mol").is_lossy

    monkeypatch.delitem(routes, "rdkit.Mol")
    rd, report = msm.convert(source, to_form="rdkit.Mol", return_report=True)
    assert rd.GetNumConformers() == 3
    assert all(atom.GetAtomMapNum() == 0 for atom in rd.GetAtoms())
    assert [issue.attribute for issue in report.issues] == ["atom_map"]
    assert not report.is_exhaustive

    monkeypatch.setitem(routes, "molsysmt.MolSys", "unloaded_native_adapter")
    assert msm.get_conversion_report(source, to_form="rdkit.Mol") == report
    with pytest.raises(msm.NotCompatibleConversionError, match="atom_map"):
        msm.convert(source, to_form="rdkit.Mol", strict=True)

    with monkeypatch.context() as patch:
        patch.delitem(_dict_modules["molsysmt.MolSys"]._convert_to, "rdkit.Mol")
        missing_writer = msm.get_conversion_report(source, to_form="rdkit.Mol")
        assert not any(i.attribute == "atom_map" for i in missing_writer.issues)

    monkeypatch.delitem(routes, "molsysmt.MolSys")
    unavailable = msm.get_conversion_report(source, to_form="rdkit.Mol")
    assert not any(issue.attribute == "atom_map" for issue in unavailable.issues)
    with pytest.raises(msm.NotImplementedConversionError):
        msm.convert(source, to_form="rdkit.Mol")


def test_builder_reports_losses_at_both_steps():
    source = _source("[CH2:7]=[O:12]").to_topology()
    source.box_vectors = np.eye(3) * 2 * unit.nanometer
    builder, report = msm.convert(
        source, to_form="molsysmt.MolSysBuilder", return_report=True
    )
    assert builder.n_structures == 1
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(builder.structures.coordinates, to_unit="nm")[0],
        source.molecule(0).conformers[0].m_as("nm"),
    )
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(builder.structures.box, to_unit="nm")[0],
        np.eye(3) * 2,
    )
    assert report == msm.get_conversion_report(source, to_form="molsysmt.MolSysBuilder")
    assert {(i.attribute, i.scope) for i in report.issues} == {
        ("atom_map", "source_metadata"),
        ("coordinates", "structures"),
        ("partial_charge", "molecular_mechanics"),
    }
    assert not report.is_exhaustive
    assert not msm.has_attribute(builder, "partial_charge")
    assert source.molecule(0).n_conformers == 3


def test_source_indices_are_consumed_once_and_recorded(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = _source("[CH2:7]=[O:12]")
    source.partial_charges = None
    target = "molsysmt.MolSysBuilder"
    (builder, report), view = msm.convert(
        source,
        to_form=target,
        atom_indices=[2, 3],
        structure_indices=[2, 0],
        return_recorda=True,
        return_report=True,
        strict=True,
    )
    assert report == msm.get_conversion_report(
        source, to_form=target, selection=[2, 3], structure_indices=[2, 0]
    )
    assert not report.is_lossy
    assert builder.topology.atoms["atom_name"].tolist() == ["E2", "E3"]
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(builder.structures.coordinates, to_unit="nm"),
        [source.conformers[row].m_as("nm")[[2, 3]] for row in [2, 0]],
    )
    first, second = view.operations[0]["outputs"]["conversion_path"]
    assert first["target_form"] == second["source_form"] == "molsysmt.MolSys"
    assert first["adapter_indices"] == {
        "atom_indices": [2, 3],
        "structure_indices": [2, 0],
    }
    assert second["adapter_indices"] == {
        "atom_indices": "all",
        "structure_indices": "all",
    }
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    with pytest.raises(msm.NotCompatibleConversionError, match="atom_map"):
        msm.convert(source, to_form=target, atom_indices=[1, 3], strict=True)


@pytest.mark.parametrize("source_form", ["openff.Molecule", "rdkit.Mol"])
def test_topology_dictionary_omits_selected_molecular_conformers(source_form):
    molecule = _source("O")
    if source_form == "rdkit.Mol":
        molecule = msm.convert(molecule, to_form=source_form)
    inventory, report = msm.convert(
        molecule,
        to_form="molsysmt.TopologyDict",
        structure_indices=[1],
        return_report=True,
    )
    assert len(inventory.to_dict()["atoms"]) == 3
    assert {i.attribute for i in report.issues} >= {"coordinates", "partial_charge"}
    assert not report.is_exhaustive
