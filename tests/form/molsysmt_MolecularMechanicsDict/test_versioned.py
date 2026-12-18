"""Exercise versioned mechanical transport through the public conversion boundary."""

from copy import copy, deepcopy

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    ArgumentChoiceError,
    StructuralAttributeDropWarning,
    StructuralInconsistencyError,
)
from molsysmt.native import MolecularMechanics
from tests.native.test_mechanical_parameter_sets import _source
from tests.native.test_prepared_system_checkpoint import _prepared

DICT = "molsysmt.MolecularMechanicsDict"
NATIVE = "molsysmt.MolecularMechanics"


def _typed(source, **kwargs):
    return msm.convert(source, to_form=DICT, format_version="1.0", **kwargs)


def _two_sets():
    source = _source()
    source.save_mechanical_parameters()
    msm.set(source, partial_charge=[0.1, 0.2, -0.3])
    source.save_mechanical_parameters()
    return source


def test_saved_order_binding_and_charge_ownership_across_files(tmp_path):
    parent = _two_sets()
    hashes = [
        parent.get_mechanical_parameters(i, return_report=True)[1]["binding_sha256"]
        for i in (0, 1)
    ]
    typed, report = _typed(parent.molecular_mechanics, strict=True, return_report=True)
    assert not report.issues
    assert isinstance(typed, msm.MolecularMechanicsDict)
    assert typed.get(n_parameter_sets=True) == 2
    assert msm.get_form(typed) == DICT
    assert msm.has_attribute(typed, "n_parameter_sets")
    assert not msm.has_attribute(typed, "formal_charge")
    assert typed.data["parameter_sets"][0]["binding"]["source_formal_charge"] == (
        0,
        1,
        -1,
    )
    msm.set(typed, partial_charge=[0.5, 0.5, -1])
    path = tmp_path / "mechanics.h5msm"
    msm.convert(typed, to_form=path)
    parent.molecular_mechanics = MolecularMechanics()
    for case, restored in enumerate(
        [typed, _typed(path), msm.MolecularMechanicsDict(typed.to_dict())]
    ):
        composed = msm.convert([parent, restored])
        msm.convert(composed, to_form=tmp_path / f"attached-{case}.h5msm")
        reopened = msm.h5msm.read(tmp_path / f"attached-{case}.h5msm")
        assert msm.get(reopened, n_parameter_sets=True) == 2
        np.testing.assert_array_equal(
            msm.get(reopened, partial_charge=True), [0.5, 0.5, -1]
        )
        for i, expected in enumerate([[0, 0.25, -0.25], [0.1, 0.2, -0.3]]):
            saved, report = reopened.get_mechanical_parameters(i, return_report=True)
            assert report["status"] == "matched"
            assert report["binding_sha256"] == hashes[i]
            np.testing.assert_array_equal(saved.partial_charge, expected)
    msm.set(parent, formal_charge=[0, -1, 1])
    stale = msm.convert([parent, typed])
    value, report = stale.get_mechanical_parameters(0, return_report=True)
    assert value is None and report["status"] == "stale"
    assert msm.get(parent, n_parameter_sets=True) == 0


def test_assignment_evidence_and_selected_edits_are_independent():
    parent = _prepared("complete")
    parent.save_mechanical_parameters()
    typed, report = _typed(parent, return_report=True)
    assert not any(issue.scope == "molecular_mechanics" for issue in report.issues)
    assert any(issue.scope == "chemical_state" for issue in report.issues)
    original = parent.molecular_mechanics
    charges = original.partial_charge.copy()
    assert (
        typed.get(element="atom", selection=[2, 0, 2], partial_charge=True).tolist()
        == charges[[2, 0, 2]].tolist()
    )
    msm.set(typed, element="atom", selection=[2], partial_charge=[0.123])
    msm.set(typed, cutoff_distance="8 angstroms")
    assert msm.pyunitwizard.get_value(
        msm.get(typed, cutoff_distance=True), to_unit="nm"
    ) == pytest.approx(0.8)
    restored = msm.convert(typed, to_form=NATIVE, strict=True)
    assert restored.partial_charge[2] == 0.123
    assert restored.partial_charge_assignment is None
    assert (
        restored.atom_type_assignment["status"]
        == original.atom_type_assignment["status"]
    )
    assert original.partial_charge_assignment is not None
    np.testing.assert_array_equal(original.partial_charge, charges)
    parent.molecular_mechanics = restored
    recovered = parent.get_mechanical_parameters(0)
    np.testing.assert_array_equal(recovered.partial_charge, charges)
    assert recovered.partial_charge_assignment is not None
    assert recovered.atom_type_assignment is not None
    restored.atom_type_assignment["atom_source_indices"][0] = 88
    assert typed.data["atom_type_assignment"]["atom_source_indices"][0] != 88
    assert original.atom_type_assignment["atom_source_indices"][0] != 88
    with pytest.raises(StructuralInconsistencyError, match="parent MolSys"):
        msm.convert(typed, selection=[0], to_form=NATIVE)


