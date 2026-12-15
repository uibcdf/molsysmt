"""Controls for the optional raw-coordinate capture and paired loop optimizer replay."""

import csv
import json
from io import StringIO

import numpy as np
import pytest

import molsysmt as msm
from benchmarks import loop_recovery as recovery
from benchmarks import paired_loop_minimization as panel
from devtools.scripts.paired_loop_table import export_table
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
    panel._write(
        tmp_path / "summary.json",
        dict(schema="molsysmt.paired_loop_minimization@1", cases=[result]),
    )
    out = StringIO()
    with pytest.raises(ValueError, match="No candidate"):
        export_table(tmp_path, out)
    assert not out.getvalue()


def test_rejected_proposal_is_measured_with_identical_starts(
    capture, tmp_path, monkeypatch
):
    pytest.importorskip("openmm")
    recorda = pytest.importorskip("recorda")
    journal = tmp_path / "journal"
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(journal))
    case = tmp_path / capture.stem
    summary = panel._case(capture, case, steps=2)
    assert not summary["proposals"][0]["initially_admissible"]
    report = json.loads((case / "candidate-0.json").read_text())
    panel._write(
        tmp_path / "summary.json",
        dict(schema="molsysmt.paired_loop_minimization@1", cases=[summary]),
    )
    table = StringIO()
    export_table(tmp_path, table)
    rows = list(csv.DictReader(StringIO(table.getvalue())))
    assert [row["method"] for row in rows] == ["initial", *panel.METHODS]
    for row in rows:
        point = report["endpoints"][row["method"]]
        assert float(row["energy_kj_mol"]) == point["energy_kj_mol"]
        assert row["output_sha256"] == point["coordinates_nm_sha256"]
        assert row["converged"] == "False"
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


def test_paired_december_receipt_keeps_rejections_and_rescues_separate():
    from collections import defaultdict
    from pathlib import Path

    path = Path(__file__).parents[1] / "data" / "paired_loop_minimization_20261214.csv"
    cases = defaultdict(dict)
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            key = (row["source"], int(row["length"]), row["engine"], int(row["seed"]))
            proposal = cases[key, int(row["candidate"])]
            assert row["method"] not in proposal
            proposal[row["method"]] = row
            force = float(row["force_rms_kj_mol_nm"])
            rmsd = float(row["rmsd_nm"])
            assert np.isfinite([force, rmsd, float(row["energy_kj_mol"])]).all()
            assert force >= 0 and rmsd >= 0
            assert row["converged"] == str(force <= panel.TARGET)
            assert row["recovered"] == str(row["geometry"] == "True" and rmsd <= 0.2)

    raw = {
        (name, length, engine, seed)
        for name, length in (("1vii", 2), ("1vii", 4), ("1vii", 7), ("1l2y", 7))
        for engine, seed in (("ProMod3", 0), ("PATCHR", 711), ("PATCHR", 1729))
    }
    assert {key for key, index in cases if index == 0} == raw
    rescues = {
        key
        for key in raw
        if key[2] == "PATCHR" and cases[key, 0]["initial"]["geometry"] == "False"
    }
    assert len(rescues) == 7
    assert set(cases) == {(key, 0) for key in raw} | {(key, 1) for key in rescues}
    for (key, index), proposal in cases.items():
        assert set(proposal) == {"initial", *panel.METHODS}
        start = proposal["initial"]["output_sha256"]
        assert len(bytes.fromhex(start)) == 32
        for row in proposal.values():
            assert row["parent"] == ("0" if index == 1 else "")
            assert row["input_sha256"] == cases[key, 0]["initial"]["input_sha256"]
            assert row["initial_sha256"] == start
            assert int(row["fixed"]) > 0 and int(row["mobile"]) > 0
            if row["method"] != "initial":
                assert row["output_sha256"] != start
    for method, recovered, converged in (
        ("initial", 4, 0),
        ("L-BFGS", 11, 12),
        ("FIRE", 10, 12),
    ):
        rows = [cases[key, 0][method] for key in raw]
        assert sum(r["recovered"] == "True" for r in rows) == recovered
        assert sum(r["converged"] == "True" for r in rows) == converged
        assert all(cases[key, 1][method]["recovered"] == "True" for key in rescues)
