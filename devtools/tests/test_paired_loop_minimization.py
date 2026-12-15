"""Controls for the optional raw-coordinate capture and paired loop optimizer replay."""

import json

import numpy as np
import pytest

import molsysmt as msm
from benchmarks import loop_recovery as recovery
from benchmarks import paired_loop_minimization as panel
from molsysmt.build._loop_modeling import _assess


@pytest.fixture
def capture(tmp_path, monkeypatch):
    reference, _, _, start = recovery.prepare_case("1vii", 2)
    groups = reference.topology.chain_groups[0][start : start + 2]
    atoms = reference.topology.atoms
    rows = []
    for group in groups:
        selection = atoms[(atoms.group_index == group) & (atoms.atom_type != "H")]
        rows.append(
            {
                row.atom_name: reference.structures.coordinates[0, index]
                for index, row in selection.iterrows()
            }
        )
    # Keep a valid, finite proposal outside the geometry screen.
    rows[0]["N"] = rows[0]["N"] + msm.pyunitwizard.quantity([0.06, 0.08, 0.1], "nm")
    payload = {(0, start): rows}

    def generate(source, gaps, **kwargs):
        screen = _assess(source, gaps, None, payload, "0.18 nm")
        assert not screen["passes_geometry_screen"]
        return {
            "candidates": [
                dict(
                    candidate_index=0,
                    attempt_index=0,
                    residue_coordinates=payload,
                    assessment=screen,
                )
            ],
            "report": dict(
                accepted_candidate_indices=[],
                stop_reason="attempt_limit",
                attempts=[{"status": "modelled", "candidate_index": 0}],
                software={},
            ),
        }

    monkeypatch.setattr(msm.build, "model_missing_loop", generate)
    result = recovery.run(
        "1vii", 2, "PDBFixer", max_attempts=1, include_candidates=True
    )
    path = tmp_path / "capture.json"
    panel._write(path, result)
    return path


def test_capture_binds_observed_structure_and_graft(capture):
    data = json.loads(capture.read_text())
    assert data["accepted_indices"] == []
    assert len(data["inputs"]["candidates"]) == 1
    data["inputs"]["candidates"][0]["residues_nm"][0]["CA"][1] += 0.1
    panel._write(capture, data)
    with pytest.raises(ValueError, match="capture digest"):
        panel._load(capture)
    del data["receipt_sha256"]
    data["inputs"]["source_coordinates_nm_sha256"] = "1" * 64
    data["receipt_sha256"] = recovery.capture_digest(data)
    panel._write(capture, data)
    with pytest.raises(ValueError, match="source changed"):
        panel._load(capture)


def test_no_candidate_stays_visible(tmp_path, monkeypatch):
    monkeypatch.setattr(
        msm.build,
        "model_missing_loop",
        lambda *a, **kw: dict(
            candidates=[],
            report=dict(
                accepted_candidate_indices=[],
                attempts=[dict(status="time_budget")],
                stop_reason="time_budget",
                software={},
            ),
        ),
    )
    data = recovery.run("1l2y", 7, "PATCHR", max_attempts=1, include_candidates=True)
    path = tmp_path / "capture.json"
    panel._write(path, data)
    result = panel._case(path, tmp_path / "case")
    assert result["status"] == "no_candidate"
    assert result["stop_reason"] == "time_budget"
    assert not result["proposals"]


def test_rejected_proposal_is_measured_with_identical_starts(
    capture, tmp_path, monkeypatch
):
    pytest.importorskip("openmm")
    recorda = pytest.importorskip("recorda")
    journal = tmp_path / "journal"
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(journal))
    case = tmp_path / "case"
    summary = panel._case(capture, case, steps=2)
    assert not summary["proposals"][0]["initially_admissible"]
    report = json.loads((case / "candidate-0.json").read_text())
    retained = report["source_to_prepared_atom_indices"]
    mobile = report["mobile_atom_indices"]
    particles = report["particle_to_atom"]
    assert len(retained) == 570 and len(mobile) == 26
    _, source, _, _ = recovery.prepare_case("1vii", 2)
    with np.load(case / "candidate-0.npz", allow_pickle=False) as xyz:
        assert set(xyz.files) == {"initial", "L-BFGS", "FIRE"}
        np.testing.assert_array_equal(xyz["initial"][retained], panel._xyz(source))
        for method in panel.METHODS:
            np.testing.assert_array_equal(
                xyz[method][retained], xyz["initial"][retained]
            )
            assert not np.array_equal(xyz[method][mobile], xyz["initial"][mobile])
            measurement = report["endpoints"][method]
            assert not measurement["within_force_tolerance"]
            assert measurement["mobile_rms_kj_mol_nm"] > panel.TARGET
            op = measurement["operations"]["minimize"]
            saved = recorda.inspect_operation(
                journal / op["journal"], op["operation_id"]
            )
            local = saved.operations[0]["outputs"]["local_model"]
            assert local["initial_positions_nm_sha256"] == panel._digest(
                xyz["initial"][particles]
            )
            assert local["final_positions_nm_sha256"] == panel._digest(
                xyz[method][particles]
            )
            assert local["system_sha256"] == report["model_identity"]["system_sha256"]
            for name in ("vdw", "protor"):
                g, m = (
                    measurement["sterics"][policy][name]
                    for policy in ("graph3", "model")
                )
                assert m["n_hits"] - m["n_modified"] == g["n_hits"]
                assert m["n_pairs_evaluated"] > g["n_pairs_evaluated"]
