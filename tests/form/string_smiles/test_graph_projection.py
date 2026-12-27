"""Verify the represented atoms, labels and annotations on SMILES routes."""

import re

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    NotCompatibleConversionError,
    NotImplementedMethodError,
)

Chem = pytest.importorskip("rdkit.Chem")
RD, FF, NATIVE = "rdkit.Mol", "openff.Molecule", "molsysmt.MolSys"
TEXT = "string:smiles"


def _source(tmp_path, text, file):
    if not file:
        return "smiles:" + text
    path = tmp_path / "test.smi"
    path.write_text("# a comment\n\n" + text + " molecule one\n", encoding="utf-8")
    return str(path)


@pytest.mark.parametrize("file", [False, True])
def test_explicit_hydrogen_indices_and_labels(tmp_path, file):
    source = _source(tmp_path, "[H:2][O:3][H:1]", file)
    rd = msm.convert(source, to_form=RD)
    assert [a.GetAtomicNum() for a in rd.GetAtoms()] == [1, 8, 1]
    assert [a.GetAtomMapNum() for a in rd.GetAtoms()] == [2, 3, 1]
    assert msm.get(source, n_atoms=True) == 3
    assert msm.get(source, n_bonds=True) == 2
    native, report = msm.convert(source, to_form=NATIVE, return_report=True)
    assert native.topology.atoms.atom_type.tolist() == ["H", "O", "H"]
    assert {i.attribute for i in report.issues} == (
        {"atom_map", "record_name"} if file else {"atom_map"}
    )
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(source, to_form=NATIVE, strict=True)


@pytest.mark.parametrize("file", [False, True])
def test_query_isotopes_and_stereo_on_the_original_atom_axis(tmp_path, file):
    source = _source(tmp_path, "[13CH3][C@H](F)/C=C/Cl", file)
    native = msm.convert(source, to_form=NATIVE)
    assert msm.has_attribute(source, "isotope")
    assert not msm.has_attribute(_source(tmp_path, "CC", False), "isotope")
    assert msm.get(source, isotope=True)[0] == 13
    for element, fields in (
        (
            "atom",
            (
                "atom_stereochemistry",
                "n_explicit_hydrogens",
                "atom_is_aromatic",
                "n_implicit_hydrogens",
                "allows_implicit_hydrogens",
                "n_unpaired_electrons",
            ),
        ),
        (
            "bond",
            (
                "bond_stereochemistry",
                "bond_stereo_atom_indices",
                "bond_is_aromatic",
                "bond_is_conjugated",
            ),
        ),
    ):
        for field in fields:
            expected = msm.get(native, element=element, **{field: True})
            actual = msm.get(source, element=element, **{field: True})
            assert expected is not None
            np.testing.assert_equal(actual, expected)


@pytest.mark.parametrize("target", [TEXT, RD, FF, "file:smi"])
@pytest.mark.parametrize("axis", ["selection", "atom_indices"])
def test_convert_applies_atom_projection_once(tmp_path, axis, target):
    if target == FF:
        pytest.importorskip("openff.toolkit")
    name = tmp_path / "fragment.smi"
    result = msm.convert(
        "smiles:CCO", to_form=name if target == "file:smi" else target, **{axis: [2]}
    )
    if target == FF:
        assert sorted(a.atomic_number for a in result.atoms) == [1, 1, 8]
    elif target == RD:
        assert [a.GetSymbol() for a in result.GetAtoms()] == ["O"]
    elif target == TEXT:
        assert result == "smiles:O"
    else:
        assert name.read_text().strip() == "O"


def test_file_projection_preserves_records_and_uses_global_indices(tmp_path):
    path = tmp_path / "source.smi"
    path.write_text("# test\n[13CH3:4]O one\n[Cl-].[Na+] two\nC\n", encoding="utf-8")
    result, report = msm.convert(
        path, to_form=TEXT, selection=[2, 3], return_report=True
    )
    assert result == "smiles:[Cl-].[Na+]"
    assert [i.attribute for i in report.issues] == ["record_name"]
    assert msm.convert(path, to_form=TEXT, selection=[4, 1]) == ["smiles:O", "smiles:C"]
    assert msm.convert(path, to_form=TEXT, selection=[4], strict=True) == "smiles:C"
    assert not msm.get_conversion_report(path, to_form=NATIVE, selection=[4]).issues
    copy = tmp_path / "copy.smi"
    assert (
        msm.get_conversion_report(path, to_form=copy, selection=[2]).outcome
        == "rejected"
    )
    with pytest.raises(NotImplementedMethodError):
        msm.convert(path, to_form=copy, selection=[2])
    assert not copy.exists()