def test_legacy_projection_and_selection_are_explicit():
    source = _two_sets().molecular_mechanics
    legacy, report = msm.convert(source, to_form=DICT, return_report=True)
    assert type(legacy) is dict and "parameter_sets" not in legacy
    assert "parameter_sets" in {issue.attribute for issue in report.issues}
    assert not msm.has_attribute(legacy, "n_parameter_sets")
    upgraded = _typed(legacy)
    assert upgraded.get(n_parameter_sets=True) == 0
    typed = _typed(source)
    for item in (source, typed):
        with pytest.raises(msm.NotCompatibleConversionError):
            _typed(item, selection=[2, 0], strict=True)
        with pytest.warns(StructuralAttributeDropWarning):
            subset, report = _typed(item, selection=[2, 0], return_report=True)
        assert subset.get(n_parameter_sets=True) == 0
        assert subset.get(partial_charge=True).tolist() == [-0.3, 0.1]
        assert "parameter_sets" in {issue.attribute for issue in report.issues}
        assert (
            _typed(item, selection=[0, 1, 2], strict=True).get(n_parameter_sets=True)
            == 2
        )


def test_column_dtypes_units_nulls_and_detachment():
    source = MolecularMechanics()
    source.atoms_ff = pd.DataFrame(
        {
            "atom_ff_type": pd.Series([None, pd.NA, np.nan, "C"], dtype=object),
            "partial_charge": pd.Series([0, None, 0.5, -0.5], dtype="Float32"),
            "formal_charge": pd.Series([None] * 4, dtype="Int16"),
        }
    )
    typed = _typed(source)
    assert typed.get(n_atoms=True) == 4
    pd.testing.assert_frame_equal(
        msm.convert(typed, to_form=NATIVE).atoms_ff, source.atoms_ff
    )
    assert typed.data["atoms_ff"]["columns"][1]["unit"] == "elementary_charge"
    for duplicate in (
        copy(typed),
        deepcopy(typed),
        typed.copy(),
        msm.copy(typed),
        msm.convert(typed, to_form=DICT),
    ):
        duplicate.data["atoms_ff"]["columns"][1]["values"][0] = 7
        assert typed.get(partial_charge=True)[0] == 0
    with pytest.raises(msm.ArgumentError):
        msm.set(typed, element="atom", selection=[2], partial_charge=[0.5, 0.2])
    pd.testing.assert_frame_equal(
        msm.convert(typed, to_form=NATIVE).atoms_ff, source.atoms_ff
    )


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d.update(version=True),
        lambda d: d.update(schema="foreign"),
        lambda d: d.update(n_atoms=2),
        lambda d: d.update(extra="unknown"),
        lambda d: d["atoms_ff"]["columns"][0].update(unit="nm"),
        lambda d: d["atoms_ff"]["columns"][0]["null_codes"].fill(4),
        lambda d: d["parameter_sets"][0]["binding"]["source_atom_indices"].fill(0),
        lambda d: d["parameter_sets"][0]["parameters"]["atoms_ff"]["columns"][0][
            "values"
        ].fill(0),
        lambda d: d["parameter_sets"][1]["binding"].update(
            source_formal_charge=(0, 0, 0)
        ),
    ],
)
def test_corrupt_payload_never_rebound_or_partially_updated(change):
    typed = _typed(_two_sets())
    change(typed.data)
    with pytest.raises(ValueError):
        msm.convert(typed, to_form=NATIVE)
    with pytest.raises(ValueError):
        msm.set(typed, rigid_water=True)
    assert typed.data["settings"]["rigid_water"] is None


@pytest.mark.parametrize("version", ["0.6", "2.0", 1.0, False])
def test_invalid_versions_are_never_flattened(version):
    for item in [_source(), MolecularMechanics(), {"rigid_water": True}]:
        with pytest.raises(ArgumentChoiceError, match="format_version"):
            msm.convert(item, to_form=DICT, format_version=version)


