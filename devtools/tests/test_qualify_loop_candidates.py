"""Checking file transport and original-system assessment for loop benchmarks."""

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import molsysmt as msm
from devtools.scripts import qualify_loop_candidates as bench
from devtools.scripts.qualify_loop_refinement import (
    CA_VOLUME_STIFFNESS,
    OBSTACLE_DISTANCE_NM,
    OBSTACLE_STIFFNESS,
    OMEGA_STIFFNESS,
    add_ca_volume_restraints,
    add_fixed_obstacles,
    add_omega_restraints,
    diagnose,
    prepare,
)
from devtools.scripts.qualify_loop_refinement import (
    main as refine_main,
)
from molsysmt.build import _promod3_loop_worker


def test_promod3_conda_provenance_matches_package_name(tmp_path, monkeypatch):
    metadata = tmp_path / "conda-meta"
    metadata.mkdir()
    python = {"name": "python", "version": "3.12.16", "build": "cpython"}
    for record in (python, {"name": "python-dateutil", "version": "4.0", "build": "0"}):
        name, version, build = (record[key] for key in ("name", "version", "build"))
        (metadata / f"{name}-{version}-{build}.json").write_text(json.dumps(record))

    monkeypatch.setattr(_promod3_loop_worker, "sys", SimpleNamespace(prefix=tmp_path))
    assert _promod3_loop_worker.package("python") == python


def test_recorded_promod3_candidate_is_assessed_in_the_original_context(
    tmp_path, monkeypatch
):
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

    diagnostic = tmp_path / "diagnosis.json"
    monkeypatch.setattr(
        "sys.argv", ["qualify_loop_refinement", str(output), str(diagnostic)]
    )
    refine_main()
    (ranked,) = json.loads(diagnostic.read_text())["ranked_candidates"]
    assert ranked["candidate_id"] == 28
    assert all(ranked["junctions_within_cn_bounds"])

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


def test_pdbfixer_benchmark_only_submits_observed_geometry(tmp_path, monkeypatch):
    directory = tmp_path / "short_control"
    bench.stage("trp-cage-1", directory)
    _, observed, gaps, _, reference, withheld = bench.load_case("trp-cage-1")
    key = next(iter(gaps))
    indices = msm.select(
        reference, selection=f'group_index=={withheld[0]} and atom_type!="H"'
    )
    atoms = reference.topology.atoms.atom_name.iloc[indices]
    puw = msm.pyunitwizard
    original = puw.get_value(observed.structures.coordinates, to_unit="nm")
    whole = puw.get_value(reference.structures.coordinates, to_unit="pm")[0]
    residue = {
        name: puw.quantity(whole[index], "pm")
        for name, index in zip(atoms, indices, strict=True)
    }

    def generate(system, missing, **options):
        np.testing.assert_array_equal(
            puw.get_value(system.structures.coordinates, to_unit="nm"), original
        )
        assert missing == gaps
        assert options == {
            "detection_report": None,
            "engine": "PDBFixer",
            "max_attempts": 1,
            "max_seconds": 5.0,
            "random_seed": 711,
        }
        return {
            "candidates": [
                {
                    "candidate_index": 0,
                    "attempt_index": 0,
                    "residue_coordinates": {key: [residue]},
                }
            ],
            "report": {
                "engine": "PDBFixer",
                "method": "addMissingAtoms",
                "software": {"pdbfixer": "control"},
                "platform": "CPU",
                "max_attempts": 1,
                "max_seconds": 5.0,
                "elapsed_seconds": 0.2,
                "random_seed": 711,
                "attempts": [{"seed": 711, "status": "modelled"}],
                "stop_reason": "attempt_limit",
            },
        }

    monkeypatch.setattr(msm.build, "model_missing_loop", generate)
    batch = bench.pdbfixer_batch(directory, None, 1, 5.0, 711)
    assert batch["candidates"][0]["seed"] == 711
    output = tmp_path / "assessed.json"
    assert bench.assess(directory, batch, output) == 0
    result = json.loads(output.read_text())["candidates"][0]
    assert result["backbone_rmsd_angstrom"] < 1e-10
    assert result["retained_atoms"] == observed.topology.n_atoms

    row = batch["candidates"][0]
    normal = diagnose(observed, gaps, None, [row], check_standard_l=True)
    assert normal[0]["non_l_alpha_carbons"] == 0

    atoms = row["residue_coordinates_angstrom"][0]
    n, ca, c, cb = (np.asarray(atoms[name]) for name in ("N", "CA", "C", "CB"))
    unit_normal = np.cross(n - ca, c - ca)
    unit_normal /= np.linalg.norm(unit_normal)
    atoms["CB"] = (cb - 2 * np.dot(cb - ca, unit_normal) * unit_normal).tolist()
    inverted = diagnose(observed, gaps, None, [row], check_standard_l=True)
    assert inverted[0]["non_l_alpha_carbons"] == 1


