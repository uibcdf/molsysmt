"""Check SMILES source evidence independently of graph coverage (#805)."""

from collections import Counter

import h5py
import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import StructuralInconsistencyError

Chem = pytest.importorskip("rdkit.Chem")
NATIVE = "molsysmt.MolSys"
IBUPROFEN = "CC(C)Cc1ccc(C(C)C(=O)O)cc1"


def _field(item, **kwargs):
    report = msm.physchem.get_chemical_readiness(item, **kwargs)
    assert report["rule_version"] == 2
    return report["fields"]["covalent_multiplicity"]


@pytest.mark.parametrize(
    "smiles, singles, doubles, aromatic",
    [("CCO", 2, 0, 0), ("C=C", 0, 1, 0), ("c1ccccc1", 0, 0, 6), (IBUPROFEN, 8, 1, 6)],
)
def test_direct_native_multiplicities(smiles, singles, doubles, aromatic):
    model = msm.convert("smiles:" + smiles, to_form=NATIVE)
    fields = msm.physchem.get_chemical_readiness(model)["fields"]
    effective = fields["covalent_multiplicity"]
    assert Counter(
        zip(effective["values"], effective["origin"], effective["basis"])
    ) == Counter(
        {
            (1, "explicit", "smiles_default"): singles,
            (2, "explicit", "smiles_explicit"): doubles,
            ("aromatic", "explicit", "smiles_aromatic"): aromatic,
        }
    )
    assert Counter(
        zip(fields["bond_order"]["values"], fields["bond_order"]["origin"])
    ) == Counter(
        {
            (1, "explicit"): singles,
            (2, "explicit"): doubles,
            (None, "unassessed"): aromatic,
        }
    )
    np.testing.assert_equal(_field("smiles:" + smiles), effective)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("[H]O-C#N", ["smiles_default", "smiles_explicit", "smiles_explicit"]),
        ("F/C=C/F", ["smiles_default", "smiles_explicit", "smiles_default"]),
        ("C1CCCCC-1", ["smiles_default", "smiles_explicit"] + ["smiles_default"] * 4),
        ("C1=CC=CC=C1", ["rdkit_perceived"] * 6),
        ("C~C", ["unassessed"]),
        ("CC |$a;b$|", ["unassessed"]),
        ("N->[Fe]", []),
    ],
)
def test_only_supported_syntax_supplies_evidence(text, expected):
    field = _field("smiles:" + text)
    assert field["basis"].tolist() == expected
    assert field["origin"].tolist() == [
        "explicit"
        if code.startswith("smiles_")
        else "inferred"
        if code == "rdkit_perceived"
        else "unassessed"
        for code in expected
    ]


def test_perception_can_change_integer_order():
    fields = msm.physchem.get_chemical_readiness("smiles:N(=O)(=O)O")["fields"]
    assert Counter(
        zip(fields["bond_order"]["values"], fields["bond_order"]["origin"])
    ) == Counter(
        {
            (1, "inferred"): 1,
            (2, "explicit"): 1,
            (1, "explicit"): 1,
        }
    )
    effective = fields["covalent_multiplicity"]
    assert effective["basis"][effective["origin"] == "inferred"].tolist() == [
        "rdkit_perceived"
    ]


def test_query_must_agree_on_atom_identity_and_endpoints(monkeypatch):
    for wrong in ("CCCN", "CC(C)C"):
        other = Chem.MolFromSmarts(wrong)
        monkeypatch.setattr(Chem, "MolFromSmarts", lambda text, result=other: result)
        field = _field("smiles:CCCC")
        assert field["values"].tolist() == [1, 1, 1]
        assert field["basis"].tolist() == ["unassessed"] * 3
        assert field["origin"].tolist() == ["unassessed"] * 3


def test_arbitrary_rdkit_graph_cannot_claim_input_notation():
    graph = msm.convert("smiles:" + IBUPROFEN, to_form="rdkit.Mol")
    model = msm.convert(graph, to_form=NATIVE)
    field = _field(model)
    assert field["status"] == "present"
    assert field["basis"].tolist() == ["unassessed"] * 15
    assert field["origin"].tolist() == ["unassessed"] * 15
    assert "multiplicity_basis" not in model.chemical_states.get_bonds()


def test_sorted_ring_closure_and_selected_incident_bonds_keep_source_axis():
    original = msm.convert("smiles:c1ccccc1-C=C", to_form=NATIVE)
    report = msm.physchem.get_chemical_readiness(original, selection=[5, 6])
    assert report["bonded_atom_pairs"].tolist() == [[0, 5], [4, 5], [5, 6], [6, 7]]
    field = report["fields"]["covalent_multiplicity"]
    assert field["indices"].tolist() == [1, 5, 6, 7]
    assert field["basis"].tolist() == ["smiles_aromatic"] * 2 + ["smiles_explicit"] * 2
    assert field["values"].tolist() == ["aromatic", "aromatic", 1, 2]
    assert report["fields"]["bond_is_aromatic"]["origin"].tolist() == [
        "explicit",
        "explicit",
        "unassessed",
        "unassessed",
    ]
    projected = msm.convert(
        "smiles:c1ccccc1-C=C", to_form=NATIVE, selection=[7, 0, 5, 6]
    )
    assert _field(projected)["basis"].tolist() == [
        "smiles_aromatic",
        "smiles_explicit",
        "smiles_explicit",
    ]
    np.testing.assert_equal(
        _field(msm.extract(original, selection=[0, 5, 6, 7])), _field(projected)
    )


