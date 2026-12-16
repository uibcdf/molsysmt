"""Check the physical boundary between a verified initial box and a derived pose."""

from copy import deepcopy
from hashlib import sha256

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    ArgumentConflictError,
    ArgumentError,
    StructuralInconsistencyError,
)
from molsysmt.third_party.openmm import _solvated_minimization as adapter
from tests.molecular_mechanics.test_solvated_amber_model import _build, _fixture, _sha

openmm = pytest.importorskip("openmm")
unit = openmm.unit
mc = msm.molecular_mechanics
puw = msm.pyunitwizard


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    source, dry = _fixture(tmp_path_factory.mktemp("dry"), 1.0)
    wet = _build(source, dry, n_anions=1)
    return dict(
        molecular_system=wet["molecular_system"],
        prepared_model=wet,
        model_inputs=dict(molecular_system=source, prepared_model=dry),
        mobile_selection=wet["atom_map"]["generated_output_atom_indices"][::-1],
        max_iterations=1,
        platform="CPU",
        platform_properties={"Threads": "1"},
        return_report=True,
    )


def _nm(quantity):
    return puw.get_value(quantity, to_unit="nm")


def test_one_iteration_preserves_box_parameters_and_dry_correspondence(
    inputs, monkeypatch, tmp_path
):
    import recorda

    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))
    original_copy = adapter._fixed_copy
    copies = []

    def observe(*args, **kwargs):
        system = original_copy(*args, **kwargs)
        copies.append(system)
        return system

    monkeypatch.setattr(adapter, "_fixed_copy", observe)
    model = inputs["prepared_model"]
    original = model["system"]
    construction = deepcopy(model["report"])
    before = _nm(model["coordinates"]).copy()
    dry_map = model["atom_map"]
    fixed = dry_map["source_to_output_atom_indices"]
    mobile = inputs["mobile_selection"]
    assert not np.array_equal(fixed, np.arange(len(fixed)))
    result, view = mc.potential_energy_minimization(
        **inputs, history_stride=1, return_recorda=True
    )
    (working,) = copies
    report = result["report"]
    facts = report["solvent_relaxation"]
    assert facts["schema"] == "molsysmt.solvent_relaxation@1"
    assert facts["dry_structure_index"] == 1 and report["structure_index"] == 0
    assert facts["initial_verification"] == "verified"
    assert (
        facts["initial_system_sha256"]
        == _sha(original)
        == construction["system_sha256"]
    )
    assert facts["working_system_sha256"] == _sha(working) != _sha(original)
    assert (
        facts["initial_coordinates_nm_sha256"] == construction["coordinates_nm_sha256"]
    )
    assert facts["dry_to_wet_map_sha256"] == construction["atom_map_sha256"]
    assert facts["dry_to_wet_map_sha256"] != facts["wet_to_particle_map_sha256"]
    np.testing.assert_array_equal(
        report["dry_atom_map"]["source_to_output_atom_indices"], fixed
    )
    np.testing.assert_array_equal(
        report["atom_map"]["source_to_output_atom_indices"], np.arange(len(before[0]))
    )
    np.testing.assert_array_equal(report["mobile_particle_indices"], mobile)
    np.testing.assert_array_equal(report["fixed_particle_indices"], np.sort(fixed))
    new = result["molecular_system"]
    assert new is not model["molecular_system"]
    after = _nm(new.structures.coordinates)
    assert not np.shares_memory(after, _nm(model["coordinates"]))
    np.testing.assert_array_equal(_nm(new.structures.box), [construction["box_nm"]])
    np.testing.assert_array_equal(after[:, fixed], before[:, fixed])
    assert facts["max_solute_displacement_nm"] == 0
    assert np.any(after[:, mobile] != before[:, mobile])
    assert (
        facts["final_coordinates_nm_sha256"]
        == sha256(after.astype("<f8").tobytes()).hexdigest()
    )

    assert (
        working.getDefaultPeriodicBoxVectors()
        == original.getDefaultPeriodicBoxVectors()
    )
    assert [_sha(f) for f in working.getForces()] == [
        _sha(f) for f in original.getForces()
    ]
    for i in range(original.getNumParticles()):
        expected = 0 * unit.dalton if i < len(fixed) else original.getParticleMass(i)
        assert working.getParticleMass(i) == expected
    rigid = []
    solute = []
    final_errors = []
    for i in range(original.getNumConstraints()):
        row = original.getConstraintParameters(i)
        a, b, distance = row
        length = distance.value_in_unit(unit.nanometer)
        error = abs(np.linalg.norm(before[0, a] - before[0, b]) - length)
        if a < len(fixed):
            assert b < len(fixed)
            solute.append(error)
        else:
            assert b >= len(fixed)
            assert row == working.getConstraintParameters(len(rigid))
            rigid.append(error)
            final_errors.append(
                abs(np.linalg.norm(after[0, a] - after[0, b]) / length - 1)
            )
    assert facts["n_fixed_constraints"] == len(solute) > 0
    assert facts["n_mobile_constraints"] == len(rigid) == working.getNumConstraints()
    assert facts["n_mixed_constraints"] == 0
    assert facts["initial_max_fixed_deviation_nm"] == max(solute) > 0
    assert facts["initial_max_mobile_deviation_nm"] == max(rigid) > 0
    assert (
        max(final_errors)
        == report["final_constraint_error"]
        <= facts["relative_constraint_tolerance"]
    )

    assert report["iterations"] == report["max_iterations"] == 1
    assert report["stop_reason"] == "iteration_budget" and report["converged"] is False
    assert (
        report["force_measure"]
        == "last_objective_gradient_rms_including_constraint_penalties"
    )
    objective = report["optimizer_history"]["rows"][0]["objective_gradient_rms"]
    assert puw.get_value(report["force_rms"], to_unit="kJ/(mol*nm)") == objective
    assert puw.get_value(
        report["force_tolerance"], to_unit="kJ/(mol*nm)"
    ) == pytest.approx(10 * np.sqrt(len(mobile) / len(after[0])))
    # Evaluate the published pose independently with the trusted masses and
    # all original constraints, without projecting the fixed solute.
    context = openmm.Context(
        original,
        openmm.VerletIntegrator(0.001),
        openmm.Platform.getPlatformByName("CPU"),
        {"Threads": "1"},
    )
    context.setPositions(after[0] * unit.nanometer)
    state = context.getState(getEnergy=True, getForces=True)
    assert state.getPotentialEnergy().value_in_unit(
        unit.kilojoule_per_mole
    ) == pytest.approx(puw.get_value(report["final_energy"], to_unit="kJ/mol"))
    forces = state.getForces(asNumpy=True).value_in_unit(
        unit.kilojoule_per_mole / unit.nanometer
    )
    assert facts["final_mobile_physical_force_rms_kj_mol_nm"] == pytest.approx(
        np.sqrt(np.mean(forces[mobile] ** 2))
    )
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    outputs = view.operations[0]["outputs"]
    assert outputs["solvent_relaxation"] == facts
    assert outputs["minimization"]["stop_reason"] == "iteration_budget"
    assert (
        outputs["local_model"]["final_positions_nm_sha256"]
        == facts["final_coordinates_nm_sha256"]
    )

    report["parameterization"]["request"]["random_seed"] = -1
    report["dry_atom_map"]["source_to_output_atom_indices"][0] = -1
    assert model["report"] == construction
    np.testing.assert_array_equal(_nm(model["coordinates"]), before)
    assert (
        mc.verify_solvated_amber_model(**inputs["model_inputs"], solvated_model=model)[
            "status"
        ]
        == "verified"
    )
    # Substituting the endpoint in the original construction must fail verification.
    changed = dict(model, molecular_system=new, coordinates=new.structures.coordinates)
    assert (
        mc.verify_solvated_amber_model(
            **inputs["model_inputs"], solvated_model=changed
        )["status"]
        == "mismatch"
    )


