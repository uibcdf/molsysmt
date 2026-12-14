"""Check the independent RMS stopping criterion and the paired benchmark evidence."""

import json
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from benchmarks import loop_refinement_panel as panel
from molsysmt import pyunitwizard as puw


def test_fire_provider_flag_is_not_the_force_rms():
    omt = pytest.importorskip("openmmtools")
    sample = panel._fire_control()
    assert sample["ndof"] == 12
    # This observation belongs to the measured upstream revision only.
    if (
        getattr(omt, "__git_revision__", None)
        == "f6fe77ad09a1122ffe87e29e5b76a4c2761b5be2"
    ):
        assert sample["flag"] >= 1
        assert sample["force_rms_kj_mol_nm"] == pytest.approx(20)
        assert sample["fmag"] / sample["ndof"] < sample["requested_kj_mol_nm"]
        assert sample["fmag"] / np.sqrt(sample["ndof"]) > sample["requested_kj_mol_nm"]


def test_integrators_use_only_mapped_mobile_forces_and_leave_the_model_intact():
    mm = pytest.importorskip("openmm")
    pytest.importorskip("openmmtools")
    native = msm.convert(
        msm.systems["Met-enkephalin"]["met_enkephalin.pdb"], selection=[0, 1, 2, 3]
    )
    start = np.array(
        [[0.1, 0.1, 0.1], [1.0, 1.0, 1.0], [-0.15, 0.0, 0.15], [2.0, 2.0, 2.0]]
    )
    native.structures.set_coordinates(value=puw.quantity(start[None], "nm"))
    system = mm.System()
    restraint = mm.CustomExternalForce("100*(x*x+y*y+z*z)")
    for i in range(len(start)):
        system.addParticle(12)
        restraint.addParticle(i, [])
    system.addForce(restraint)
    particles = np.array([3, 2, 0, 1])
    mobile = np.array([0, 2])
    results = list(panel._controls(native, {"system": system}, particles, mobile))
    assert [method for method, _, _ in results] == ["fire", "gradient_descent"]
    for _, candidate, report in results:
        xyz = panel.pilot._xyz(candidate)
        np.testing.assert_array_equal(xyz[[1, 3]], start[[1, 3]])
        rms = np.sqrt(np.mean((200 * xyz[mobile]) ** 2))
        assert rms == pytest.approx(report["integrator_force_rms_kj_mol_nm"])
        assert rms <= panel.TARGET and report["converged"]
        assert report["stop_reason"] == "force_tolerance"
    np.testing.assert_array_equal(panel.pilot._xyz(native), start)
    assert all(system.getParticleMass(i) == 12 * mm.unit.dalton for i in range(4))


def test_multichain_refusal_is_recorded_before_generation(tmp_path, monkeypatch):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))

    def unexpected(*args, **kwargs):
        pytest.fail("A single-chain bridge cannot submit a truncated structure.")

    monkeypatch.setattr(msm.build, "model_missing_loop", unexpected)
    row = panel._case("1atp", 2, 711, None, None, {}, {})
    assert row["status"] == "unavailable" and "7 chains" in row["reason"]
    assert "endpoints" not in row


def test_paired_receipts_account_for_the_whole_panel_and_keep_failures():
    data = Path(__file__).parents[1] / "data"
    raw = json.loads((data / "loop_refinement_panel_20261214.json").read_text())
    json.dumps(raw, allow_nan=False)
    rows = raw["cases"]
    expected = {
        (code, n, seed)
        for code, lengths in {
            "1vii": (2, 4, 7, 10),
            "1atp": (2, 4, 7, 10),
            "1l2y": (2, 4, 7),
        }.items()
        for n in lengths
        for seed in (711, 1729)
    }
    by_key = {(c["source"], c["length"], c["seed"]): c for c in rows}
    assert len(rows) == len(expected) and set(by_key) == expected
    for (code, length, seed), c in by_key.items():
        if code == "1atp":
            assert c["status"] == "unavailable" and "endpoints" not in c
            continue
        assert c["status"] == "evaluated" and c["fixed_coordinates_exact"]
        assert c["n_retained"] == c["n_fixed"]
        assert len(c["mobile_group_indices"]) == length
        points = c["endpoints"]
        assert set(points) == {
            "initial",
            "tmol",
            "openmm_200",
            "openmm_1000",
            "tmol_then_openmm_1000",
            "fire",
            "gradient_descent",
        }
        for method, point in points.items():
            if method in ("initial", "tmol"):
                continue
            field = (
                "converged"
                if method in ("fire", "gradient_descent")
                else "openmm_converged"
            )
            assert point[field] == (point["mobile_force_rms_kj_mol_nm"] <= 10)
            if field == "converged":
                assert (point["stop_reason"] == "force_tolerance") == point[field]
    pilot = json.loads((data / "tmol_refinement_20261214.json").read_text())
    replay = by_key[("1vii", 2, 711)]["endpoints"]
    for method, previous in pilot["cases"]["1vii"]["endpoints"].items():
        assert (
            replay[method]["coordinates_nm_sha256"] == previous["coordinates_nm_sha256"]
        )
        assert replay[method]["ca_status"] == previous["ca_status"]
    witness = by_key[("1vii", 4, 711)]["endpoints"]
    assert witness["fire"]["potential_kj_mol"] < witness["initial"]["potential_kj_mol"]
    assert (
        not witness["fire"]["converged"]
        and not witness["fire"]["passes_geometry_screen"]
    )
