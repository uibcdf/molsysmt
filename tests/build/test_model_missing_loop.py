"""Check provider execution, screening, and the finite attempt ledger."""

import json
import subprocess
import sys
from hashlib import sha256
from inspect import Parameter, signature
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, LibraryNotFoundError
from molsysmt.build._loop_modeling import _assess


def test_loop_modeling_accepts_the_optional_refinement_keyword():
    required = [
        Parameter(name, Parameter.POSITIONAL_OR_KEYWORD)
        for name in ("molecular_system", "missing_residues")
    ]
    defaults = {
        "detection_report": None,
        "engine": "PDBFixer",
        "max_attempts": 3,
        "max_seconds": 60.0,
        "random_seed": 0,
        "clash_distance": "0.18 nm",
        "refinement": None,
        "skip_digestion": False,
    }
    expected = required + [
        Parameter(name, Parameter.KEYWORD_ONLY, default=default)
        for name, default in defaults.items()
    ]
    assert list(signature(msm.build.model_missing_loop).parameters.values()) == expected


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
            and not len(assessment["non_l_alpha_carbon_group_indices"])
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


def test_short_trp_cage_gap_rejects_inverted_pdbfixer_candidate(observed_peptide):
    complete = msm.convert(
        msm.systems["Trp-Cage"]["1l2y.bcif.gz"], structure_indices=[0]
    )
    observed = msm.extract(complete, selection="group_index!=8")
    gap = {(0, 8): [complete.topology.groups.group_name.iat[8]]}
    outcome = msm.build.model_missing_loop(
        observed, gap, max_attempts=1, max_seconds=12, random_seed=711
    )
    assert outcome["report"]["accepted_candidate_indices"] == []
    candidate = outcome["candidates"][0]["assessment"]
    assert candidate["environment_clashes"] == candidate["within_loop_clashes"] == 0
    assert candidate["geometry"]["cn_distance_within_bounds"].tolist() == [True, True]
    assert (
        candidate["adjacent_angle_within_bounds"].all()
        and candidate["omega_planar"].all()
    )
    assert candidate["non_l_alpha_carbon_group_indices"].tolist() == [8]


def test_terminal_requests_and_invalid_budgets_fail_before_provider_execution(
    observed_peptide,
):
    with pytest.raises(ArgumentError, match="both sides"):
        msm.build.model_missing_loop(observed_peptide, {(0, 0): ["GLY"]})
    for budget in ({"max_attempts": 0}, {"max_seconds": float("nan")}):
        with pytest.raises(ArgumentError):
            msm.build.model_missing_loop(observed_peptide, {(0, 1): ["GLY"]}, **budget)


@pytest.fixture
def promod3_control():
    reference = msm.convert(
        msm.systems["Trp-Cage"]["1l2y.bcif.gz"], structure_indices=[0]
    )
    source = msm.extract(reference, selection="group_index!=8")
    gap = {(0, 8): [reference.topology.groups.group_name.iat[8]]}
    indices = msm.select(reference, selection='group_index==8 and atom_type!="H"')
    names = reference.topology.atoms.atom_name.iloc[indices]
    xyz = puw.get_value(reference.structures.coordinates, to_unit="angstrom")[0]
    points = dict(zip(names, xyz[indices].tolist(), strict=True))
    return source, gap, points


@pytest.mark.parametrize("normal_multiplier", [0.0, -1.0])
def test_loop_screen_rejects_coplanar_and_inverted_alpha_carbons(
    promod3_control, normal_multiplier
):
    source, gap, points = promod3_control
    key = next(iter(gap))

    def assess():
        payload = {
            key: [
                {
                    name: puw.quantity(point, "angstrom")
                    for name, point in points.items()
                }
            ]
        }
        return _assess(source, gap, None, payload, puw.quantity(0.2, "nm"))

    initial = assess()
    assert initial["passes_geometry_screen"]
    ca, n, c, cb = (np.asarray(points[name]) for name in ("CA", "N", "C", "CB"))
    normal = np.cross(n - ca, c - ca)
    normal /= np.linalg.norm(normal)
    points["CB"] = cb + (normal_multiplier - 1) * np.dot(cb - ca, normal) * normal
    changed = assess()
    np.testing.assert_array_equal(
        changed["geometry"]["omega"], initial["geometry"]["omega"]
    )
    assert changed["non_l_alpha_carbon_group_indices"].tolist() == [key[1]]
    assert not changed["passes_geometry_screen"]


