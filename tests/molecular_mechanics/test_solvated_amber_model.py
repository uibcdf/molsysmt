"""Exercise a constrained periodic model and its dry particle correspondence."""

import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm

mm = pytest.importorskip("openmm")
pmd = pytest.importorskip("parmed")
unit = mm.unit
amber = msm.third_party.openmm.amber
puw = msm.pyunitwizard


@pytest.fixture(autouse=True)
def _private_journal(monkeypatch, tmp_path):
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))


def _fixture(directory, charge, *, standard=True):
    # The original topology has tabulated cross terms. The positive control
    # deliberately defines a different, conventional combining-rule parent.
    directory.mkdir(exist_ok=True)
    sample = msm.systems["pentalanine"]
    parm = pmd.load_file(
        str(sample["pentalanine.prmtop"]), xyz=str(sample["pentalanine.inpcrd"])
    )
    parm.strip([a.residue.name in {"WAT", "HOH", "Na+", "Cl-"} for a in parm.atoms])
    parm.box = None
    if standard:
        parm = pmd.amber.AmberParm.from_structure(parm.copy(pmd.Structure))
    parm.atoms[0].charge += charge
    path = directory / "parent.prmtop"
    parm.save(str(path))
    molsys = msm.convert(path)
    n = molsys.topology.n_atoms
    xyz = np.asarray(parm.coordinates) * 0.1
    molsys.structures.coordinates = puw.quantity(np.array([xyz, xyz + 0.09]), "nm")
    order = np.roll(np.arange(n)[::-1], 3)
    source = msm.permute_atoms(molsys, order)
    atom_map = dict(
        schema="molsysmt.atom_map@1",
        n_source_atoms=n,
        n_output_atoms=n,
        source_to_output_atom_indices=order,
        output_to_source_atom_indices=np.argsort(order),
    )
    return source, amber.import_amber_model(
        source, path, atom_map, structure_indices=[1]
    )


def _force(system, kind):
    (force,) = [f for f in system.getForces() if isinstance(f, kind)]
    return force


def _sha(system):
    return sha256(mm.XmlSerializer.serialize(system).encode()).hexdigest()


def _build(source, parent, **kwargs):
    return amber.build_solvated_amber_model(
        source,
        parent,
        structure_index=1,
        random_seed=732,
        clearance="0.8 nm",
        cutoff_distance="7 angstroms",
        **kwargs,
    )


