"""Read the minimizer's evidence after closing the recording session."""

import re
from hashlib import sha256

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import UnusedMechanicalParametersWarning

openmm = pytest.importorskip("openmm")
recorda = pytest.importorskip("recorda")
minimize = msm.molecular_mechanics.potential_energy_minimization


@pytest.fixture
def peptide():
    return msm.convert(msm.systems["trialanine"]["ala3.pdb"])


def _digest(source):
    xyz = puw.get_value(source.structures.coordinates, to_unit="nm")
    return sha256(np.ascontiguousarray(xyz, dtype="<f8")).hexdigest()


def _outputs(receipt):
    journal = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    parent = next(op for op in journal.operations if op["id"] == receipt.operation_id)
    return parent["outputs"]


@pytest.mark.parametrize("in_place", [False, True])
def test_parent_identifies_temporary_model_and_coordinate_writeback(
    peptide, tmp_path, in_place
):
    if in_place:
        msm.set(peptide, forcefield="AMBER14")
    start = _digest(peptide)
    options = dict(platform="Reference", max_iterations=2)
    reference = minimize(peptide, **options)
    policy = recorda.CapturePolicy(profiles=["molecular_mechanics"])
    with recorda.session("min", path=tmp_path / "min.jsonl", capture_policy=policy):
        result, receipt = minimize(
            peptide, in_place=in_place, return_recorda=True, **options
        )
    assert len(receipt.operations) == 1
    assert (result is None) == in_place
    target = peptide if in_place else result
    facts = _outputs(receipt)
    model = facts["model_selection"]
    assert model["source"] == "on_demand"
    assert model["forcefield"] == "AMBER14"
    assert model["control_origins"]["forcefield"] == (
        "stored" if in_place else "molsysmt_default"
    )
    assert model["n_constraints"] == 17
    assert model["n_particles"] == 33
    assert model["nonbonded"][0]["method"] == "no_cutoff"
    assert model["initial_positions_nm_sha256"] == start
    assert model["final_positions_nm_sha256"] == _digest(target) == _digest(reference)
    assert start != _digest(target)
    system = msm.convert(target, to_form="openmm.System", water_model="TIP3P")
    assert (
        model["system_sha256"]
        == sha256(openmm.XmlSerializer.serialize(system).encode()).hexdigest()
    )
    update = facts["coordinate_update"]
    assert update["in_place"] is in_place
    assert update["target_form"] == "molsysmt.MolSys"
    assert update["stored_mechanics"]["settings"] == (
        ["forcefield"] if in_place else []
    )
    assert update["stored_mechanics"]["forcefield"] == ("AMBER14" if in_place else None)
    assert update["stored_mechanics"]["n_particles"] is None
    assert update["stored_mechanics"]["n_parameter_sets"] == 0
    stop = facts["minimization"]
    assert stop["iterations"] == 2 and stop["stop_reason"] == "iteration_budget"
    assert stop["initial_energy_kj_mol"] > stop["final_energy_kj_mol"]


@pytest.mark.parametrize("supplied", [False, True])
def test_mapped_model_origin_and_saved_request_are_separate(
    peptide, tmp_path, supplied
):
    msm.set(peptide, forcefield="AMBER14")
    peptide.save_mechanical_parameters()
    recipe = dict(forcefield="CHARMM36", constraints=None, rigid_water=False)
    if supplied:
        model = msm.third_party.openmm.build_parameterized_system(peptide, {}, **recipe)
        options = dict(prepared_model=model)
    else:
        options = dict(recipe=recipe)
    with recorda.session("mapped", path=tmp_path / "mapped.jsonl"):
        result, receipt = minimize(
            peptide,
            platform="Reference",
            mobile_selection="all",
            max_iterations=2,
            return_recorda=True,
            **options,
        )
    facts = _outputs(receipt)
    choice = facts["model_selection"]
    assert choice["source"] == ("prepared_model" if supplied else "recipe")
    assert choice["forcefield"] == "CHARMM36"
    assert choice["n_constraints"] == 0
    if supplied:
        assert choice["control_origins"] == {}
    else:
        assert choice["control_origins"]["forcefield"] == "recipe"
    stored = facts["coordinate_update"]["stored_mechanics"]
    assert (
        stored["forcefield"]
        == result.get_mechanical_parameters().forcefield
        == "AMBER14"
    )
    assert stored["n_parameter_sets"] == 1 and stored["n_particles"] is None
    assert facts["local_model"]["final_positions_nm_sha256"] == _digest(result)