@pytest.fixture
def loop_provider_availability(monkeypatch):
    from depdigest.core import checker

    installed = checker.is_installed
    providers = {"promod3", "ost", "boltz.patchr_cli"}

    def set_missing(*missing):
        def available(name):
            return name not in missing if name in providers else installed(name)

        monkeypatch.setattr(checker, "is_installed", available)

    set_missing()
    return set_missing


@pytest.mark.parametrize(
    "engine, missing, hint",
    [
        ("ProMod3", "promod3", "conda install -c bioconda promod3"),
        ("ProMod3", "ost", "conda install -c bioconda openstructure"),
        ("PATCHR", "boltz.patchr_cli", "boltz.patchr_cli"),
    ],
)
def test_optional_loop_engine_is_checked_before_launch(
    promod3_control, loop_provider_availability, monkeypatch, engine, missing, hint
):
    if engine == "PATCHR":
        pytest.importorskip("Bio")
    source, gap, _ = promod3_control
    loop_provider_availability(missing)

    def unexpected_worker(*args, **kwargs):
        pytest.fail("An unavailable engine should not start a subprocess.")

    monkeypatch.setattr(subprocess, "run", unexpected_worker)
    with pytest.raises(LibraryNotFoundError, match=hint):
        msm.build.model_missing_loop(source, gap, engine=engine)


def test_loop_api_uses_the_current_environment():
    assert "engine_python" not in signature(msm.build.model_missing_loop).parameters


def test_promod3_uses_current_interpreter_and_reports_fragment_provenance(
    promod3_control, monkeypatch, loop_provider_availability
):
    source, gap, points = promod3_control
    before = source.structures.coordinates.copy()
    active = puw.get_value(before, to_unit="nm")[0, 0]
    source.structures.alternate_location = [
        {
            0: {
                "location_id": ["A", "B"],
                "coordinates": puw.quantity(np.asarray([active, active + 0.02]), "nm"),
                "occupancy": np.asarray([0.25, 0.75]),
                "b_factor": puw.quantity(np.zeros(2), "nm**2"),
            }
        }
    ]

    def run(command, **options):
        assert command[:2] == [sys.executable, "-I"]
        assert command[-2:] == ["--limit", "2"]
        assert 0 < options["timeout"] < 10
        assert options["env"]["OMP_NUM_THREADS"] == "1"
        assert options["env"]["PM3_OPENMM_CPU_THREADS"] == "1"
        plan_path = Path(command[3]) / "plan.json"
        plan = json.loads(plan_path.read_text())
        assert plan["template_sequence"].count("-") == 1
        assert all(
            line[16] == " "
            for line in (plan_path.parent / "observed.pdb").read_text().splitlines()
            if line.startswith("ATOM")
        )
        donor = {"structure_id": "control", "chain_name": "A"}
        rows = [
            {
                "candidate_id": i,
                "fragment_info": donor,
                "residue_coordinates_angstrom": [points],
            }
            for i in (4, 9)
        ]
        Path(command[4]).write_text(
            json.dumps(
                {
                    "schema": "molsysmt.promod3_loop_candidates@1",
                    "plan_sha256": sha256(plan_path.read_bytes()).hexdigest(),
                    "packages": [{"name": "promod3", "version": "3.7.1"}],
                    "database_sha256": {"frag_db.dat": "control"},
                    "candidates": rows,
                }
            )
        )
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", run)
    result = msm.build.model_missing_loop(
        source,
        gap,
        engine="ProMod3",
        max_attempts=2,
        max_seconds=10,
    )
    report = result["report"]
    assert report["provider_route"] == "current_environment_subprocess"
    assert report["software"]["promod3"] == "3.7.1"
    assert report["provider_input"]["environment_n_atoms"] == source.get_n_atoms()
    assert report["provider_search"]["database_sha256"]["frag_db.dat"] == "control"
    assert [row["status"] for row in report["attempts"]] == ["modelled", "duplicate"]
    assert all(row["seed"] is None for row in report["attempts"])
    assert report["attempts"][0]["fragment_info"]["structure_id"] == "control"
    assert report["accepted_candidate_indices"] == [0]
    assert source.structures.alternate_location[0][0]["location_id"] == ["A", "B"]
    assert any(
        item["id"] == "software:promod3:3.7.1"
        for item in report["attribution"]["items"]
    )
    (candidate,) = result["candidates"]
    (residue,) = candidate["residue_coordinates"][next(iter(gap))]
    for name, coordinates in residue.items():
        np.testing.assert_allclose(
            puw.get_value(coordinates, to_unit="angstrom"), points[name]
        )
    np.testing.assert_array_equal(
        puw.get_value(source.structures.coordinates, to_unit="nm"),
        puw.get_value(before, to_unit="nm"),
    )