def test_mapped_constrained_complex_and_solvation_receipts(tmp_path):
    import recorda

    source, parent = _fixture(tmp_path, 1.0)
    before = puw.get_value(source.structures.coordinates).copy()
    original = _sha(parent["system"])
    original_report = deepcopy(parent["report"])
    model, record = _build(source, parent, n_anions=1, return_recorda=True)
    assert recorda.inspect_operation(record.journal_path, record.operation_id) == record
    report = model["report"]
    assert (
        record.operations[0]["name"]
        == "molsysmt.molecular_mechanics.build_solvated_amber_model"
    )
    assert report["schema"] == "molsysmt.solvated_amber_model@1"
    assert (
        record.operations[0]["outputs"]["solvated_amber_model"]["system_sha256"]
        == report["system_sha256"]
    )
    assert json.loads(json.dumps(report, allow_nan=False)) == report
    system = model["system"]
    count = source.topology.n_atoms
    total = system.getNumParticles()
    mapping = msm.element.atom.compose_atom_maps([model["atom_map"]])
    forward = mapping["source_to_output_atom_indices"]
    reverse = mapping["output_to_source_atom_indices"]
    np.testing.assert_array_equal(
        forward, parent["atom_map"]["source_to_output_atom_indices"]
    )
    np.testing.assert_array_equal(reverse[forward], np.arange(count))
    np.testing.assert_array_equal(reverse[count:], -1)
    np.testing.assert_array_equal(
        mapping["generated_output_atom_indices"], np.arange(count, total)
    )
    xyz = puw.get_value(model["coordinates"], to_unit="nm")
    assert xyz.shape == (1, total, 3)
    np.testing.assert_allclose(
        xyz[0, forward] - report["translation_nm"], before[1], atol=1e-12, rtol=0
    )
    np.testing.assert_allclose(
        report["box_nm"], np.eye(3) * (np.ptp(before[1], axis=0).max() + 1.6)
    )
    assert report["structure_index"] == 1 and report["chemical_state_index"] == 0
    assert report["ion_placement"]["seed"] == "732"
    effective = report["effective"]
    nw = effective["n_waters"]
    assert total == count + 3 * nw + 1
    assert report["additions"] == {
        "water_particle_range": [count, total - 1],
        "chloride_particle_range": [total - 1, total],
    }
    assert effective["n_anions"] == 1 and abs(effective["net_charge_e"]) < 3e-6
    assert (
        effective["parameter_file_sha256"]
        == "3f4b188dbcb6c02863230eaca231e927fb6bf3307ce947d8a50d0f46f6dd83d9"
    )
    assert not any(
        isinstance(f, (mm.GBSAOBCForce, mm.CMMotionRemover, mm.MonteCarloBarostat))
        for f in system.getForces()
    )
    nb = _force(system, mm.NonbondedForce)
    orig = _force(parent["system"], mm.NonbondedForce)
    assert nb.getNonbondedMethod() == nb.PME
    assert nb.getCutoffDistance().value_in_unit(unit.nanometer) == pytest.approx(0.7)
    assert nb.getUseDispersionCorrection() and not nb.getUseSwitchingFunction()
    assert nb.getEwaldErrorTolerance() == effective["ewald_error_tolerance"] == 0.0005
    assert nb.getNumExceptions() == orig.getNumExceptions() + 3 * nw
    for i in range(count):
        assert nb.getParticleParameters(i) == orig.getParticleParameters(i)
        assert system.getParticleMass(i) == parent["system"].getParticleMass(i)
    for i in range(orig.getNumExceptions()):
        assert nb.getExceptionParameters(i) == orig.getExceptionParameters(i)
    for kind in (mm.HarmonicAngleForce, mm.PeriodicTorsionForce):
        assert mm.XmlSerializer.serialize(
            _force(system, kind)
        ) == mm.XmlSerializer.serialize(_force(parent["system"], kind))
    bonds = _force(parent["system"], mm.HarmonicBondForce)
    atoms = source.topology.atoms.atom_type.to_numpy()[reverse[:count]]
    expected = {}
    for i in range(bonds.getNumBonds()):
        a, b, d, _ = bonds.getBondParameters(i)
        if "H" in (atoms[a], atoms[b]):
            expected[frozenset((a, b))] = d
    found = {}
    for i in range(system.getNumConstraints()):
        a, b, d = system.getConstraintParameters(i)
        if a < count or b < count:
            found[frozenset((a, b))] = d
    assert found == expected
    assert system.getNumConstraints() == len(expected) + 3 * nw
    assert _force(
        system, mm.HarmonicBondForce
    ).getNumBonds() == bonds.getNumBonds() - len(expected)
    q, sigma, eps = nb.getParticleParameters(total - 1)
    assert q.value_in_unit(unit.elementary_charge) == -1.0
    assert sigma.value_in_unit(unit.nanometer) == pytest.approx(0.4477656957373345)
    assert eps.value_in_unit(unit.kilojoule_per_mole) == pytest.approx(
        0.14891274399999999
    )
    assert [
        nb.getParticleParameters(count + i)[0].value_in_unit(unit.elementary_charge)
        for i in range(3)
    ] == [-0.834, 0.417, 0.417]
    # An independent Reference context can consume this System without dynamics.
    context = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    context.setPositions(xyz[0] * unit.nanometer)
    assert np.isfinite(
        context.getState(getEnergy=True)
        .getPotentialEnergy()
        .value_in_unit(unit.kilojoule_per_mole)
    )
    del context
    verified, check = amber.verify_solvated_amber_model(
        source, parent, model, return_recorda=True
    )
    assert (
        check.operations[0]["name"]
        == "molsysmt.molecular_mechanics.verify_solvated_amber_model"
    )
    assert verified["schema"] == "molsysmt.solvated_amber_verification@1"
    assert verified["status"] == "verified"
    assert verified["inheritance"]["n_ordered_torsions"] > 0
    assert recorda.inspect_operation(check.journal_path, check.operation_id) == check
    assert parent["report"] == original_report and _sha(parent["system"]) == original
    np.testing.assert_array_equal(puw.get_value(source.structures.coordinates), before)
    assert source.structures.box is None


