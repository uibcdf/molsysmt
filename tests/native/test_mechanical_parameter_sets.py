"""Ensure state-bound mechanical settings never silently acquire new chemistry."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    StructuralAttributeDropWarning,
    StructuralInconsistencyError,
)
from molsysmt.native import MolSys


def _source():
    source = MolSys(n_atoms=3)
    msm.set(source, atom_id=["A", "B", "C"])
    msm.set(source, formal_charge=[0, 1, -1])
    msm.set(source, partial_charge=[0.0, 0.25, -0.25])
    msm.set(source, cutoff_distance="9 angstroms")
    return source


def test_two_sets_one_state_no_implicit_choice_or_write_through():
    source = _source()
    first = source.save_mechanical_parameters()
    msm.set(source, partial_charge=[0.1, 0.2, -0.3])
    second = source.save_mechanical_parameters()
    assert (first, second, source.molecular_mechanics.n_parameter_sets) == (0, 1, 2)
    with pytest.raises(msm.ArgumentError, match="parameter_set_index"):
        source.get_mechanical_parameters()
    saved, report = source.get_mechanical_parameters(first, return_report=True)
    assert report["status"] == "matched"
    assert report["source_formal_charge"] == (0, 1, -1)
    assert saved.n_parameter_sets == 0
    msm.set(saved, partial_charge=[9, 9, 9])
    report["source_atom_indices"][0] = 2
    recovered, check = source.get_mechanical_parameters(first, return_report=True)
    np.testing.assert_array_equal(check["source_atom_indices"], [0, 1, 2])
    np.testing.assert_array_equal(recovered.partial_charge, [0, 0.25, -0.25])
    np.testing.assert_array_equal(
        msm.get(source, partial_charge=True), [0.1, 0.2, -0.3]
    )
    other, second_report = source.get_mechanical_parameters(
        np.int64(second), return_report=True
    )
    np.testing.assert_array_equal(other.partial_charge, [0.1, 0.2, -0.3])
    assert second_report["parameters_sha256"] != check["parameters_sha256"]
    assert second_report["chemical_graph_sha256"] == check["chemical_graph_sha256"]


@pytest.mark.parametrize("index", [False, True, -1, 1, 0.0, "0", [0]])
def test_invalid_selection_is_not_a_fallback(index):
    source = _source()
    source.save_mechanical_parameters()
    with pytest.raises(msm.ArgumentError):
        source.get_mechanical_parameters(index, return_report=True)


def test_missing_evidence_unknown_charge_and_zero_remain_distinct():
    source = MolSys(n_atoms=2)
    missing, report = source.get_mechanical_parameters(return_report=True)
    assert missing is None and report["reason"] == "missing_parameter_set"
    with pytest.raises(StructuralInconsistencyError):
        source.save_mechanical_parameters()
    msm.set(source, forcefield="AMBER14")
    source.save_mechanical_parameters()
    saved, report = source.get_mechanical_parameters(return_report=True)
    assert saved.forcefield == "AMBER14"
    assert report["source_formal_charge"] is None
    msm.set(source, formal_charge=[None, 0])
    assert source.get_mechanical_parameters(return_report=True)[1]["status"] == "stale"
    source.save_mechanical_parameters()
    assert source.get_mechanical_parameters(1, return_report=True)[1][
        "source_formal_charge"
    ] == (None, 0)


def test_multiple_states_and_stale_values_survive_h5msm(tmp_path):
    source = _source()
    second = source.chemical_states.append_state()
    msm.set(source, chemical_state=second, formal_charge=[0, 0, 0])
    source.save_mechanical_parameters(chemical_state=0)
    msm.set(source, partial_charge=[0, 0, 0])
    source.save_mechanical_parameters(chemical_state=second)
    msm.set(source, chemical_state=0, formal_charge=[0, -1, 1])
    path = tmp_path / "multiple.h5msm"
    msm.convert(source, to_form=path)
    for system in (source, source.copy(), msm.h5msm.read(path)):
        stale, report = system.get_mechanical_parameters(0, return_report=True)
        assert stale is None
        assert (
            report["status"] == "stale" and report["reason"] == "changed_formal_charge"
        )
        assert report["source_formal_charge"] == (0, 1, -1)
        with pytest.raises(StructuralInconsistencyError, match="changed_formal_charge"):
            system.get_mechanical_parameters(0)
        current, report = system.get_mechanical_parameters(1, return_report=True)
        assert (
            report["status"] == "matched" and report["chemical_state_index"] == second
        )
        np.testing.assert_array_equal(current.partial_charge, [0, 0, 0])
        assert msm.pyunitwizard.get_value(
            current.cutoff_distance, to_unit="nm"
        ) == pytest.approx(0.9)


def test_new_chemistry_does_not_overwrite_old_evidence():
    source = _source()
    source.save_mechanical_parameters()
    source.chemical_states.add_bonds([[0, 1]])
    values, report = source.get_mechanical_parameters(return_report=True)
    assert values is None and report["reason"] == "changed_chemical_graph"
    with pytest.raises(StructuralInconsistencyError, match="changed_chemical_graph"):
        msm.permute_atoms(source, [1, 2, 0])
    source.save_mechanical_parameters()
    msm.set(source, atom_id=["C", "B", "A"])
    assert (
        source.get_mechanical_parameters(1, return_report=True)[1]["reason"]
        == "changed_atom_axis"
    )


def test_conflicting_legacy_formal_charges_block_publication():
    source = _source()
    source.save_mechanical_parameters()
    msm.set(source.molecular_mechanics, formal_charge=[0, 0, 0])
    with pytest.raises(StructuralInconsistencyError, match="formal charges"):
        source.save_mechanical_parameters()
    assert source.molecular_mechanics.n_parameter_sets == 1
    np.testing.assert_array_equal(msm.get(source, formal_charge=True), [0, 1, -1])


def test_named_reports_and_original_atom_positions_survive_permutation_and_h5msm(
    tmp_path,
):
    from tests.native.test_prepared_system_checkpoint import _prepared

    source = _prepared("complete")
    source.save_mechanical_parameters()
    original = source.molecular_mechanics.partial_charge.copy()
    xyz = msm.get(source, coordinates=True)
    msm.set(source, coordinates=xyz * 2)
    assert (
        source.get_mechanical_parameters(return_report=True)[1]["status"] == "matched"
    )
    order = np.array([3, 2, 1, 0, 5, 4])
    permuted = msm.permute_atoms(source, order)
    path = tmp_path / "assigned.h5msm"
    msm.convert(permuted, to_form=path)
    saved, report = msm.h5msm.read(path).get_mechanical_parameters(return_report=True)
    assert report["status"] == "matched"
    np.testing.assert_array_equal(report["source_atom_indices"], order)
    np.testing.assert_array_equal(saved.partial_charge, original[order])
    for assignment in [saved.partial_charge_assignment, saved.atom_type_assignment]:
        np.testing.assert_array_equal(assignment["atom_source_indices"], order)
    restored, report = msm.permute_atoms(
        permuted, np.argsort(order)
    ).get_mechanical_parameters(return_report=True)
    np.testing.assert_array_equal(report["source_atom_indices"], np.arange(6))
    np.testing.assert_array_equal(restored.partial_charge, original)


def test_stale_named_assignment_cannot_be_reissued():
    from tests.native.test_prepared_system_checkpoint import _prepared

    source = _prepared("complete")
    source.molecular_mechanics.atoms_ff.loc[0, "partial_charge"] = 2.0
    with pytest.raises(StructuralInconsistencyError):
        source.save_mechanical_parameters()
    assert source.molecular_mechanics.n_parameter_sets == 0


def test_subsets_and_flat_dictionary_disclose_omissions():
    source = _source()
    source.save_mechanical_parameters()
    with pytest.warns(StructuralAttributeDropWarning):
        subset = msm.extract(source, selection=[0, 2])
    assert subset.molecular_mechanics.n_parameter_sets == 0
    np.testing.assert_array_equal(msm.get(subset, partial_charge=True), [0, -0.25])
    for item in [source, source.molecular_mechanics]:
        with pytest.raises(msm.NotCompatibleConversionError):
            msm.convert(item, to_form="molsysmt.MolecularMechanicsDict", strict=True)
        _, report = msm.convert(
            item, to_form="molsysmt.MolecularMechanicsDict", return_report=True
        )
        assert "parameter_sets" in {issue.attribute for issue in report.issues}
    assert source.molecular_mechanics.n_parameter_sets == 1


def test_conversion_reports_only_actual_saved_sets_as_lost():
    source = _source()
    for count in (0, 1):
        if count:
            source.save_mechanical_parameters()
            msm.set(source, partial_charge=None, cutoff_distance=None)
        assert msm.get(source, n_parameter_sets=True) == count
        _, report = msm.convert(
            source, to_form="molsysmt.Structures", return_report=True
        )
        omitted = {
            issue.attribute
            for issue in report.issues
            if issue.scope == "molecular_mechanics"
        }
        assert "n_parameter_sets" not in omitted
        assert ("parameter_sets" in omitted) == bool(count)


def test_merge_omits_full_sets_and_composition_preserves_one_collection():
    original = _source()
    original.save_mechanical_parameters()
    with pytest.warns(StructuralAttributeDropWarning, match="parameter_sets"):
        merged = msm.merge([original, original], keep_ids=False)
    assert msm.get(merged, n_parameter_sets=True) == 0
    overlay = {"forcefield": "AMBER14"}
    for inputs in ([overlay, original], [original, overlay]):
        composed = msm.convert(inputs)
        assert msm.get(composed, n_parameter_sets=True) == 1
        assert msm.get(composed, forcefield=True) == "AMBER14"
        assert composed.get_mechanical_parameters().forcefield is None
    with pytest.raises(StructuralInconsistencyError, match="explicit choice"):
        msm.convert([original, original.molecular_mechanics])
    assert msm.get(original, n_parameter_sets=True) == 1


def test_absent_state_and_wrong_assignment_state_are_rejected():
    from tests.native.test_prepared_system_checkpoint import _prepared

    source = _prepared("complete")
    second = source.chemical_states.append_state()
    with pytest.raises(StructuralInconsistencyError, match="requested chemical state"):
        source.save_mechanical_parameters(chemical_state=second)
    assert msm.get(source, n_parameter_sets=True) == 0
    with pytest.raises(StructuralInconsistencyError):
        source.save_mechanical_parameters(chemical_state=second + 1)
    assert source.save_mechanical_parameters(chemical_state=0) == 0


def test_recorda_reopens_bounded_binding_and_mismatch(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = _source()
    index, saved = source.save_mechanical_parameters(return_recorda=True)
    msm.set(source, formal_charge=[0, -1, 1])
    (value, report), read = source.get_mechanical_parameters(
        index, return_report=True, return_recorda=True
    )
    assert value is None
    for view, status in [(saved, "saved"), (read, "stale")]:
        operation = recorda.inspect_operation(view.journal_path, view.operation_id)
        facts = operation.operations[0]["outputs"]["mechanical_parameter_set"]
        assert (
            facts["status"] == status
            and facts["binding_sha256"] == report["binding_sha256"]
        )
        assert (
            "source_atom_indices" not in facts and "source_formal_charge" not in facts
        )


@pytest.mark.parametrize("missing", ["<NA>", np.nan])
def test_pre_normalization_missing_element_snapshot_still_checks_chemistry(missing):
    from molsysmt.chemical_states._chemical_graph import chemical_graph_digest
    from molsysmt.native._mechanical_parameter_sets import _binding_digest

    source = _source()
    source.topology.atoms["atom_type"] = ["H", "O", None]
    source.save_mechanical_parameters()
    binding, _ = source.molecular_mechanics._parameter_sets[0]
    legacy = chemical_graph_digest(
        source, 0, include_template_names=True, _missing_element=missing
    )
    assert legacy != binding["chemical_graph_sha256"]
    binding["chemical_graph_sha256"] = legacy
    binding["binding_sha256"] = _binding_digest(binding)
    assert (
        source.get_mechanical_parameters(return_report=True)[1]["status"] == "matched"
    )
    source.topology.atoms.loc[0, "atom_type"] = "N"
    assert (
        source.get_mechanical_parameters(return_report=True)[1]["reason"]
        == "changed_chemical_graph"
    )