@pytest.mark.parametrize(
    "failure", ["time_budget", "provider_error", "missing_library"]
)
def test_promod3_distinguishes_worker_failures(
    promod3_control, monkeypatch, loop_provider_availability, failure
):
    source, gap, _ = promod3_control

    def run(command, **options):
        if failure == "time_budget":
            raise subprocess.TimeoutExpired(command, options["timeout"])
        if failure == "missing_library":
            Path(command[4]).write_text(
                '{"status":"missing_library","library":"promod3"}'
            )
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", run)
    options = {"engine": "ProMod3"}
    if failure == "missing_library":
        with pytest.raises(
            LibraryNotFoundError, match="Conda environment running MolSysMT"
        ):
            msm.build.model_missing_loop(source, gap, **options)
    else:
        result = msm.build.model_missing_loop(source, gap, **options)
        assert result["candidates"] == []
        assert result["report"]["stop_reason"] == failure
        assert [row["status"] for row in result["report"]["attempts"]] == [failure]


def test_promod3_conda_provenance_matches_package_name(tmp_path, monkeypatch):
    from molsysmt.build import _promod3_loop_worker

    metadata = tmp_path / "conda-meta"
    metadata.mkdir()
    python = {"name": "python", "version": "3.12.16", "build": "cpython"}
    for record in (python, {"name": "python-dateutil", "version": "4.0", "build": "0"}):
        name, version, build = (record[key] for key in ("name", "version", "build"))
        (metadata / f"{name}-{version}-{build}.json").write_text(json.dumps(record))

    monkeypatch.setattr(_promod3_loop_worker, "sys", SimpleNamespace(prefix=tmp_path))
    assert _promod3_loop_worker.package("python") == python


def test_deterministic_promod3_rejects_a_seed(
    promod3_control, loop_provider_availability
):
    source, gap, _ = promod3_control
    with pytest.raises(ArgumentError, match="uses no seed"):
        msm.build.model_missing_loop(source, gap, engine="ProMod3", random_seed=7)


def test_patchr_masks_the_requested_position_in_a_repeated_sequence(tmp_path):
    gemmi = pytest.importorskip("gemmi")
    from molsysmt.build._patchr_loop import stage
    from molsysmt.build._patchr_loop_worker import _write_input

    complete = msm.build.build_peptide("GlyGlyGlyGly")
    source = msm.extract(complete, selection="group_index!=1")
    plan = stage(tmp_path, source, 0, 1, ["GLY"])
    assert plan["template_sequence"] == "G-GG"
    input_path, modifications = _write_input(tmp_path, plan)
    assert modifications == {}
    args = json.loads(input_path.read_text())
    assert args["sequences"] == [
        {"protein": {"id": "A", "sequence": "GGGG", "msa": "empty"}}
    ]
    block = gemmi.cif.read(str(tmp_path / "template.cif")).sole_block()
    assert set(block.find_values("_atom_site.label_seq_id")) == {"1", "3", "4"}
    assert set(block.find_values("_atom_site.label_asym_id")) == set(
        args["templates"][0]["template_id"]
    )
    assert len(block.find_values("_atom_site.id")) == len(
        plan["export_atom_to_source_atom_indices"]
    )