def test_changes_cannot_be_hidden_by_refreshing_the_system_digest(tmp_path):
    source, parent = _fixture(tmp_path, 0.0)
    wet = _build(source, parent)
    assert (
        amber.verify_solvated_amber_model(source, parent, wet)["status"] == "verified"
    )
    assert wet["report"]["effective"]["n_anions"] == 0
    for change in (
        "exception",
        "particle",
        "constraint",
        "torsion",
        "solvent",
        "extra_force",
    ):
        system = deepcopy(wet["system"])
        nb = _force(system, mm.NonbondedForce)
        if change == "exception":
            a, b, q, s, _ = nb.getExceptionParameters(0)
            nb.setExceptionParameters(0, a, b, q, s, 0.1)
        elif change in ("particle", "solvent"):
            i = 0 if change == "particle" else system.getNumParticles() - 1
            _, s, e = nb.getParticleParameters(i)
            nb.setParticleParameters(i, 0.01, s, e)
        elif change == "constraint":
            a, b, _ = system.getConstraintParameters(0)
            system.setConstraintParameters(0, a, b, 0.2)
        elif change == "torsion":
            force = _force(system, mm.PeriodicTorsionForce)
            a, b, c, d, *params = force.getTorsionParameters(0)
            force.setTorsionParameters(0, a, c, b, d, *params)
        else:
            system.addForce(mm.CMMotionRemover())
        edited = {
            **wet,
            "system": system,
            "report": {**wet["report"], "system_sha256": _sha(system)},
        }
        check = amber.verify_solvated_amber_model(source, parent, edited)
        assert (
            check["status"] == "mismatch" and "system_sha256" in check["changed_fields"]
        )


def test_scope_chemistry_geometry_and_stale_maps(tmp_path):
    source, parent = _fixture(tmp_path, 1.0)
    model = _build(source, parent)
    assert (
        amber.verify_solvated_amber_model(source, parent, {})["status"] == "unevaluated"
    )
    path = Path(parent["source_filename"])
    moved = path.rename(tmp_path / "moved.prmtop")
    unavailable = amber.verify_solvated_amber_model(source, parent, model)
    assert (unavailable["status"], unavailable["reason"]) == (
        "mismatch",
        "unavailable_topology",
    )
    assert str(path) not in str(unavailable)
    moved.rename(path)
    stale = deepcopy(model["atom_map"])
    stale["source_to_output_atom_indices"][[1, 2]] = stale[
        "source_to_output_atom_indices"
    ][[2, 1]]
    assert (
        amber.verify_solvated_amber_model(source, parent, dict(model, atom_map=stale))[
            "status"
        ]
        == "mismatch"
    )
    stale = deepcopy(model["atom_map"])
    stale["generated_output_atom_indices"][0] = 0
    check = amber.verify_solvated_amber_model(
        source, parent, dict(model, atom_map=stale)
    )
    assert (check["status"], check["reason"]) == ("mismatch", "changed_atom_map")
    unboxed = msm.copy(model["molecular_system"])
    unboxed.structures.box = None
    check = amber.verify_solvated_amber_model(
        source, parent, dict(model, molecular_system=unboxed)
    )
    assert (check["status"], check["reason"]) == ("mismatch", "missing_box")
    report = deepcopy(model["report"])
    report["request"]["random_seed"] = 5
    assert (
        amber.verify_solvated_amber_model(source, parent, dict(model, report=report))[
            "status"
        ]
        == "mismatch"
    )
    old = source.topology.groups.at[0, "group_id"]
    source.topology.groups.at[0, "group_id"] = "edited"
    assert (
        amber.verify_solvated_amber_model(source, parent, model)["status"] == "mismatch"
    )
    source.topology.groups.at[0, "group_id"] = old
    saved = source.structures.coordinates.copy()
    source.structures.coordinates = saved + puw.quantity(0.1, "nm")
    assert (
        amber.verify_solvated_amber_model(source, parent, model)["status"] == "mismatch"
    )
    source.structures.coordinates = saved
    wet = model["molecular_system"]
    xyz = puw.get_value(wet.structures.coordinates).copy()
    xyz[0, -1, 0] += 0.01
    wet.structures.coordinates = puw.quantity(xyz, "nm")
    assert (
        amber.verify_solvated_amber_model(
            source, parent, dict(model, coordinates=wet.structures.coordinates)
        )["status"]
        == "mismatch"
    )
    parent["atom_map"]["output_to_source_atom_indices"][[0, 1]] = np.array([0, 1])
    with pytest.raises(msm.StructuralInconsistencyError):
        _build(source, parent)


