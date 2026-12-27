"""Check graph metadata when the atom and structure axes change."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import NotCompatibleConversionError

Chem = pytest.importorskip("rdkit.Chem")


def test_permutation_keeps_typed_labels_and_selected_conformer_properties(tmp_path):
    source = Chem.MolFromSmiles("F/C=C/[C@H](Cl)[NH3+]")
    source.SetProp("_Name", "selected compound")
    source.SetIntProp("batch", 123)
    source.SetProp("label", "001")
    source.SetBoolProp("reviewed", True)
    source.SetDoubleProp("value", 0.25)
    for cid in (41, 72):
        c = Chem.Conformer(source.GetNumAtoms())
        c.SetId(cid)
        c.SetProp("measurement", f"m{cid}")
        c.SetPositions(
            np.arange(source.GetNumAtoms() * 3, dtype=float).reshape(-1, 3) + cid
        )
        source.AddConformer(c, assignId=False)
    order = list(reversed(range(source.GetNumAtoms())))
    before = source.ToBinary(Chem.PropertyPickleOptions.AllProps)
    result = msm.convert(
        source, to_form="rdkit.Mol", selection=order, structure_indices=[1, 0, 1]
    )
    assert result.GetProp("_Name") == "selected compound"
    assert result.GetIntProp("batch") == 123
    assert result.GetProp("label") == "001"
    assert result.GetBoolProp("reviewed") is True
    assert result.GetDoubleProp("value") == 0.25
    assert Chem.MolToSmiles(result) == Chem.MolToSmiles(Chem.Mol(source))
    for c, cid in zip(result.GetConformers(), [72, 41, 72], strict=True):
        assert c.GetId() == cid and c.GetProp("measurement") == f"m{cid}"
        np.testing.assert_array_equal(
            c.GetPositions(), source.GetConformer(cid).GetPositions()[order]
        )
    out = tmp_path / "ordered.smi"
    msm.convert(source, to_form=out, selection=order)
    assert out.read_text().strip().endswith("selected compound")
    assert source.ToBinary(Chem.PropertyPickleOptions.AllProps) == before


@pytest.mark.parametrize(
    "case", ["partial", "nonfinite", "implicit", "cut", "native_gap"]
)
def test_openff_preflight_checks_charges_after_graph_projection(case):
    pytest.importorskip("openff.toolkit")
    source = Chem.MolFromSmiles("O")
    if case != "implicit":
        source = Chem.AddHs(source)
    for i, atom in enumerate(source.GetAtoms()):
        if case == "native_gap" and not i:
            atom.SetDoubleProp("_MolSysMTPartialCharge", -0.8)
        if not i or case != "partial":
            atom.SetDoubleProp("PartialCharge", np.inf if case == "nonfinite" else -0.1)
    options = dict(to_form="openff.Molecule", selection=[0] if case == "cut" else "all")
    report = msm.get_conversion_report(source, **options)
    assert report.outcome == "rejected"
    assert [(i.attribute, i.scope) for i in report.issues] == [
        ("partial_charge", "molecular_mechanics")
    ]
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(source, **options)


def test_openff_to_rdkit_reports_metadata_loss_and_preserves_simple_values():
    source = pytest.importorskip("openff.toolkit").Molecule.from_smiles("CC")
    source.properties.update(batch=123, study={"sample": 2})
    source.atoms[0].metadata["label"] = "left"
    positions = list(reversed(range(source.n_atoms)))
    for selection in ("all", positions):
        rd, report = msm.convert(
            source, to_form="rdkit.Mol", selection=selection, return_report=True
        )
        assert {i.attribute for i in report.issues} == {
            "atom_metadata",
            "molecule_properties",
        }
        assert rd.GetIntProp("batch") == 123
        with pytest.raises(NotCompatibleConversionError):
            msm.convert(source, to_form="rdkit.Mol", selection=selection, strict=True)