def test_patchr_staging_preserves_observed_modified_residues_of_1atp(tmp_path):
    gemmi = pytest.importorskip("gemmi")
    from runpy import run_path

    from molsysmt.build._patchr_loop import stage
    from molsysmt.build._patchr_loop_worker import _write_input

    benchmark = Path(__file__).resolve().parents[2] / "benchmarks" / "loop_recovery.py"
    _, source, gaps, start = run_path(str(benchmark))["prepare_case"]("1atp", 2)
    plan = stage(tmp_path, source, 0, start, gaps[(0, start)])
    input_path, modifications = _write_input(tmp_path, plan)
    assert modifications == {183: "TPO", 324: "SEP"}
    target = json.loads(input_path.read_text())["sequences"][0]["protein"]
    assert target["sequence"][182] == "T"
    assert target["sequence"][323] == "S"
    assert target["modifications"] == [
        {"position": 183, "ccd": "TPO"},
        {"position": 324, "ccd": "SEP"},
    ]

    block = gemmi.cif.read(str(tmp_path / "template.cif")).sole_block()
    names = dict(block.find(["_entity_poly_seq.num", "_entity_poly_seq.mon_id"]))
    assert {position: names[position] for position in ("183", "324")} == {
        "183": "TPO",
        "324": "SEP",
    }
    sites = {
        (position, name)
        for position, name in block.find(
            ["_atom_site.label_seq_id", "_atom_site.label_comp_id"]
        )
    }
    assert ("183", "TPO") in sites
    assert ("324", "SEP") in sites
    assert not {str(start + 1), str(start + 2)} & {position for position, _ in sites}

    plan["template_group_names"][plan["template_group_names"].index("TPO")] = "THR"
    with pytest.raises(
        ValueError, match="PDB export changed the residue identity at position 183"
    ):
        _write_input(tmp_path, plan)


@pytest.mark.parametrize("preserves_ccd", [True, False])
def test_patchr_candidate_must_keep_requested_modified_component(
    tmp_path, preserves_ccd
):
    gemmi = pytest.importorskip("gemmi")
    from molsysmt.build._patchr_loop_worker import _read_candidate

    predictions = tmp_path / "predictions"
    predictions.mkdir()
    pdb = predictions / "gap_model_0.pdb"
    source = msm.build.build_peptide("ThrGlySer")
    msm.convert(source, to_form=str(pdb))
    structure = gemmi.read_structure(str(pdb))
    chain = structure[0][0]
    chain.name = "A"
    if preserves_ccd:
        chain[0].name = "TPO"
    chain[2].name = "SEP"
    structure.write_pdb(str(pdb))
    structure.make_mmcif_document().write_file(str(predictions / "gap_model_0.cif"))
    np.savez(predictions / "plddt_gap_model_0.npz", plddt=[0.8, 0.7, 0.9])
    (predictions / "confidence_gap_model_0.json").write_text(
        '{"confidence_score":0.75}', encoding="utf-8"
    )

    if preserves_ccd:
        result = _read_candidate(predictions, tmp_path, 0, "TGS", {1: "TPO", 3: "SEP"})
        assert result["status"] == "modelled"
        assert result["plddt"] == [80.0, 70.0, 90.0]
        candidate = gemmi.read_structure(str(tmp_path / "candidate-0.pdb"))
        assert [group.name for group in candidate[0][0]] == ["TPO", "GLY", "SEP"]
    else:
        with pytest.raises(
            ValueError, match="does not preserve the requested residue identities"
        ):
            _read_candidate(predictions, tmp_path, 0, "TGS", {1: "TPO", 3: "SEP"})
        assert pdb.is_file()


