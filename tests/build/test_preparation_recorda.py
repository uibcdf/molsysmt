"""Exercise recorded preparation calls through their native public boundaries."""

import re
from importlib import import_module

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw


@pytest.fixture
def provenance(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "private"))
    return recorda, tmp_path / "private"


@pytest.fixture
def insertion_case():
    reference = msm.build.build_peptide("AlaGlyVal")
    receiver = msm.extract(reference, selection="group_index!=1")
    atom_indices = msm.select(reference, selection='group_index==1 and atom_type!="H"')
    names = msm.get(reference, element="atom", selection=atom_indices, atom_name=True)
    positions = reference.structures.get_coordinates(indices=atom_indices)[0]
    measurements = np.ones((1, receiver.get_n_atoms()))
    receiver.structures.occupancy = measurements
    receiver.structures.b_factor = puw.quantity(measurements, "nm**2")
    return (
        receiver,
        {(0, 1): ["GLY"]},
        {(0, 1): [dict(zip(names, positions, strict=True))]},
    )


def test_praxis_style_call_records_preparation_and_its_children(
    provenance, insertion_case, tmp_path
):
    recorda, private = provenance
    source, gaps, coordinates = insertion_case
    receiver_file = tmp_path / "receiver.h5msm"
    msm.h5msm.write(source, receiver_file)
    with recorda.session("praxis", path=tmp_path / "praxis.jsonl") as session:
        with recorda.call("praxis.prepare_target", return_recorda=True) as parent:
            assembly = msm.build.make_bioassembly(
                msm.systems["TcTIM"]["1tcd.bcif.gz"],
                bioassembly="1",
                return_report=True,
            )
            insertion, view = msm.build.add_missing_residues(
                receiver_file,
                gaps,
                coordinates,
                return_report=True,
                return_recorda=True,
                attribute_policy={"occupancy": "preserve", "b_factor": "preserve"},
            )

    assert view.session_id == session.id
    assert not private.exists()
    operations = {entry["id"]: entry for entry in parent.record.operations}
    parent_entry = operations[parent.operation_id]
    children = {
        entry["name"]: entry
        for entry in operations.values()
        if entry["parent_id"] == parent_entry["id"]
    }
    assert set(children) == {
        "molsysmt.build.make_bioassembly",
        "molsysmt.build.add_missing_residues",
    }
    assembly_entry = children["molsysmt.build.make_bioassembly"]
    insertion_entry = children["molsysmt.build.add_missing_residues"]
    assert {
        entry["name"]
        for entry in operations.values()
        if entry["parent_id"] == assembly_entry["id"]
    } >= {"molsysmt.convert", "molsysmt.extract"}
    assert {
        entry["name"]
        for entry in operations.values()
        if entry["parent_id"] == insertion_entry["id"]
    } >= {"molsysmt.convert"}
    assert view.operation_id == insertion_entry["id"]

    outputs = assembly_entry["outputs"]
    assert outputs["assembly_selection"]["structure_indices"] == [0]
    summary = outputs["bioassembly"]
    assert summary["assembly_id"] == "1"
    assert summary["operations"][0] == {
        "operation_index": 0,
        "source_chain_indices": [0, 1, 2, 3],
        "n_source_chains": 4,
        "operator_ids": None,
        "rotation": np.eye(3).tolist(),
        "translation_nm": [0.0, 0.0, 0.0],
        "is_identity": True,
    }
    assert [
        (row["source_chain_id"], row["output_chain_id"])
        for row in summary["chain_copies"]
    ] == [("A", "A"), ("B", "B"), ("C", "C"), ("D", "D")]
    assert "atom_correspondence" not in summary["chain_copies"][0]
    assert assembly["report"]["chain_copies"][0]["atom_correspondence"].shape[1] == 2

    facts = insertion_entry["outputs"]["residue_insertion"]
    report = insertion["report"]
    assert facts["method"] == report["method"] == "explicit_residue_coordinates"
    assert facts["n_generated_atoms"] == len(report["generated_atom_indices"]) == 4
    assert facts["n_source_atoms"] == source.get_n_atoms()
    assert facts["n_output_atoms"] == insertion["molecular_system"].get_n_atoms()
    assert facts["sites"][0]["source_chain_index"] == 0
    assert facts["sites"][0]["insertion_position"] == 1
    assert facts["sites"][0]["names"] == ["GLY"]
    assert facts["templates"][0]["sha256"] == report["templates"][0]["sha256"]
    assert facts["junction_geometry"] == {
        "n_junctions": 2,
        "n_cn_distances_outside_bounds": 0,
    }
    assert facts["structural_attributes"] == report["structural_attributes"]
    assert facts["structural_attributes"]["occupancy"] == {
        "status": "partial",
        "n_missing_entries": 4,
    }
    assert facts["structural_attributes"]["b_factor"] == {
        "status": "partial",
        "n_missing_entries": 4,
    }
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view