def test_recorda_retained_counts_span_file_records(tmp_path):
    recorda = pytest.importorskip("recorda")
    path = tmp_path / "source.smi"
    path.write_text("# sample\nC1=CC=CC=C1 first\n\nCC=O second\nC~C third\n")
    with recorda.session("SMILES", path=tmp_path / "record.jsonl"):
        model, view = msm.convert(
            path, selection=[0, 5, 7, 8, 9, 10], to_form=NATIVE, return_recorda=True
        )
    field = _field(model)
    assert field["basis"].tolist() == [
        "rdkit_perceived",
        "smiles_explicit",
        "unassessed",
    ]
    saved = recorda.inspect_operation(view.journal_path, view.operation_id)
    facts = saved.operations[0]["outputs"]["conversion_path"][-1]["smiles_multiplicity"]
    assert facts["source"] == "file:smi"
    assert facts["basis_counts"] == {"rdkit_perceived": 1, "smiles_explicit": 1}
    assert facts["n_retained_bonds"] == 3 and facts["n_unassessed"] == 1


@pytest.mark.parametrize("version", ["0.5", "0.6", "1.0"])
def test_modular_layer_keeps_basis_and_missing_rows(version, tmp_path):
    model = msm.convert("smiles:" + IBUPROFEN + ".C~C.C1=CC=CC=C1", to_form=NATIVE)
    path = tmp_path / "source.h5msm"
    msm.h5msm.write(model, path, format_version=version)
    with h5py.File(path) as file:
        assert file.attrs["version"] == version
        assert file["chemical_states"].attrs["schema_version"] == 4
        mask = file["chemical_states/0/bonds/multiplicity_basis__is_null"][:]
        assert np.flatnonzero(mask).tolist() == [15]
    for item in (path, msm.h5msm.read(path)):
        np.testing.assert_equal(_field(item), _field(model))
        np.testing.assert_equal(
            _field(item, selection=[9, 16]), _field(model, selection=[9, 16])
        )


def test_native_codecs_and_guard_against_downgrade(tmp_path):
    model = msm.convert("smiles:C=Cc1ccccc1", to_form=NATIVE)
    for source, name in [
        (model, NATIVE),
        (model.chemical_states, "molsysmt.ChemicalStates"),
    ]:
        data = msm.convert(source, to_form=name + "Dict")
        np.testing.assert_equal(_field(msm.convert(data, to_form=name)), _field(model))
    assert data.data["version"] == 4
    assert data.get(n_chemical_states=True) == 1
    assert msm.get(data, element="bond", selection=[1, 0, 1], bond_order=True) == [
        1,
        2,
        1,
    ]
    data.data["version"] = 3
    with pytest.raises(ValueError, match="version 4"):
        msm.convert(data, to_form="molsysmt.ChemicalStates")
    path = tmp_path / "downgraded.h5msm"
    msm.h5msm.write(model, path)
    with h5py.File(path, "r+") as file:
        file["chemical_states"].attrs["schema_version"] = 3
    with pytest.raises(StructuralInconsistencyError, match="unknown columns"):
        msm.h5msm.read(path)


def test_legacy_export_rejects_aromatic_only_basis_without_truncating(tmp_path):
    from molsysmt.form.molsysmt_MolSys.to_file_h5msm import to_file_h5msm

    model = msm.convert("smiles:c1ccccc1", to_form=NATIVE)
    path = tmp_path / "benzene.h5msm"
    with pytest.raises(ValueError, match="modular H5MSM"):
        to_file_h5msm(model, output_filename=path)
    assert not path.exists()


def test_edit_invalidates_only_changed_evidence_and_only_in_edited_state():
    model = msm.convert("smiles:C=Cc1ccccc1", to_form=NATIVE)
    state = model.chemical_states.append_state()
    model.chemical_states._set_chemical_state_bonds(
        model.chemical_states.get_bonds().copy(), state_index=state
    )
    msm.set(model, element="bond", selection=[0], chemical_state=state, bond_order=2)
    np.testing.assert_equal(_field(model, chemical_state=state), _field(model))
    msm.set(model, element="bond", selection=[0], chemical_state=state, bond_order=1)
    msm.set(
        model,
        element="bond",
        selection=[2],
        chemical_state=state,
        bond_is_aromatic=False,
    )
    assert _field(model, chemical_state=state)["basis"].tolist() == [
        "unassessed",
        "smiles_default",
        "unassessed",
        *(["smiles_aromatic"] * 5),
    ]
    assert (
        _field(model)["basis"].tolist()
        == ["smiles_explicit", "smiles_default"] + ["smiles_aromatic"] * 6
    )


def test_contradictory_evidence_rejected_before_assignment():
    model = msm.convert("smiles:C=C", to_form=NATIVE)
    for column, value in (
        ("multiplicity_basis", "smiles_default"),
        ("multiplicity_basis", "unknown_method"),
        ("bond_order_evidence", "inferred"),
        ("bond_order_evidence", pd.NA),
    ):
        bonds = model.chemical_states.get_bonds().copy()
        bonds.loc[0, column] = value
        with pytest.raises(StructuralInconsistencyError, match="multiplicity basis"):
            model.chemical_states._set_chemical_state_bonds(bonds)
    assert _field(model)["basis"].tolist() == ["smiles_explicit"]