def test_recorda_captures_counts_without_atom_arrays(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    typed, view = _typed(_two_sets().molecular_mechanics, return_recorda=True)
    native, second = msm.convert(typed, to_form=NATIVE, return_recorda=True)
    assert native.n_parameter_sets == 2
    for receipt in (view, second):
        reopened = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
        facts = reopened.operations[0]["outputs"]["conversion_path"][-1][
            "mechanics_projection"
        ]
        assert facts == {
            "format_version": "1.0",
            "n_parameter_sets": 2,
            "omitted_parameter_sets": 0,
            "omitted_reports": [],
        }


def test_settings_only_and_explicit_native_composition():
    typed = _typed({"constraints": "none", "forcefield": "AMBER14"})
    assert not msm.has_attribute(typed, "n_atoms")
    assert typed.get(constraints=True) == "none"
    source = _source()
    combined = msm.convert([source.topology, source.chemical_states, typed])
    assert msm.get(combined, forcefield=True) == "AMBER14"
    assert msm.get(combined, n_atoms=True) == 3


def test_typed_settings_control_openmm_without_implicit_saved_choice():
    pytest.importorskip("openmm")
    source = msm.convert(msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"])
    msm.set(source, forcefield="AMBER14", constraints="hbonds")
    source.save_mechanical_parameters()
    typed = _typed(source)
    msm.set(typed, constraints="none")
    source.molecular_mechanics = MolecularMechanics()
    assert (
        msm.convert([source, typed], to_form="openmm.System").getNumConstraints() == 0
    )
    assert (
        msm.convert(
            [source, msm.convert([source, typed]).get_mechanical_parameters(0)],
            to_form="openmm.System",
        ).getNumConstraints()
        == 12
    )


def test_distinct_states_preserve_staleness_and_permuted_maps():
    source = _source()
    second = source.chemical_states.append_state()
    msm.set(source, chemical_state=second, formal_charge=[0, 0, 0])
    source.save_mechanical_parameters(chemical_state=0)
    msm.set(source, partial_charge=[0, 0, 0])
    source.save_mechanical_parameters(chemical_state=second)
    order = np.array([2, 0, 1])
    parent = msm.permute_atoms(source, order)
    msm.set(parent, chemical_state=0, formal_charge=[1, 0, -1])
    payload = _typed(parent)
    parent.molecular_mechanics = msm.convert(payload, to_form=NATIVE)
    invalid, stale = parent.get_mechanical_parameters(0, return_report=True)
    valid, current = parent.get_mechanical_parameters(1, return_report=True)
    assert invalid is None and stale["reason"] == "changed_formal_charge"
    assert stale["source_formal_charge"] == (-1, 0, 1)
    assert current["status"] == "matched" and current["chemical_state_index"] == second
    np.testing.assert_array_equal(current["source_atom_indices"], order)
    np.testing.assert_array_equal(valid.partial_charge, [0, 0, 0])
    payload.data["parameter_sets"][1]["binding"]["source_atom_indices"].fill(0)
    assert (
        parent.get_mechanical_parameters(1, return_report=True)[1]["status"]
        == "matched"
    )


def test_non_declarative_reports_are_never_transported():
    native = MolecularMechanics()
    native.partial_charge_assignment = {"opaque": object()}
    with pytest.raises(ValueError, match="metadata"):
        _typed(native)
    payload = _typed(_two_sets())
    payload.data["parameter_sets"][0]["parameters"]["atom_type_assignment"] = {
        "opaque": object()
    }
    with pytest.raises(ValueError, match="metadata"):
        msm.convert(payload, to_form=NATIVE)


def test_saved_settings_without_working_rows_supply_the_axis(tmp_path):
    parent = _source()
    msm.set(parent, partial_charge=None)
    parent.save_mechanical_parameters()
    payload = _typed(parent)
    assert payload.data["atoms_ff"] is None
    assert payload.get(n_atoms=True) == 3
    msm.set(payload, element="atom", selection=[1], partial_charge=[0.5])
    path = tmp_path / "working.h5msm"
    msm.convert(payload, to_form=path)
    restored = _typed(path)
    assert pd.isna(restored.get(partial_charge=True)).tolist() == [True, False, True]
    parent.molecular_mechanics = msm.convert(restored, to_form=NATIVE)
    assert parent.get_mechanical_parameters(0).atoms_ff is None


def test_assignment_report_types_match_across_dictionary_and_h5msm(tmp_path):
    source = MolecularMechanics(partial_charge=[0.0, -0.25, 0.25])
    report = {
        "indices": np.array([2**53 + 1, 2**53 + 3], dtype=np.uint64),
        "labels": np.array(["π", "β"], dtype="U3"),
        "literal": {"type": "array", "index": 0},
        "settings": ("1 nm", np.float32(0.25)),
    }
    source.partial_charge_assignment = report
    payload = _typed(source)
    native = msm.convert(payload, to_form=NATIVE)
    path = msm.convert(source, to_form=tmp_path / "metadata.h5msm")
    reopened = msm.convert(path, to_form=NATIVE)
    for item in (native, reopened):
        actual = item.partial_charge_assignment
        for field in ("indices", "labels"):
            np.testing.assert_array_equal(actual[field], report[field], strict=True)
            assert not np.shares_memory(actual[field], report[field])
        assert actual["literal"] == report["literal"]
        assert type(actual["settings"]) is tuple
        assert type(actual["settings"][1]) is np.float32
        assert actual["settings"] == report["settings"]


@pytest.mark.parametrize(
    "bad_value",
    [np.array([object()]), np.array(["a\x00b"]), float("inf"), {1: "non-text key"}],
)
def test_assignment_report_refusals_match_across_transports(bad_value, tmp_path):
    source = MolecularMechanics(partial_charge=[0.0])
    payload = _typed(source)
    source.atom_type_assignment = {"nested": [bad_value]}
    payload.data["atom_type_assignment"] = {"nested": [bad_value]}
    path = tmp_path / "refused.h5msm"
    with pytest.raises(ValueError):
        _typed(source)
    with pytest.raises(ValueError):
        msm.convert(payload, to_form=NATIVE)
    with pytest.raises(ValueError):
        msm.convert(source, to_form=path)
    assert not path.exists()
