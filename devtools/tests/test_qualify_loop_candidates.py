"""Checking file transport and original-system assessment for loop benchmarks."""

import json
from pathlib import Path

import pytest

import molsysmt as msm
from devtools.scripts import qualify_loop_candidates as bench


def test_recorded_promod3_candidate_is_assessed_in_the_original_context(tmp_path):
    directory = tmp_path / "1cen"
    bench.stage("1cen", directory)
    plan_path = directory / "plan.json"
    plan = json.loads(plan_path.read_text())
    evidence_path = (
        Path(__file__).parents[1] / "data/loop_provider_comparison_20261129.json"
    )
    evidence = json.loads(evidence_path.read_text())["cases"]["1cen"]
    assert plan["source_sha256"] == evidence["input"]["source_sha256"]
    candidates = [
        {
            "candidate_id": item["fragment_index"],
            "residue_coordinates_angstrom": item["residue_coordinates_angstrom"],
        }
        for item in evidence["promod3-fragment-shortlist"]["candidates"]
        if item["metrics"]["passed"]
    ]
    batch = {
        "schema": bench.CANDIDATE_SCHEMA,
        "plan_sha256": bench.checksum(plan_path),
        "provider": "ProMod3",
        "receipt": "replayed_published_candidate",
        "candidates": candidates,
    }
    output = tmp_path / "assessment.json"
    assert bench.assess(directory, batch, output) == 28
    (result,) = json.loads(output.read_text())["candidates"]
    assert result["status"] == "accepted"
    assert result["retained_atoms"] == 3048
    assert result["introduced_atoms"] == 59
    assert len(result["generated_atom_indices"]) == 59
    assert result["removed_source_atom_indices"] == []

    batch["plan_sha256"] = "invalid"
    with pytest.raises(ValueError, match="does not match the staged input"):
        bench.assess(directory, batch, tmp_path / "mismatched.json")


def test_rosetta_pdb_transport_preserves_the_reference_frame(tmp_path):
    directory = tmp_path / "short_control"
    bench.stage("trp-cage-1", directory)
    plan_path = directory / "plan.json"
    plan = json.loads(plan_path.read_text())
    _, _, _, _, reference, _ = bench.load_case("trp-cage-1")
    known_structure = tmp_path / "coordinate_control.pdb"
    msm.convert(reference, to_form=str(known_structure))
    batch = bench.rosetta_batch(plan, bench.checksum(plan_path), [known_structure], 0)
    output = tmp_path / "control.json"
    assert bench.assess(directory, batch, output) == known_structure.name
    (result,) = json.loads(output.read_text())["candidates"]
    assert result["backbone_rmsd_angstrom"] < 0.001
    assert result["max_flank_displacement_angstrom"] < 0.001
    assert result["retained_atoms"] == plan["environment_n_atoms"]

    with pytest.raises(ValueError, match="does not match the declared sequence"):
        bench.rosetta_batch(
            plan, bench.checksum(plan_path), [directory / "observed.pdb"], 0
        )