@pytest.mark.parametrize("file", [False, True])
def test_smiles_has_no_structure_axis(tmp_path, file):
    source = _source(tmp_path, "CC", file)
    report = msm.get_conversion_report(source, to_form=RD, structure_indices=[0])
    assert report.outcome == "rejected"
    assert [i.attribute for i in report.issues] == ["structure_indices"]
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(source, to_form=RD, structure_indices=[0])


@pytest.mark.parametrize("text", ["[13CH3]O", "[2H]O[H]"])
def test_openff_cannot_silently_erase_selected_isotopes(text):
    pytest.importorskip("openff.toolkit")
    source = "smiles:" + text
    for selection in ("all", [0]):
        report = msm.get_conversion_report(source, to_form=FF, selection=selection)
        assert report.outcome == "rejected"
        assert [i.attribute for i in report.issues] == ["isotope"]
        with pytest.raises(NotCompatibleConversionError):
            msm.convert(source, to_form=FF, selection=selection)
    output, report = msm.convert(source, to_form=FF, selection=[1], return_report=True)
    assert [i.attribute for i in report.issues] == ["n_atoms"]
    assert sorted(a.atomic_number for a in output.atoms) == [1, 1, 8]


@pytest.mark.parametrize("capture", [True, False])
def test_recorda_reopens_isotope_refusal(tmp_path, capture):
    pytest.importorskip("openff.toolkit")
    recorda = pytest.importorskip("recorda")
    path = tmp_path / "journal.jsonl"
    policy = recorda.CapturePolicy(profiles=["molecular_conversion"], outputs=capture)
    with recorda.session("smiles", path=path, capture_policy=policy):
        with pytest.raises(NotCompatibleConversionError) as err:
            msm.convert("smiles:[13CH3]O", to_form=FF, return_recorda=True)
    oid = re.search(r"operation_id=([0-9a-f-]+)", str(err.value.__notes__))[1]
    journal = recorda.inspect_operation(path, oid)
    assert journal.status == "failed"
    (op,) = journal.operations
    expected = dict(
        source=TEXT,
        target=FF,
        reason="unsupported_isotope",
        fields=["isotope"],
        scope="chemical_state",
    )
    assert op["outputs"] == ({"rejection": expected} if capture else {})


@pytest.mark.parametrize("file", [True, False])
def test_parse_once_per_record_and_operation_without_aliasing(
    tmp_path, monkeypatch, file
):
    from molsysmt.form import _smiles

    item = _source(tmp_path, "[13CH3:4]O", file)
    calls = []
    parse = Chem.MolFromSmiles
    reads = []
    read = _smiles._read_records

    def count(*args, **kwargs):
        calls.append(args[0])
        return parse(*args, **kwargs)

    def read_file(path):
        reads.append(path)
        return read(path)

    monkeypatch.setattr(Chem, "MolFromSmiles", count)
    monkeypatch.setattr(_smiles, "_read_records", read_file)
    selected, report = msm.convert(
        item, to_form=NATIVE, selection=[0], return_report=True
    )
    assert selected.topology.atoms.isotope.tolist() == [13]
    assert "atom_map" in {i.attribute for i in report.issues}
    assert calls == ["[13CH3:4]O"]
    assert len(reads) == int(file)
    first, second = msm.convert(item, to_form=[RD, RD])
    assert calls == ["[13CH3:4]O"] * 2
    first.GetAtomWithIdx(0).SetIsotope(0)
    assert second.GetAtomWithIdx(0).GetIsotope() == 13
    if file:
        item = _source(tmp_path, "[2H]O[H]", file)
        assert msm.get(item, isotope=True, n_atoms=True) == [[2, None, None], 3]
        assert calls[-1] == "[2H]O[H]"
        assert len(reads) == 3


