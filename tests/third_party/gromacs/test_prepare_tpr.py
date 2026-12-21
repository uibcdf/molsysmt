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


def test_public_tpr_matches_the_pentalanine_reference(tmp_path, gmx):
    mm = pytest.importorskip("openmm")
    app = pytest.importorskip("openmm.app")
    parmed = pytest.importorskip("parmed")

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
    atom_map = result["atom_map"]
    output_to_source = atom_map["output_to_source_atom_indices"]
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
