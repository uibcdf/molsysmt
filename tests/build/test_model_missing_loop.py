"""Check provider execution, screening, and the finite attempt ledger."""

import subprocess

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError


@pytest.fixture
def observed_peptide():
    pytest.importorskip("openmm")
    pytest.importorskip("pdbfixer")
    complete = msm.build.build_peptide("AlaGlyVal")
    return msm.extract(complete, selection="group_index!=1")


def test_modelled_payload_assessment_and_source_are_separate(observed_peptide):
    before = puw.get_value(observed_peptide.structures.get_coordinates(), to_unit="nm")
    before = before.copy()
    gap = {(0, 1): ["GLY"]}
    outcome = msm.build.model_missing_loop(
        observed_peptide, gap, max_attempts=2, max_seconds=12, random_seed=711
    )
    report = outcome["report"]
    assert report["source_flank_group_indices"] == [0, 1]
    assert [row["seed"] for row in report["attempts"]] == [711, 712]
    assert report["stop_reason"] == "attempt_limit"
    assert report["software"]["pdbfixer"]
    assert report["software"]["openmm"]
    assert outcome["candidates"]
    for attempt in report["attempts"]:
        assert attempt["status"] in {"modelled", "duplicate"}
        assert 0 <= attempt["candidate_index"] < len(outcome["candidates"])
    for candidate in outcome["candidates"]:
        assessment = candidate["assessment"]
        geometry = assessment["geometry"]
        assert geometry["cn_distance"].shape == (2,)
        assert geometry["adjacent_angles"].shape == (2, 2)
        assert geometry["omega"].shape == (2,)
        assert len(geometry["clashes"]["clash_atom_pairs"]) == (
            assessment["environment_clashes"] + assessment["within_loop_clashes"]
        )
        assert assessment["passes_geometry_screen"] == bool(
            geometry["cn_distance_within_bounds"].all()
            and assessment["adjacent_angle_within_bounds"].all()
            and assessment["omega_planar"].all()
            and not len(geometry["clashes"]["clash_atom_pairs"])
        )
        assert (
            candidate["candidate_index"] in report["accepted_candidate_indices"]
        ) == assessment["passes_geometry_screen"]
        output = msm.build.add_missing_residues(
            observed_peptide, gap, candidate["residue_coordinates"]
        )
        assert output.topology.groups.group_name.tolist() == ["ALA", "GLY", "VAL"]
    np.testing.assert_array_equal(
        puw.get_value(observed_peptide.structures.get_coordinates(), to_unit="nm"),
        before,
    )


def test_worker_timeout_stops_the_attempt_sequence(observed_peptide, monkeypatch):
    calls = []

    def expire(command, **options):
        calls.append(options["timeout"])
        raise subprocess.TimeoutExpired(command, options["timeout"])

    monkeypatch.setattr(subprocess, "run", expire)
    outcome = msm.build.model_missing_loop(
        observed_peptide, {(0, 1): ["GLY"]}, max_attempts=4, max_seconds=3.0
    )
    assert len(calls) == 1 and 0 < calls[0] < 3.0
    assert outcome["candidates"] == []
    assert outcome["report"]["accepted_candidate_indices"] == []
    assert outcome["report"]["stop_reason"] == "time_budget"
    assert [row["status"] for row in outcome["report"]["attempts"]] == ["time_budget"]


def test_short_trp_cage_gap_has_a_passing_candidate(observed_peptide):
    complete = msm.convert(
        msm.systems["Trp-Cage"]["1l2y.bcif.gz"], structure_indices=[0]
    )
    observed = msm.extract(complete, selection="group_index!=8")
    gap = {(0, 8): [complete.topology.groups.group_name.iat[8]]}
    outcome = msm.build.model_missing_loop(
        observed, gap, max_attempts=1, max_seconds=12, random_seed=711
    )
    assert outcome["report"]["accepted_candidate_indices"] == [0]
    candidate = outcome["candidates"][0]["assessment"]
    assert candidate["environment_clashes"] == candidate["within_loop_clashes"] == 0
    assert candidate["geometry"]["cn_distance_within_bounds"].tolist() == [True, True]


def test_terminal_requests_and_invalid_budgets_fail_before_provider_execution(
    observed_peptide,
):
    with pytest.raises(ArgumentError, match="both sides"):
        msm.build.model_missing_loop(observed_peptide, {(0, 0): ["GLY"]})
    for budget in ({"max_attempts": 0}, {"max_seconds": float("nan")}):
        with pytest.raises(ArgumentError):
            msm.build.model_missing_loop(observed_peptide, {(0, 1): ["GLY"]}, **budget)