def test_legacy_positional_arguments_retain_full_records(tmp_path):
    from molsysmt.form.file_smi.to_string_smiles import to_string_smiles as read
    from molsysmt.form.string_smiles.to_file_smi import to_file_smi
    from molsysmt.form.string_smiles.to_string_smiles import to_string_smiles

    item = "smiles:CCO"
    dest = str(tmp_path / "written.smi")
    assert to_string_smiles(item, True) == item
    assert to_file_smi(item, dest, "sample", True) == dest
    assert read(dest, True) == item
    pytest.importorskip("openff.toolkit")
    from molsysmt.form.string_smiles.to_openff_Molecule import to_openff_Molecule

    assert to_openff_Molecule(item, True).n_atoms == 9


@pytest.mark.parametrize("file", [True, False])
@pytest.mark.parametrize(
    "text,expected,removed",
    [
        ("[H]OC", "CO", 1),
        ("[H]O[H]", "O", 2),
        ("[2H]OC", "[2H]OC", 0),
        ("[H:8]OC", "[H:8]OC", 0),
        ("[Na+].[H-]", "[H-].[Na+]", 0),
        ("[H][H]", "[H][H]", 0),
        ("[H-][Li+]", "[H-][Li+]", 0),
        # F can replace the H stereo reference in the alkene. In the oxime
        # example the explicit H is itself the stereo reference.
        ("[H]/C(F)=C(/Cl)Br", r"F/C=C(\Cl)Br", 1),
        (r"[H]/C(F)=C(\Cl)Br", "F/C=C(/Cl)Br", 1),
        ("[H]/C=N/O", "[H]/C=N/O", 0),
        ("[H][C@@](C)(F)Cl", "C[C@H](F)Cl", 1),
    ],
)
def test_explicit_hydrogen_policy(tmp_path, file, text, expected, removed):
    item = _source(tmp_path, text, file)
    original = msm.convert(item, to_form=RD)
    before = original.ToBinary(Chem.PropertyPickleOptions.AllProps)
    reduced, report = msm.convert(item, to_form=RD, remove_hs=True, return_report=True)
    assert original.GetNumAtoms() - reduced.GetNumAtoms() == removed
    options = Chem.SmilesParserParams()
    options.removeHs = False
    assert Chem.MolToSmiles(reduced) == Chem.MolToSmiles(
        Chem.MolFromSmiles(expected, options)
    )
    assert report.is_lossy == bool(removed)
    assert original.ToBinary(Chem.PropertyPickleOptions.AllProps) == before
    if removed:
        assert [i.attribute for i in report.issues] == ["n_atoms"]
        with pytest.raises(NotCompatibleConversionError):
            msm.convert(item, to_form=RD, remove_hs=True, strict=True)
    assert msm.convert(item, to_form=RD).GetNumAtoms() == original.GetNumAtoms()


def test_remove_hs_after_selection_and_recorda_replay(tmp_path, monkeypatch):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = "smiles:[H]OC"
    selected, view = msm.convert(
        source, to_form=RD, remove_hs=True, selection=[0, 1], return_recorda=True
    )
    assert [a.GetSymbol() for a in selected.GetAtoms()] == ["O"]
    facts = view.operations[0]["outputs"]["conversion_path"][-1]["smiles_input"]
    assert facts["n_selected_atoms"] == 2 and facts["n_atoms"] == 1
    assert facts["n_removed_hydrogens"] == 1 and facts["remove_hs"] is True
    assert facts["hydrogen_method"] == "rdkit.Chem.RemoveHs"
    with pytest.raises(msm.ArgumentError, match="remove_hs"):
        msm.convert(source, to_form=RD, remove_hs="yes")


@pytest.mark.parametrize("file", [False, True])
def test_aromaticity_radicals_and_isotopes_are_real_graph_fields(tmp_path, file):
    source = _source(tmp_path, "[13CH3].c1ccccc1", file)
    assert msm.get(source, atom_is_aromatic=True) == [False] + [True] * 6
    assert msm.get(source, n_unpaired_electrons=True) == [1] + [0] * 6
    assert all(msm.get(source, element="bond", bond_is_aromatic=True))
    assert all(msm.get(source, element="bond", bond_is_conjugated=True))
    assert msm.get(source, isotope=True, selection=[1, 0, 1]) == [None, 13, None]


def test_smiles_file_name_does_not_request_an_isotope(tmp_path):
    path = tmp_path / "sample.smi"
    path.write_text("CO reference [13CH3:4]\n", encoding="utf-8")
    assert not msm.has_attribute(path, "isotope")
    report = msm.get_conversion_report(path, to_form=NATIVE)
    assert [issue.attribute for issue in report.issues] == ["record_name"]