def test_reject_before_native_placement(tmp_path, monkeypatch):
    source, parent = _fixture(tmp_path, 1.0)

    def reject(*args, **kwargs):
        pytest.fail("invalid inputs reached solvent placement")

    monkeypatch.setattr(msm.build, "solvate", reject)
    for kwargs in (
        {"random_seed": True},
        {"random_seed": None},
        {"n_anions": False},
        {"n_anions": 0},
        {"clearance": "-2 nm"},
        {"cutoff_distance": "8 nm"},
        {"structure_index": True},
    ):
        with pytest.raises(msm.ArgumentError):
            amber.build_solvated_amber_model(
                source, parent, **{"structure_index": 1, "random_seed": 732, **kwargs}
            )
    with pytest.raises(msm.StructuralInconsistencyError):
        amber.build_solvated_amber_model(
            source, parent, structure_index=0, random_seed=0
        )
    source, parent = _fixture(tmp_path / "tabulated", 0.0, standard=False)
    with pytest.raises(msm.ArgumentError, match="standard AMBER"):
        _build(source, parent)


def _edit_pair(parent, column, relative_change):
    """Change one packed entry, preserving the first two AMBER type numbers."""
    path = Path(parent["source_filename"])
    raw = pmd.amber.AmberFormat(str(path))
    data = raw.parm_data
    slot = data["NONBONDED_PARM_INDEX"][1] - 1
    assert slot >= 0
    key = f"LENNARD_JONES_{column.upper()}COEF"
    before = data[key][slot]
    assert before > 0
    data[key][slot] = before * (1 + relative_change)
    raw.write_parm(str(path))
    observed = pmd.amber.AmberFormat(str(path)).parm_data[key][slot]
    assert observed / before - 1 == pytest.approx(relative_change, abs=1e-8)
    return sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize("column, capture", [("a", True), ("b", False)])