def test_refinement_repairs_the_mechanical_copy_without_moving_observed_atoms():
    pytest.importorskip("openmm")
    complete = msm.build.build_peptide("AlaGlyVal")
    assembled = msm.extract(complete, selection='atom_name!="OXT"')
    puw = msm.pyunitwizard
    before = puw.get_value(assembled.structures.coordinates, to_unit="nm").copy()
    generated = msm.select(assembled, selection="group_index==1")

    prepared = prepare(assembled, generated, complete_fixed_termini=True)

    (terminal,) = [atom for atom in prepared["topology"].atoms() if atom.name == "OXT"]
    assert terminal.residue.index == 2
    assert terminal.index not in prepared["atom_to_particle"]
    assert prepared["completed_fixed_atoms"] > 0
    np.testing.assert_array_equal(
        prepared["coordinates_nm"][prepared["atom_to_particle"]], before[0]
    )
    np.testing.assert_array_equal(
        puw.get_value(assembled.structures.coordinates, to_unit="nm"), before
    )


@pytest.mark.parametrize("initial_omega", [0.1, np.pi - 0.1])
def test_omega_restraint_preserves_the_nearer_cis_or_trans_plane(initial_omega):
    mm = pytest.importorskip("openmm")
    system = mm.System()
    for _ in range(4):
        system.addParticle(1.0)
    add_omega_restraints(
        system,
        np.arange(4),
        {"atom_quartets": np.array([[0, 1, 2, 3]]), "omega": [initial_omega]},
    )
    integrator = mm.VerletIntegrator(0.001)
    context = mm.Context(system, integrator, mm.Platform.getPlatformByName("Reference"))
    xyz = np.array([[0, 0.1, 0], [0, 0, 0], [0.1, 0, 0], [0.1, 0.1, 0]])
    if initial_omega > np.pi / 2:
        xyz[-1, 1] *= -1
    context.setPositions(xyz * mm.unit.nanometer)
    energy = context.getState(getEnergy=True).getPotentialEnergy()
    assert energy.value_in_unit(mm.unit.kilojoule_per_mole) == pytest.approx(
        0, abs=1e-8
    )

    xyz[-1, 1] *= -1
    context.setPositions(xyz * mm.unit.nanometer)
    energy = context.getState(getEnergy=True).getPotentialEnergy()
    assert energy.value_in_unit(mm.unit.kilojoule_per_mole) == pytest.approx(
        2 * OMEGA_STIFFNESS
    )


def test_fixed_obstacle_penalty_adds_all_centers_for_one_mobile_particle():
    mm = pytest.importorskip("openmm")
    system = mm.System()
    system.addParticle(1.0)
    add_fixed_obstacles(system, [0], np.array([[0.0, 0, 0], [0.08, 0, 0]]))
    integrator = mm.VerletIntegrator(0.001)
    context = mm.Context(system, integrator, mm.Platform.getPlatformByName("Reference"))
    context.setPositions([[0.10, 0, 0]] * mm.unit.nanometer)
    energy = context.getState(getEnergy=True).getPotentialEnergy()
    expected = (
        0.5
        * OBSTACLE_STIFFNESS
        * sum((OBSTACLE_DISTANCE_NM - r) ** 2 for r in (0.10, 0.02))
    )
    assert energy.value_in_unit(mm.unit.kilojoule_per_mole) == pytest.approx(expected)


def test_ca_volume_restraint_penalizes_inverting_a_generated_center():
    mm = pytest.importorskip("openmm")
    peptide = msm.build.build_peptide("AlaGly")
    n_atoms = peptide.topology.n_atoms
    coordinates = msm.pyunitwizard.get_value(peptide.structures.coordinates, to_unit="nm")
    xyz = coordinates[0].copy()
    system = mm.System()
    for _ in range(n_atoms):
        system.addParticle(1.0)
    add_ca_volume_restraints(
        system, peptide, np.arange(n_atoms), np.arange(n_atoms), xyz
    )
    assert system.getForce(0).getNumBonds() == 1
    atoms = peptide.topology.atoms
    aa = atoms[atoms.group_index.eq(0)].reset_index().set_index("atom_name")["index"]
    ca, nitrogen, carbon, beta = aa.loc[["CA", "N", "C", "CB"]]
    integrator = mm.VerletIntegrator(0.001)
    context = mm.Context(system, integrator, mm.Platform.getPlatformByName("Reference"))
    context.setPositions(xyz * mm.unit.nanometer)
    energy = context.getState(getEnergy=True).getPotentialEnergy()
    assert energy.value_in_unit(mm.unit.kilojoule_per_mole) == pytest.approx(0, abs=1e-8)

    normal = np.cross(xyz[nitrogen] - xyz[ca], xyz[carbon] - xyz[ca])
    normal /= np.linalg.norm(normal)
    xyz[beta] -= 2 * normal * (normal @ (xyz[beta] - xyz[ca]))
    context.setPositions(xyz * mm.unit.nanometer)
    energy = context.getState(getEnergy=True).getPotentialEnergy()
    assert energy.value_in_unit(mm.unit.kilojoule_per_mole) == pytest.approx(
        2 * CA_VOLUME_STIFFNESS
    )