def test_private_record_does_not_repeat_insertion(
    provenance, insertion_case, monkeypatch
):
    recorda, private = provenance
    owner = import_module("molsysmt.build._residue_insertion")
    original = owner.insert
    invocations = []

    def insert_once(*args, **kwargs):
        invocations.append("insert")
        return original(*args, **kwargs)

    monkeypatch.setattr(owner, "insert", insert_once)
    plain = msm.build.add_missing_residues(*insertion_case)
    assert not private.exists()
    result, view = msm.build.add_missing_residues(
        *insertion_case, return_report=True, return_recorda=True
    )
    assert invocations == ["insert", "insert"]
    assert result["molecular_system"].get_n_atoms() == plain.get_n_atoms()
    assert result["report"]["status"] == "changed"
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view


def test_assembly_record_bounds_transforms_and_chain_copies(provenance, monkeypatch):
    _, private = provenance
    builder = msm.build.editable()
    for chain in ("A", "B"):
        atom = builder.add_atom(atom_name="CA", atom_type="C")
        group = builder.add_group(atom_indices=[atom], group_name="ALA")
        builder.add_chain(group_indices=[group], chain_id=chain, chain_name=chain)
    builder.set_coordinates(puw.quantity([[[0.0, 0.0, 0.0], [0.2, 0.0, 0.0]]], "nm"))
    source = builder.build()
    n_ops = 17
    translations = np.zeros((n_ops, 3))
    translations[:, 0] = np.arange(n_ops) * 0.25
    operations = {
        "chain_indices": [0, 1],
        "rotations": np.repeat(np.eye(3)[None], n_ops, axis=0),
        "translations": puw.quantity(translations, "nm"),
    }
    merge = msm.basic.merge
    merges = []

    def count_merge(*args, **kwargs):
        merges.append("merge")
        return merge(*args, **kwargs)

    monkeypatch.setattr(msm.basic, "merge", count_merge)
    assembled = msm.build.make_bioassembly(source, operations)
    assert not private.exists()
    recorded, view = msm.build.make_bioassembly(source, operations, return_recorda=True)
    assert merges == ["merge", "merge"]
    assert (
        recorded.get_n_atoms()
        == assembled.get_n_atoms()
        == n_ops * source.get_n_atoms()
    )
    outputs = view.operations[0]["outputs"]
    summary = outputs["bioassembly"]
    assert summary["definition_source"] == "explicit_operations"
    assert summary["n_operations"] == n_ops
    assert summary["n_chain_copies"] == 2 * n_ops
    assert len(summary["operations"]) == 16
    assert summary["operations"][-1]["translation_nm"] == [3.75, 0.0, 0.0]
    assert summary["operations"][-1]["is_identity"] is False
    assert len(summary["chain_copies"]) == 32
    np.testing.assert_array_equal(
        puw.get_value(recorded.structures.coordinates, to_unit="nm"),
        puw.get_value(assembled.structures.coordinates, to_unit="nm"),
    )


def test_preparation_capture_policy_and_unchanged_outcome(
    provenance, insertion_case, tmp_path
):
    recorda, _ = provenance
    source = insertion_case[0]
    policy = recorda.CapturePolicy(
        profiles=["molecular_preparation"], inputs=False, outputs=False
    )
    with recorda.session(
        "limited", path=tmp_path / "limited.jsonl", capture_policy=policy
    ):
        result, limited = msm.build.add_missing_residues(
            source, {}, {}, return_recorda=True
        )
    assert result is not source and result.get_n_atoms() == source.get_n_atoms()
    operation = limited.operations[0]
    assert (
        operation["outputs"] == {}
        and operation["capture"]["outputs"] == "omitted_by_policy"
    )
    _, unchanged = msm.build.add_missing_residues(source, {}, {}, return_recorda=True)
    assert (
        unchanged.operations[0]["outputs"]["residue_insertion"]["reason"]
        == "no_insertions_requested"
    )

    excluded_policy = recorda.CapturePolicy(profiles=["molecular_conversion"])
    with recorda.session(
        "exclude", path=tmp_path / "excluded.jsonl", capture_policy=excluded_policy
    ):
        _, excluded = msm.build.add_missing_residues(
            source, {}, {}, return_recorda=True
        )
    assert excluded.status == "excluded_by_policy" and excluded.operations == []


def test_failed_insertion_keeps_native_error_and_recoverable_record(
    provenance, insertion_case
):
    recorda, private = provenance
    source = insertion_case[0]
    with pytest.raises(msm.ArgumentError) as caught:
        msm.build.add_missing_residues(
            source, {(0, 1): ["GLY"]}, {}, return_recorda=True
        )
    (journal,) = private.glob("*.jsonl")
    note = next(note for note in caught.value.__notes__ if str(journal) in note)
    operation_id = re.search(r"operation_id=([0-9a-f-]+)", note)[1]
    view = recorda.inspect_operation(journal, operation_id)
    assert view.status == "failed"
    assert view.operations[0]["name"] == "molsysmt.build.add_missing_residues"