def test_lost_pair_and_retained_table_stop_before_placement(
    tmp_path, monkeypatch, column, capture
):
    """A failed dry comparison and an unsupported force are distinct outcomes."""
    import recorda

    source, parent = _fixture(tmp_path, 0.0)
    wet = _build(source, parent)
    path = Path(parent["source_filename"])
    original = path.read_bytes()

    def forbid(*args, **kwargs):
        pytest.fail("an unverified or tabulated solute reached solvent placement")

    monkeypatch.setattr(msm.build, "solvate", forbid)
    for delta, reason, error in (
        (5e-7, "changed_coefficients", msm.StructuralInconsistencyError),
        (5e-5, "unsupported_tabulated_lj", msm.ArgumentError),
    ):
        path.write_bytes(original)
        digest = _edit_pair(parent, column, delta)
        # A lost pair cannot pass a new import. The larger change survives
        # in an explicit dry table, outside this periodic profile.
        dry = parent
        if reason == "unsupported_tabulated_lj":
            dry = amber.import_amber_model(
                source, path, parent["atom_map"], structure_indices=[1]
            )
            assert dry["report"]["lennard_jones"]["representation"] == "tabulated"

        journal = tmp_path / f"{reason}.jsonl"
        policy = recorda.CapturePolicy(
            profiles=["molecular_mechanics"], outputs=capture
        )
        with recorda.session("preflight", path=journal, capture_policy=policy):
            with pytest.raises(error):
                _build(source, dry, return_recorda=True)
            result, view = amber.verify_solvated_amber_model(
                source, dry, wet, return_recorda=True
            )
        assert result["status"] == "mismatch" and result["reason"] == reason
        assert result["topology_sha256"] == digest
        lj = result["lennard_jones"]
        if reason == "changed_coefficients":
            assert lj["representation"] == "lorentz-berthelot"
            assert lj[column]["amber_type_ids"] == [1, 2]
            assert lj[column]["max_error_fraction"] > 1
        else:
            assert lj == dry["report"]["lennard_jones"]
        operations = recorda.inspect(journal).operations
        (build,) = [
            op
            for op in operations
            if op["name"].endswith(".build_solvated_amber_model")
        ]
        assert build["status"] == "failed"
        verification = recorda.inspect_operation(journal, view.operation_id).operations[
            0
        ]
        if capture:
            rejection = build["outputs"]["rejection"]
            assert rejection["request"]["structure_index"] == 1
            assert rejection["request"]["random_seed"] == 732
            assert rejection["reason"] == reason
            assert rejection["topology_sha256"] == digest
            assert rejection["lennard_jones"] == lj
            assert "solvated_amber_model" not in build["outputs"]
            assert verification["outputs"]["solvated_amber_verification"] == result
            assert str(path) not in str(rejection)
        else:
            assert not build.get("outputs") and not verification.get("outputs")


@pytest.mark.parametrize("stage", ["placement", "compilation", "unavailable"])
def test_prmtop_must_match_the_dry_import_around_the_constrained_read(
    tmp_path, monkeypatch, stage
):
    """An edit below OpenMM's mixing threshold can leave the System identical."""
    import recorda
    from openmm import app

    source, dry = _fixture(tmp_path, 0.0)
    expected = dry["report"]["topology_sha256"]
    solvate = msm.build.solvate
    create = app.AmberPrmtopFile.createSystem
    observed = []

    def place_and_edit(*args, **kwargs):
        wet = solvate(*args, **kwargs)
        if stage == "placement":
            observed.append(_edit_pair(dry, "a", 5e-7))
        elif stage == "unavailable":
            Path(dry["source_filename"]).rename(tmp_path / "moved.prmtop")
        return wet

    def compile_and_edit(self, *args, **kwargs):
        if kwargs.get("constraints") is app.HBonds:
            assert stage == "compilation", (
                "changed topology reached constrained compilation"
            )
            observed.append(_edit_pair(dry, "b", 5e-7))
        return create(self, *args, **kwargs)

    monkeypatch.setattr(msm.build, "solvate", place_and_edit)
    monkeypatch.setattr(app.AmberPrmtopFile, "createSystem", compile_and_edit)
    with pytest.raises(msm.StructuralInconsistencyError) as failure:
        _build(source, dry, return_recorda=True)
    (journal,) = (tmp_path / "journals").glob("*.jsonl")
    operation = recorda.inspect(journal).operations[0]
    assert operation["status"] == "failed"
    rejection = operation["outputs"]["rejection"]
    assert rejection["expected_topology_sha256"] == expected
    if stage == "unavailable":
        assert isinstance(failure.value.__cause__, FileNotFoundError)
        assert rejection["reason"] == "unavailable_topology"
        assert "topology_sha256" not in rejection
    else:
        assert len(observed) == 1 and observed[0] != expected
        assert rejection["reason"] == "changed_topology"
        assert rejection["topology_sha256"] == observed[0]
    assert "solvated_amber_model" not in operation["outputs"]