def test_patchr_transfers_ranked_proposals_and_preserves_observed_atoms(
    promod3_control, monkeypatch, loop_provider_availability
):
    pytest.importorskip("Bio")
    source, gap, _ = promod3_control
    reference = msm.convert(
        msm.systems["Trp-Cage"]["1l2y.bcif.gz"], structure_indices=[0]
    )
    before = puw.get_value(source.structures.coordinates, to_unit="nm").copy()

    def run(command, **options):
        assert command[:2] == [sys.executable, "-I"]
        assert command[-4:] == ["--limit", "3", "--seed", "19"]
        assert 0 < options["timeout"] < 12
        directory = Path(command[3])
        raw_plan = (directory / "plan.json").read_bytes()
        plan = json.loads(raw_plan)
        assert plan["schema"] == "molsysmt.patchr_loop_input@1"
        assert plan["template_sequence"][8] == "-"
        rows = []
        for rank in range(3):
            pdb = directory / f"candidate-{rank}.pdb"
            donor = reference.copy()
            if rank == 0:
                coords = puw.get_value(
                    donor.structures.coordinates, to_unit="nm"
                ).copy()
                coords[:, msm.select(donor, selection="group_index==8"), 0] += 0.25
                donor.structures.set_coordinates(value=puw.quantity(coords, "nm"))
            msm.convert(donor, to_form=str(pdb))
            rows.append(
                {
                    "rank": rank,
                    "status": "modelled",
                    "modelcif_sha256": str(rank) * 64,
                    "pdb_sha256": sha256(pdb.read_bytes()).hexdigest(),
                    "confidence_score": 0.9 - 0.05 * rank,
                    "plddt": [80.0] * len(plan["model_sequence"]),
                }
            )
        (directory / "candidate-1.pdb").write_bytes(b"mismatched file")
        Path(command[4]).write_text(
            json.dumps(
                {
                    "schema": "molsysmt.patchr_loop_candidates@1",
                    "plan_sha256": sha256(raw_plan).hexdigest(),
                    "packages": {"patchr": "1.0.0"},
                    "candidates": rows,
                }
            )
        )
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", run)
    result = msm.build.model_missing_loop(
        source,
        gap,
        engine="patchr",
        max_attempts=3,
        max_seconds=12,
        random_seed=19,
    )
    report = result["report"]
    assert report["platform"] == "CUDA"
    assert report["provider_route"] == "current_environment_subprocess"
    assert [attempt["rank"] for attempt in report["attempts"]] == [0, 1, 2]
    assert [attempt["status"] for attempt in report["attempts"]] == [
        "modelled",
        "invalid_provider_candidate",
        "modelled",
    ]
    assert not result["candidates"][0]["assessment"]["passes_geometry_screen"]
    assert report["accepted_candidate_indices"] == [1]
    assert (
        report["attempts"][2]["template_transfer"]["confidence"]["plddt"].tolist()
        == [80.0] * 5
    )
    assert any(
        item["id"] == "software:patchr:1.0.0" for item in report["attribution"]["items"]
    )
    from molsysmt.topology._sequence import biopython_reference

    bio_reference = biopython_reference(report["software"]["biopython"])
    assert bio_reference in report["attribution"]["items"]
    assembled = msm.build.add_missing_residues(
        source, gap, result["candidates"][1]["residue_coordinates"], return_report=True
    )
    mapping = assembled["report"]["atom_map"]["source_to_output_atom_indices"]
    assert (mapping >= 0).all()
    np.testing.assert_array_equal(
        puw.get_value(
            assembled["molecular_system"].structures.coordinates, to_unit="nm"
        )[:, mapping],
        before,
    )
    np.testing.assert_array_equal(
        puw.get_value(source.structures.coordinates, to_unit="nm"), before
    )