@pytest.mark.parametrize(
    "change",
    [
        {"model_inputs": None},
        {"max_iterations": 0},
        {"return_report": False},
        {"in_place": True},
        {"method": "FIRE"},
        {"mobile_selection": None},
        {"recipe": {}},
    ],
)
def test_requires_explicit_bounded_detached_profile(inputs, change):
    with pytest.raises(ArgumentConflictError):
        mc.potential_energy_minimization(**(inputs | change))


def test_no_callback_leaves_constrained_convergence_unknown(inputs):
    result = mc.potential_energy_minimization(
        **inputs, force_tolerance="1e12 kJ/(mol*nm)"
    )
    report = result["report"]
    assert report["stop_reason"] == "engine_returned"
    assert report["iterations"] == 0
    assert report["converged"] is None and report["force_rms"] is None
    assert report["solvent_relaxation"]["final_mobile_physical_force_rms_kj_mol_nm"] > 0


def test_rejects_ambiguous_or_stale_inputs_before_execution(inputs, monkeypatch):
    def forbid(*args, **kwargs):
        pytest.fail("An unverified model reached the working copy.")

    monkeypatch.setattr(adapter, "_fixed_copy", forbid)
    model = inputs["prepared_model"]
    for ambiguous in (
        inputs["model_inputs"]["prepared_model"],
        dict(model, source_filename="dry.prmtop"),
    ):
        with pytest.raises(ArgumentConflictError):
            mc.potential_energy_minimization(**dict(inputs, prepared_model=ambiguous))
    with pytest.raises(ArgumentError):
        mc.potential_energy_minimization(
            **(inputs | dict(model_inputs={"prepared_model": model}))
        )
    with pytest.raises(ArgumentError):
        mc.potential_energy_minimization(
            **(inputs | dict(molecular_system=inputs["molecular_system"].copy()))
        )
    mobile = inputs["mobile_selection"]
    for selection in (mobile[1:], np.r_[mobile[:-1], 0], "all"):
        with pytest.raises(ArgumentError):
            mc.potential_energy_minimization(
                **(inputs | dict(mobile_selection=selection))
            )
    stale = inputs["model_inputs"]["molecular_system"].copy()
    xyz = _nm(stale.structures.coordinates).copy()
    xyz[1, 0, 0] += 0.01
    stale.structures.coordinates = puw.quantity(xyz, "nm")
    wrong_inputs = dict(inputs["model_inputs"], molecular_system=stale)
    with pytest.raises(StructuralInconsistencyError):
        mc.potential_energy_minimization(**dict(inputs, model_inputs=wrong_inputs))
    changed = model["system"].__copy__()
    changed.removeConstraint(0)
    for fields in (
        dict(
            system=changed, report=model["report"] | dict(system_sha256=_sha(changed))
        ),
        dict(
            atom_map=model["atom_map"] | dict(generated_output_atom_indices=mobile[1:])
        ),
        dict(report=model["report"] | dict(coordinates_nm_sha256="stale")),
    ):
        with pytest.raises(StructuralInconsistencyError):
            mc.potential_energy_minimization(
                **(inputs | dict(prepared_model=model | fields))
            )


def test_constraint_crossing_the_partition_is_rejected():
    system = openmm.System()
    system.addParticle(12)
    system.addParticle(1)
    system.addConstraint(0, 1, 0.12)
    with pytest.raises(StructuralInconsistencyError):
        adapter._partition_constraints(
            system, np.array([True, False]), np.zeros((2, 3)), __name__
        )