def test_live_context_uses_current_state_and_active_force_groups(tmp_path):
    from openmm import unit

    system = openmm.System()
    system.addParticle(12)
    for group, force in enumerate(("scale*x*x", "1000*(x-2)^2")):
        term = openmm.CustomExternalForce(force)
        if group == 0:
            term.addGlobalParameter("scale", 5.0)
        term.addParticle(0, [])
        term.setForceGroup(group)
        system.addForce(term)
    integrator = openmm.VerletIntegrator(0.001)
    integrator.setIntegrationForceGroups({0})
    context = openmm.Context(
        system, integrator, openmm.Platform.getPlatformByName("Reference")
    )
    context.setParameter("scale", 20.0)
    context.setPositions([[1, 0, 0]] * unit.nanometer)
    with recorda.session("live", path=tmp_path / "live.jsonl"):
        _, receipt = minimize(context, in_place=True, return_recorda=True)
    facts = _outputs(receipt)
    choice = facts["model_selection"]
    assert choice["source"] == "provided_engine_model"
    assert choice["forcefield"] is None and choice["control_origins"] == {}
    assert choice["global_parameters"] == {"scale": 20.0}
    assert facts["minimization"]["active_force_groups"] == 1
    assert facts["minimization"]["initial_energy_kj_mol"] == pytest.approx(20.0)
    assert facts["coordinate_update"]["stored_mechanics"] is None


def test_no_output_capture_skips_additional_model_inspection(
    peptide, tmp_path, monkeypatch
):
    def forbidden(*args, **kwargs):
        pytest.fail("Disabled output capture serialized the temporary model")

    monkeypatch.setattr(openmm.XmlSerializer, "serialize", forbidden)
    policy = recorda.CapturePolicy(profiles=["molecular_mechanics"], outputs=False)
    with recorda.session(
        "limited", path=tmp_path / "limited.jsonl", capture_policy=policy
    ):
        result, receipt = minimize(
            peptide, platform="Reference", max_iterations=2, return_recorda=True
        )
    assert _digest(result) != _digest(peptide)
    assert _outputs(receipt) == {}


@pytest.mark.parametrize("capture", [True, False])
def test_rejected_charge_override_preserves_failure_and_capture_policy(
    peptide, tmp_path, capture
):
    msm.set(peptide, partial_charge=puw.quantity(np.zeros(33), "elementary_charge"))
    before = _digest(peptide)
    path = tmp_path / "failed.jsonl"
    policy = recorda.CapturePolicy(profiles=["molecular_mechanics"], outputs=capture)
    with recorda.session("failed", path=path, capture_policy=policy):
        with pytest.raises(msm.UnsupportedMechanicalControlError) as caught:
            minimize(peptide, platform="Reference", in_place=True, return_recorda=True)
    operation_id = re.search(r"operation_id=([0-9a-f-]+)", str(caught.value.__notes__))[
        1
    ]
    journal = recorda.inspect_operation(path, operation_id)
    assert journal.status == "failed"
    assert _digest(peptide) == before
    (failed,) = journal.operations
    assert failed["exception"]["message"]["kind"] == "omitted"
    expected = dict(reason="unsupported_mechanical_controls", fields=["partial_charge"])
    assert failed["outputs"] == ({"rejection": expected} if capture else {})


def test_fixed_particles_distinguish_original_from_working_system(peptide, tmp_path):
    prepared = msm.third_party.openmm.build_parameterized_system(
        peptide, {}, constraints=None, rigid_water=False
    )
    original = prepared["system"]
    working = msm.third_party.openmm.build_system_with_fixed_particles(
        original, list(range(1, original.getNumParticles()))
    )
    with recorda.session("fixed", path=tmp_path / "fixed.jsonl"):
        _, receipt = minimize(
            peptide,
            platform="Reference",
            prepared_model=prepared,
            mobile_selection=[0],
            max_iterations=2,
            return_recorda=True,
        )
    outputs = _outputs(receipt)
    initial_id = sha256(openmm.XmlSerializer.serialize(original).encode()).hexdigest()
    working_id = sha256(openmm.XmlSerializer.serialize(working).encode()).hexdigest()
    assert initial_id != working_id
    assert outputs["local_model"]["system_sha256"] == initial_id
    assert outputs["model_selection"]["working_system_sha256"] == working_id
    assert outputs["minimization"]["engine_force_tolerance_kj_mol_nm"] == pytest.approx(
        10 / np.sqrt(peptide.get_n_atoms())
    )