@pytest.mark.parametrize(
    "scenario", ["raw", "rescued", "timeout", "late_raw", "late_refined"]
)
def test_patchr_openmm_rescue_shares_the_deadline_and_keeps_raw_candidates(
    promod3_control, monkeypatch, loop_provider_availability, scenario
):
    pytest.importorskip("Bio")
    pytest.importorskip("openmm")
    from molsysmt.build import _loop_modeling, _loop_refinement, _patchr_loop

    source, gap, points = promod3_control
    before = puw.get_value(source.structures.coordinates, to_unit="nm").copy()
    now = [20.0]
    monkeypatch.setattr(_loop_modeling, "monotonic", lambda: now[0])
    shifted = {
        name: (np.asarray(point) + [2.5, 0, 0]).tolist()
        for name, point in points.items()
    }
    raw = points if scenario in {"raw", "late_raw"} else shifted

    def attempts(*args, **kwargs):
        now[0] += 2.0
        yield {"status": "modelled", "coordinate_unit": "angstrom", "residues": [raw]}

    monkeypatch.setattr(_patchr_loop, "stage", lambda *args: {})
    monkeypatch.setattr(_patchr_loop, "attempts", attempts)

    def refine(assembled, correspondence, geometry, directory, deadline):
        assert deadline == 28.0 and now[0] == 22.0
        assert scenario in {"rescued", "timeout", "late_refined"}
        if scenario == "timeout":
            return {"status": "time_budget"}
        atoms = assembled.topology.atoms.iloc[correspondence["generated_atom_indices"]]
        return {
            "status": "refined",
            "coordinates_nm": np.asarray([points[name] for name in atoms.atom_name])
            / 10,
            "software": {"openmm": "8.6.1"},
            "minimizer_stop_reason": "iteration_budget",
            "minimizer_converged": False,
            "minimizer_force_rms": 12.0,
            "minimizer_force_tolerance": 10.0,
            "minimizer_force_unit": "kJ/(mol*nm)",
        }

    monkeypatch.setattr(_loop_refinement, "run_refinement", refine)

    if scenario in {"late_raw", "late_refined"}:
        assessments = []

        def assess(*args):
            result = _assess(*args)
            assessments.append(result)
            if scenario == "late_raw" or len(assessments) == 2:
                now[0] = 28.0
            return result

        monkeypatch.setattr(_loop_modeling, "_assess", assess)

    result = msm.build.model_missing_loop(
        source, gap, engine="PATCHR", refinement="openmm", max_attempts=1, max_seconds=8
    )
    report = result["report"]
    ledger = report["refinement"]
    if scenario == "raw":
        assert report["accepted_candidate_indices"] == [0]
        assert ledger["status"] == "raw_candidate_accepted"
        assert ledger["attempts"] == []
    elif scenario == "late_raw":
        assert report["accepted_candidate_indices"] == []
        assert result["candidates"] == []
        assert ledger["status"] == report["stop_reason"] == "time_budget"
    else:
        assert not result["candidates"][0]["assessment"]["passes_geometry_screen"]
        assert report["attempts"][0]["candidate_index"] == 0
        assert ledger["attempts"][0]["source_candidate_index"] == 0
        if scenario in {"timeout", "late_refined"}:
            assert report["accepted_candidate_indices"] == []
            assert len(result["candidates"]) == 1
            assert ledger["status"] == report["stop_reason"] == "time_budget"
        else:
            assert report["accepted_candidate_indices"] == [1]
            assert ledger["status"] == "accepted"
            attempt = ledger["attempts"][0]
            assert attempt["minimizer_stop_reason"] == "iteration_budget"
            assert attempt["minimizer_converged"] is False
            assert attempt["minimizer_force_rms"] > attempt["minimizer_force_tolerance"]
            assert attempt["minimizer_force_unit"] == "kJ/(mol*nm)"
            role = result["candidates"][1]
            assert role["refinement_of_candidate_index"] == 0
            assert role["attempt_index"] == 0
            assert report["software"]["openmm"] == "8.6.1"
            output = msm.build.add_missing_residues(
                source, gap, role["residue_coordinates"], return_report=True
            )
            indices = output["report"]["atom_map"]["source_to_output_atom_indices"]
            coordinates = puw.get_value(
                output["molecular_system"].structures.coordinates, to_unit="nm"
            )
            assert coordinates[:, indices].tobytes() == before.tobytes()
    assert (
        puw.get_value(source.structures.coordinates, to_unit="nm").tobytes()
        == before.tobytes()
    )


