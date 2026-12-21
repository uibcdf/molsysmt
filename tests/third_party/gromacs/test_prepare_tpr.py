"""Verify the public grompp preparation boundary and compiled particle order."""

import os
import re
import subprocess
from hashlib import sha256

import numpy as np
import pytest

import molsysmt as msm
from devtools.scripts.replay_gromacs_cpu_reference_20261220 import _MDP
from molsysmt import pyunitwizard as puw
from molsysmt.native import Structures
from tests.third_party.gromacs.test_write_topology import (
    native_assignment as native_assignment,
)


@pytest.fixture
def snapshot(native_assignment, tmp_path):
    source, parameters = native_assignment
    positions = puw.get_value(source.structures.coordinates, to_unit="nm")[0]
    xyz = np.stack([positions, positions + 1.5])
    velocities = np.arange(xyz.size).reshape(xyz.shape) * 0.0003125
    box = np.array([[4.0, 0, 0], [0.25, 3.75, 0], [-0.125, 0.375, 3.5]])
    source.structures = Structures(
        coordinates=puw.quantity(xyz.copy(), "nm"),
        velocities=puw.quantity(velocities, "nm/ps"),
        box=puw.quantity(np.stack([box * 2, box]), "nm"),
    )
    mdp = tmp_path / "input.mdp"
    mdp.write_text(_MDP)
    return source, parameters, mdp, xyz, velocities, box


@pytest.fixture
def gmx():
    executable = os.environ.get("MOLSYSMT_TEST_GMX")
    if executable is None:
        pytest.skip("Set MOLSYSMT_TEST_GMX to a GROMACS executable.")
    return executable