def test_borrowed_session_keeps_ordinary_result_and_convergence(peptide, tmp_path):
    reference = minimize(peptide, platform="Reference")
    path = tmp_path / "borrowed.jsonl"
    with recorda.session("borrowed", path=path):
        observed = minimize(peptide, platform="Reference")
    parent = recorda.inspect(path).operations[0]
    assert (
        parent["name"] == "molsysmt.molecular_mechanics.potential_energy_minimization"
    )
    assert parent["outputs"]["minimization"]["converged"] is True
    assert _digest(observed) == _digest(reference)


@pytest.mark.parametrize("stored", [False, True])
def test_fire_records_how_the_automatic_recipe_was_selected(peptide, tmp_path, stored):
    if stored:
        msm.set(peptide, forcefield="AMBER14")
    with recorda.session("fire", path=tmp_path / "fire.jsonl"):
        _, receipt = minimize(
            peptide,
            method="FIRE",
            platform="Reference",
            max_iterations=1,
            return_report=True,
            return_recorda=True,
        )
    choice = _outputs(receipt)["model_selection"]
    assert choice["source"] == "on_demand"
    assert choice["forcefield"] == "AMBER14"
    assert choice["control_origins"]["forcefield"] == (
        "stored" if stored else "molsysmt_default"
    )
    assert choice["control_origins"]["constraints"] == "local_default"
    assert choice["n_constraints"] == 0


@pytest.mark.parametrize("supplied", [False, True])
def test_exclusions_follow_the_current_carrier_at_each_call(
    peptide, tmp_path, supplied
):
    n = peptide.get_n_atoms()
    msm.set(peptide, partial_charge=np.zeros(n))
    recipe = dict(forcefield="AMBER14", constraints=None, rigid_water=False)
    options = dict(recipe=recipe)
    path = tmp_path / "exclusions.jsonl"
    with recorda.session("exclusions", path=path):
        if supplied:
            with pytest.warns(
                UnusedMechanicalParametersWarning, match="partial_charge"
            ):
                model, build = msm.third_party.openmm.build_parameterized_system(
                    peptide, {}, **recipe, return_recorda=True
                )
            options = dict(prepared_model=model)
            msm.set(peptide, partial_charge=None)
        particles = dict(
            atom_to_particle=np.arange(n),
            mass=puw.quantity(np.ones(n), "Da"),
            charge=puw.quantity(np.zeros(n), "elementary_charge"),
            sigma=puw.quantity(np.zeros(n), "nm"),
            epsilon=puw.quantity(np.zeros(n), "kJ/mol"),
        )
        msm.set(peptide, particle_parameters=particles)
        before = _digest(peptide)
        with pytest.warns(
            UnusedMechanicalParametersWarning, match="particle_parameters"
        ) as warnings:
            result, receipt = minimize(
                peptide,
                platform="Reference",
                mobile_selection="all",
                in_place=True,
                max_iterations=2,
                return_report=True,
                return_recorda=True,
                **options,
            )
    assert len(warnings) == 1
    expected = ["particle_parameters"]
    if supplied:
        assert _outputs(build)["openmm_parameterization"][
            "unused_stored_parameters"
        ] == ["partial_charge"]
        assert model["report"]["unused_stored_parameters"] == ["partial_charge"]
    else:
        expected.insert(0, "partial_charge")
    choice = result["report"]["model_selection"]
    assert choice["source"] == ("prepared_model" if supplied else "recipe")
    assert choice["unused_stored_parameters"] == expected
    facts = _outputs(receipt)
    for key, value in choice.items():
        assert facts["model_selection"][key] == value
    check = facts["parameterization_check"]
    assert check["status"] == "verified"
    assert check["stored_parameters"]["changed"] is supplied
    if supplied:
        assert (
            check["stored_parameters"]["construction_sha256"]
            == _outputs(build)["openmm_parameterization"]["stored_parameters_sha256"]
        )
    assert facts["coordinate_update"]["stored_mechanics"]["n_particles"] == n
    assert _digest(peptide) != before
    stored = msm.get(peptide, particle_parameters=True)
    np.testing.assert_array_equal(
        puw.get_value(stored["mass"], to_unit="Da"), np.ones(n)
    )