def test_openmm_rescue_worker_does_not_use_the_ambient_platform(
    promod3_control, tmp_path, monkeypatch
):
    import os
    from time import monotonic

    pytest.importorskip("openmm")
    from molsysmt.build._loop_modeling import _graft
    from molsysmt.build._loop_refinement import run_refinement

    source, gap, points = promod3_control
    key = next(iter(gap))
    payload = {
        key: [{name: puw.quantity(point, "angstrom") for name, point in points.items()}]
    }
    assembled, correspondence = _graft(source, gap, None, payload)
    geometry = _assess(source, gap, None, payload, puw.quantity(0.18, "nm"))["geometry"]
    monkeypatch.setenv("OPENMM_DEFAULT_PLATFORM", "UnknownAmbientPlatform")
    result = run_refinement(
        assembled, correspondence, geometry, tmp_path / "refinement", monotonic() + 20
    )
    assert result["status"] == "refined", result
    assert result["coordinates_nm"].shape == (len(points), 3)
    assert result["minimizer_force_unit"] == "kJ/(mol*nm)"
    assert result["minimizer_force_tolerance"] == 10.0
    assert np.isfinite(result["minimizer_force_rms"])
    assert result["minimizer_converged"] == (
        result["minimizer_force_rms"] <= result["minimizer_force_tolerance"]
    )
    assert os.environ["OPENMM_DEFAULT_PLATFORM"] == "UnknownAmbientPlatform"


def test_patchr_openmm_dependency_is_opt_in(
    promod3_control, monkeypatch, loop_provider_availability
):
    pytest.importorskip("Bio")
    from depdigest.core import checker

    from molsysmt.build import _patchr_loop

    source, gap, _ = promod3_control
    installed = checker.is_installed
    monkeypatch.setattr(
        checker, "is_installed", lambda name: name != "openmm" and installed(name)
    )
    monkeypatch.setattr(_patchr_loop, "stage", lambda *args: {})
    monkeypatch.setattr(_patchr_loop, "attempts", lambda *args, **kwargs: iter(()))
    raw = msm.build.model_missing_loop(source, gap, engine="PATCHR")
    assert "refinement" not in raw["report"]
    with pytest.raises(LibraryNotFoundError, match="openmm"):
        msm.build.model_missing_loop(source, gap, engine="PATCHR", refinement="OpenMM")


@pytest.mark.parametrize(
    "failure",
    [
        "time_budget",
        "provider_unavailable",
        "provider_assets_unavailable",
        "bad_plan",
        "missing_library",
    ],
)
def test_patchr_reports_requested_provider_failures(
    promod3_control, monkeypatch, loop_provider_availability, failure
):
    pytest.importorskip("Bio")
    source, gap, _ = promod3_control
    calls = []

    def run(command, **options):
        calls.append(command)
        assert command[-2:] == ["--seed", "0"]
        if failure == "time_budget":
            raise subprocess.TimeoutExpired(command, options["timeout"])
        response = {"status": failure, "message": "PATCHR test diagnostic"}
        if failure == "bad_plan":
            response = {
                "schema": "molsysmt.patchr_loop_candidates@1",
                "plan_sha256": "wrong",
                "packages": {"patchr": "1.0.0"},
                "candidates": [],
            }
        Path(command[4]).write_text(json.dumps(response))
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", run)
    options = {"engine": "PATCHR"}
    if failure == "missing_library":
        with pytest.raises(LibraryNotFoundError, match="studio-v1.2.7"):
            msm.build.model_missing_loop(source, gap, **options)
    else:
        result = msm.build.model_missing_loop(source, gap, **options)
        expected = "provider_error" if failure == "bad_plan" else failure
        assert result["candidates"] == []
        assert result["report"]["accepted_candidate_indices"] == []
        assert result["report"]["stop_reason"] == expected
        assert [item["status"] for item in result["report"]["attempts"]] == [expected]
    assert len(calls) == 1
    assert Path(calls[0][2]).name == "_patchr_loop_worker.py"


def test_patchr_validates_seed(promod3_control, loop_provider_availability):
    pytest.importorskip("Bio")
    source, gap, _ = promod3_control
    with pytest.raises(ArgumentError, match="PATCHR seed"):
        msm.build.model_missing_loop(source, gap, engine="PATCHR", random_seed=2**32)