def test_prepare_tpr_reopens_explicit_model_in_particle_order(
    snapshot, tmp_path, gmx, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    source, parameters, mdp, xyz, velocities, box = snapshot
    target = tmp_path / "compiled.tpr"
    result, journal = msm.third_party.gromacs.prepare_tpr(
        source,
        target,
        mdp,
        parameters,
        structure_index=1,
        executable=gmx,
        return_recorda=True,
    )
    compiled = msm.convert(target, to_form="molsysmt.MolSys")
    indices = result["atom_map"]["output_to_source_atom_indices"]
    inverse = result["atom_map"]["source_to_output_atom_indices"]
    assert not np.array_equal(indices, np.arange(len(indices)))
    np.testing.assert_array_equal(indices[inverse], np.arange(len(indices)))
    np.testing.assert_array_equal(
        compiled.topology.atoms.atom_name, source.topology.atoms.atom_name.iloc[indices]
    )
    np.testing.assert_allclose(
        puw.get_value(compiled.structures.coordinates, to_unit="nm")[0],
        xyz[1, indices],
        rtol=3e-7,
        atol=5.1e-10,
    )
    np.testing.assert_allclose(
        puw.get_value(compiled.structures.velocities, to_unit="nm/ps")[0],
        velocities[1, indices],
        rtol=3e-7,
        atol=5.1e-10,
    )
    np.testing.assert_array_equal(
        puw.get_value(compiled.structures.box, to_unit="nm")[0], box
    )
    np.testing.assert_array_equal(
        puw.get_value(source.structures.coordinates, to_unit="nm"), xyz
    )
    assert result["report"]["initial_velocity_source"] == "structure"
    assert result["report"]["input_mdp_sha256"] == sha256(mdp.read_bytes()).hexdigest()
    assert (
        result["report"]["grompp_mdp_sha256"]
        == sha256(result["grompp_mdp"].encode()).hexdigest()
    )
    assert (
        result["report"]["effective_mdp_sha256"]
        == sha256(result["effective_mdp"].encode()).hexdigest()
    )
    assert result["report"]["tpr_sha256"] == sha256(target.read_bytes()).hexdigest()
    assert result["report"]["effective_settings"]["pbc"] == "xyz"
    reopened = recorda.inspect_operation(journal.journal_path, journal.operation_id)
    outputs = reopened.operations[0]["outputs"]
    assert outputs["gromacs_tpr_axes"] == dict(
        structure_indices=[1], output_to_source_atom_indices=indices.tolist()
    )
    report = outputs["gromacs_tpr_preparation"]
    assert report["max_warnings"] == 0 and report["topology_export"]["atom_map_sha256"]
    assert report["tpr_sha256"] == result["report"]["tpr_sha256"]
    assert report["effective_settings"]["coulombtype"].lower() == "cut-off"
    subprocess.run(
        [
            gmx,
            "mdrun",
            "-s",
            target.name,
            "-deffnm",
            "readback",
            "-ntmpi",
            "1",
            "-ntomp",
            "1",
            "-nb",
            "cpu",
            "-bonded",
            "cpu",
            "-update",
            "cpu",
        ],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        timeout=25,
    )
    assert msm.get(tmp_path / "readback.trr", n_structures=True) == 1


def test_prepare_tpr_uses_saved_parameters_and_preserves_existing_output(
    snapshot, tmp_path, gmx
):
    source, parameters, mdp, *_ = snapshot
    source.structures.velocities = None
    source.molecular_mechanics.set_parameters(particle_parameters=parameters)
    saved = source.save_mechanical_parameters()
    target = tmp_path / "saved.tpr"
    result = msm.third_party.gromacs.prepare_tpr(
        source, target, mdp, parameter_set_index=saved, executable=gmx
    )
    assert result["report"]["topology_export"]["binding_status"] == "matched"
    velocities = msm.get(target, velocities=True)
    assert result["report"]["initial_velocity_source"] == "zero"
    assert not puw.get_value(velocities, to_unit="nm/ps").any()
    original = target.read_bytes()
    with pytest.raises(FileExistsError, match="already exists"):
        msm.third_party.gromacs.prepare_tpr(
            source, target, mdp, parameters, executable=gmx
        )
    assert target.read_bytes() == original


def test_prepare_tpr_rejects_grompp_warnings_and_removes_staging(
    snapshot, tmp_path, gmx
):
    source, parameters, mdp, *_ = snapshot
    target = tmp_path / "rejected.tpr"
    mdp.write_text(mdp.read_text() + "unknown-preflight-option = 1\n")
    with pytest.raises(subprocess.CalledProcessError) as error:
        msm.third_party.gromacs.prepare_tpr(
            source, target, mdp, parameters, executable=gmx
        )
    assert error.value.cmd[1] == "grompp"
    assert "unknown-preflight-option" in error.value.stdout
    assert list(tmp_path.iterdir()) == [mdp]


def test_prepare_tpr_reports_the_compiled_pme_grid(snapshot, tmp_path, gmx):
    source, parameters, mdp, *_ = snapshot
    charges = np.zeros(source.topology.n_atoms)
    charges[:2] = [0.25, -0.25]
    parameters["charge"] = puw.quantity(charges, "elementary_charge")
    mdp.write_text(
        mdp.read_text().replace("coulombtype = Cut-off", "coulombtype = PME")
        + "fourierspacing = 0.24\npme-order = 4\n"
    )
    output = tmp_path / "mesh.tpr"
    result = msm.third_party.gromacs.prepare_tpr(
        source, output, mdp, parameters, structure_index=1, executable=gmx
    )
    effective = result["report"]["effective_settings"]
    assert effective["coulombtype"] == "PME"
    reported = re.search(
        r"fourier grid of (\d+)x(\d+)x(\d+)", result["report"]["grompp_output"]
    )
    mesh = tuple(int(effective[f"fourier-n{axis}"]) for axis in "xyz")
    assert all(mesh) and mesh == tuple(map(int, reported.groups()))


def test_gromacs_public_energy_and_ordered_forces(snapshot, tmp_path, gmx, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    source, parameters, mdp, *_ = snapshot
    executable = tmp_path / "gmx"
    executable.symlink_to(gmx)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    output = tmp_path / "evaluation.tpr"
    provider = msm.third_party.gromacs
    provider.prepare_tpr(
        source, output, mdp, parameters, structure_index=1, executable=gmx
    )
    evaluated, journal = provider.evaluate_tpr(
        output, executable=gmx, return_recorda=True
    )
    view = recorda.inspect_operation(journal.journal_path, journal.operation_id)
    recorded = view.operations[0]["outputs"]["gromacs_rerun"]
    assert (
        recorded["force_output"] == "native_trr"
        and recorded["coordinate_source"] == "submitted_trr"
    )
    assert recorded["tpr_sha256"] == sha256(output.read_bytes()).hexdigest()

    mechanics = msm.molecular_mechanics
    energy = mechanics.get_potential_energy(output, engine="gromacs")
    assert puw.get_value(energy, to_unit="kJ/mol") == puw.get_value(
        evaluated["potential_energy"], to_unit="kJ/mol"
    )
    forces = puw.get_value(evaluated["forces"], to_unit="kJ/mol/nm")
    selected = mechanics.get_forces(
        output, engine="GROMACS", selection=[5, 0, 5], structure_indices=[0, 0]
    )
    np.testing.assert_array_equal(
        puw.get_value(selected, to_unit="kJ/mol/nm"),
        np.repeat(forces[None, [5, 0, 5]], 2, axis=0),
    )
    ca = msm.select(output, selection='atom_name == "CA"')
    magnitude = mechanics.get_forces(
        output, engine="GROMACS", selection='atom_name == "CA"', magnitude=True
    )
    np.testing.assert_allclose(
        puw.get_value(magnitude, to_unit="kJ/mol/nm"),
        np.linalg.norm(forces[ca], axis=1),
        atol=1e-12,
    )
    assert mechanics.get_forces(output, engine="GROMACS", selection=[]).shape == (0, 3)
    with pytest.raises(msm.ArgumentError, match="compiled TPR defines"):
        mechanics.get_potential_energy(output, engine="GROMACS", decomposition=True)
    with pytest.raises(msm.ArgumentError, match="structure_indices"):
        mechanics.get_forces(output, engine="GROMACS", structure_indices=[1])

    mdp.write_text(mdp.read_text().replace("nstfout = 1", "nstfout = 0"))
    without_forces = tmp_path / "energy-only.tpr"
    provider.prepare_tpr(
        source, without_forces, mdp, parameters, structure_index=1, executable=gmx
    )
    assert puw.get_value(
        mechanics.get_potential_energy(without_forces, engine="GROMACS"),
        to_unit="kJ/mol",
    ) == puw.get_value(energy, to_unit="kJ/mol")
    with pytest.raises(ValueError, match="nstfout"):
        mechanics.get_forces(without_forces, engine="GROMACS")

    mdp.write_text(mdp.read_text() + "free-energy = yes\ninit-lambda = 0.5\n")
    alchemical = tmp_path / "alchemical.tpr"
    provider.prepare_tpr(
        source, alchemical, mdp, parameters, structure_index=1, executable=gmx
    )
    with pytest.raises(ValueError, match="static nonalchemical TPR"):
        mechanics.get_potential_energy(alchemical, engine="GROMACS")


def test_prepare_tpr_checks_structure_and_executable_before_publishing(
    snapshot, tmp_path, monkeypatch
):
    source, parameters, mdp, *_ = snapshot
    target = tmp_path / "missing.tpr"
    prepare = msm.third_party.gromacs.prepare_tpr
    with pytest.raises(msm.ArgumentError, match="structure_index"):
        prepare(source, target, mdp, parameters, structure_index=2)
    with pytest.raises(FileNotFoundError, match="GROMACS executable not found"):
        prepare(source, target, mdp, parameters, executable=tmp_path / "missing-gmx")
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(msm.LibraryNotFoundError, match="gromacs"):
        prepare(source, target, mdp, parameters)
    source.structures.box = None
    with pytest.raises(msm.ArgumentError, match="require a box"):
        prepare(source, target, mdp, parameters)
    assert not target.exists()


def test_evaluate_tpr_reruns_ordered_trajectory_in_one_process(
    snapshot, tmp_path, gmx, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    source, parameters, mdp, xyz, _, box = snapshot
    mdp.write_text(mdp.read_text().replace("nstfout = 1", "nstfout = 5"))
    target = tmp_path / "batch.tpr"
    provider = msm.third_party.gromacs
    prepared = provider.prepare_tpr(
        source, target, mdp, parameters, structure_index=1, executable=gmx
    )
    atom_map = prepared["atom_map"]
    assert not np.array_equal(
        atom_map["source_to_output_atom_indices"], np.arange(source.topology.n_atoms)
    )
    positions = np.repeat(xyz[1:2], 3, axis=0)
    positions[:, 0, 0] += [0.0, 0.02, -0.04]
    boxes = np.stack([box, box * 1.1, box * 1.2])
    trajectory = Structures(
        coordinates=puw.quantity(positions, "nm"),
        box=puw.quantity(boxes, "nm"),
        time=puw.quantity([20.0, 10.0, 20.0], "ps"),
    )
    path = tmp_path / "series.trr"
    msm.convert(trajectory, to_form=path)
    with puw.context(standard_units=["pm", "fs", "e", "kilocalorie/mole"]):
        result, view = provider.evaluate_tpr(
            target,
            trajectory=path,
            structure_indices=[2, 0, 2],
            atom_map=atom_map,
            executable=gmx,
            return_recorda=True,
        )
        assert puw.has_unit(result["potential_energy"], "kcal/mol")
    report = result["report"]
    assert [command[0] for command in report["commands"]].count("mdrun") == 1
    assert report["source_structure_indices"] == [2, 0, 2]
    np.testing.assert_allclose(
        report["source_time_ps"], [20.0, 20.0, 20.0], rtol=0, atol=1e-12
    )
    np.testing.assert_allclose(
        report["source_boxes_nm"], boxes[[2, 0, 2]], rtol=0, atol=1e-12
    )
    assert (
        report["source_atom_map_sha256"]
        == prepared["report"]["topology_export"]["atom_map_sha256"]
    )
    record = recorda.inspect_operation(view.journal_path, view.operation_id)
    assert record.operations[0]["outputs"]["gromacs_rerun_axes"] == {
        "source_structure_indices": [2, 0, 2],
        "source_to_tpr_particle_indices": atom_map[
            "source_to_output_atom_indices"
        ].tolist(),
    }
    # Read independently in TPR order, then map the force components back.
    engine_order = trajectory.extract(
        atom_indices=atom_map["output_to_source_atom_indices"]
    )
    singles = [
        provider.evaluate_tpr(
            target,
            trajectory=engine_order,
            structure_indices=[row],
            atom_map=None,
            executable=gmx,
        )
        for row in (2, 0, 2)
    ]
    energies = puw.get_value(result["potential_energy"], to_unit="kJ/mol")
    assert abs(energies[0] - energies[1]) > 0.1
    np.testing.assert_allclose(
        energies,
        [
            puw.get_value(item["potential_energy"], to_unit="kJ/mol")[0]
            for item in singles
        ],
        rtol=0,
        atol=1e-8,
    )
    forces = puw.get_value(result["forces"], to_unit="kJ/mol/nm")
    expected = np.stack(
        [puw.get_value(item["forces"], to_unit="kJ/mol/nm")[0] for item in singles]
    )
    np.testing.assert_allclose(
        forces,
        expected[:, atom_map["source_to_output_atom_indices"]],
        rtol=2e-15,
        atol=1e-8,
    )
    with pytest.raises(msm.ArgumentError, match="at least one structure"):
        provider.evaluate_tpr(
            target, trajectory=path, structure_indices=[], executable=gmx
        )
    with pytest.raises(ValueError, match="requires a box"):
        provider.evaluate_tpr(
            target,
            trajectory=Structures(coordinates=trajectory.coordinates),
            executable=gmx,
        )


def test_public_tpr_matches_the_pentalanine_reference(tmp_path, gmx, monkeypatch):
    mm = pytest.importorskip("openmm")
    app = pytest.importorskip("openmm.app")
    parmed = pytest.importorskip("parmed")
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))

    from devtools.scripts.replay_gromacs_cpu_reference_20261220 import _write_g96
    from devtools.scripts.replay_gromacs_pentalanine_20261220 import (
        _BOX,
        _MESH,
        _TOL,
        _mdp,
        _measure_openmm,
        _native_peptide,
    )
    from molsysmt.third_party.gromacs._rerun import evaluate_tpr

    files = msm.systems["pentalanine"]
    original = parmed.load_file(
        str(files["pentalanine.prmtop"]), xyz=str(files["pentalanine.inpcrd"])
    )
    original.strip([atom.residue.name == "WAT" for atom in original.atoms])
    original.box = None
    original.remake_parm()
    xyz = original.coordinates / 10
    xyz = np.rint((xyz - xyz.mean(axis=0) + _BOX / 2) * 2**18) / 2**18
    carrier, *_ = _native_peptide(msm, original)
    count = carrier.topology.n_atoms
    source = msm.permute_atoms(
        carrier, np.r_[np.arange(1, count, 2), np.arange(0, count, 2)]
    )
    table = msm.third_party.parmed.get_particle_parameters(
        source, original, match_terminal_caps=True
    )
    source_to_amber = table["atom_to_particle"]
    source.structures.coordinates = puw.quantity(xyz[source_to_amber][None], "nm")
    source.structures.box = puw.quantity((np.eye(3) * _BOX)[None], "nm")
    mdp = tmp_path / "run.mdp"
    mdp.write_text(_mdp(_MESH))
    target = tmp_path / "run.tpr"
    result = msm.third_party.gromacs.prepare_tpr(
        source, target, mdp, table, executable=gmx
    )
    if result["report"]["provider"]["precision"] != "double":
        pytest.skip("The pentalanine rerun control is qualified in double precision.")
    effective = result["report"]["effective_settings"]
    settings = {
        "mesh": tuple(int(effective[f"fourier-n{axis}"]) for axis in "xyz"),
        "rcoulomb": float(effective["rcoulomb"]),
        "ewald-rtol": float(effective["ewald-rtol"]),
    }
    reference_energy, reference_forces = _measure_openmm(
        original, xyz, settings, mm, app
    )
    imported, view = msm.third_party.gromacs.import_tpr_parameters(
        target, return_recorda=True
    )
    imported_report = imported["report"]
    journal = recorda.inspect_operation(view.journal_path, view.operation_id)
    assert journal.operations[0]["outputs"]["gromacs_tpr_parameters"] == imported_report
    assert (
        imported_report["n_ordinary_exclusions"],
        imported_report["n_active_pair_terms"],
        imported_report["n_periodic_torsions"],
    ) == (310, 141, 132)
    assert imported_report["tpr_sha256"] == result["report"]["tpr_sha256"]
    molsys = imported["molecular_system"]
    actual = msm.get(molsys, particle_parameters=True)
    output_to_source = result["atom_map"]["output_to_source_atom_indices"]
    output_to_amber = source_to_amber[output_to_source]
    for key, unit in [
        ("mass", "Da"),
        ("charge", "elementary_charge"),
        ("epsilon", "kJ/mol"),
    ]:
        np.testing.assert_allclose(
            puw.get_value(actual[key], to_unit=unit),
            puw.get_value(table[key], to_unit=unit)[output_to_amber],
            rtol=2e-13,
            atol=0,
        )
    assert (
        msm.get(molsys, particle_parameters=True)["periodic_torsions"]["kind"]
        .tolist()
        .count("improper")
        > 0
    )
    stored = tmp_path / "restored.h5msm"
    msm.convert(molsys, to_form=stored)
    reopened = msm.convert(stored)
    rebuilt_path = tmp_path / "rebuilt.tpr"
    rebuilt = msm.third_party.gromacs.prepare_tpr(
        reopened,
        rebuilt_path,
        mdp,
        msm.get(reopened, particle_parameters=True),
        executable=gmx,
    )
    assert (
        rebuilt["report"]["topology_export"]["particle_parameters_sha256"]
        == imported_report["particle_parameters_sha256"]
    )
    atom_map = result["atom_map"]
    rows = source.topology.atoms.iloc[output_to_source]
    groups = rows.group_index.to_numpy(dtype=np.int64)
    labels = zip(
        groups + 1,
        source.topology.groups.group_name.to_numpy()[groups],
        rows.atom_name,
        strict=True,
    )
    snapshot = tmp_path / "run.g96"
    _write_g96(snapshot, xyz[source_to_amber[output_to_source]], labels, _BOX)
    measured = evaluate_tpr(
        gmx,
        target,
        snapshot,
        atom_map["source_to_output_atom_indices"],
        timeout_seconds=30,
    )
    transported = evaluate_tpr(
        gmx,
        rebuilt_path,
        snapshot,
        atom_map["source_to_output_atom_indices"],
        timeout_seconds=30,
    )
    assert transported["potential_energy_kj_mol"] == measured["potential_energy_kj_mol"]
    np.testing.assert_allclose(
        transported["forces_kj_mol_nm"], measured["forces_kj_mol_nm"], atol=1e-8, rtol=0
    )
    assert (
        abs(measured["potential_energy_kj_mol"] - reference_energy)
        < _TOL["energy_kj_mol"]
    )
    np.testing.assert_allclose(
        measured["forces_kj_mol_nm"][0],
        reference_forces[source_to_amber],
        atol=_TOL["force_component_kj_mol_nm"],
        rtol=0,
    )
