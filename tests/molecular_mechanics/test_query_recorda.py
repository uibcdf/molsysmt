"""Compare recorded mechanics queries with independent engine observations."""

import inspect
from hashlib import sha256
from unittest.mock import Mock

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw

mm = pytest.importorskip("openmm")
recorda = pytest.importorskip("recorda")
mechanics = msm.molecular_mechanics


@pytest.fixture(autouse=True)
def journal(tmp_path, monkeypatch):
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))


def _outputs(view):
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    assert reopened == view
    return reopened.operations[0]["outputs"]


@pytest.fixture
def context():
    system = mm.System()
    for _ in range(2):
        system.addParticle(12)
    force = mm.CustomBondForce("scale*r")
    force.addGlobalParameter("scale", 10.0)
    force.addBond(0, 1)
    force.setForceGroup(4)
    system.addForce(force)
    context = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    context.setPositions([[0, 0, 0], [0.25, 0, 0]])
    context.setParameter("scale", 8.0)
    return context


def test_static_queries_use_declared_model_without_reading_live_state(
    context, monkeypatch
):
    monkeypatch.setattr(
        context, "getState", lambda **kw: pytest.fail("static inspection read a State")
    )
    recipe, view = mechanics.get_model_recipe(context, return_recorda=True)
    model = _outputs(view)["model_recipe"]
    count, view = mechanics.get_degrees_of_freedom(context, return_recorda=True)
    dof = _outputs(view)["degrees_of_freedom"]
    system_hash = sha256(
        mm.XmlSerializer.serialize(context.getSystem()).encode()
    ).hexdigest()
    assert dof["system_sha256"] == model["system_sha256"] == system_hash
    assert dof["system_source"] == "openmm.Context"
    assert model["provenance"] == recipe["provenance"] == "provided_parameterized_model"
    assert model["control_origins"] == {} and model["source_structure_indices"] == []
    assert model["n_particles"] == dof["n_mobile"] == 2
    assert dof["count"] == count == 6


def test_mobility_evidence_distinguishes_dependent_and_fixed_particles():
    system = mm.System()
    for mass in (12, 12, 0, 0, 0):
        system.addParticle(mass)
    system.setVirtualSite(2, mm.TwoParticleAverageSite(0, 1, 0.5, 0.5))
    system.addConstraint(0, 1, 0.1)
    system.addConstraint(3, 4, 0.1)
    system.addForce(mm.CMMotionRemover())
    for definition, correction in [("mechanical", 0), ("kinetic_temperature", 3)]:
        count, view = mechanics.get_degrees_of_freedom(
            system, definition=definition, return_recorda=True
        )
        facts = _outputs(view)["degrees_of_freedom"]
        assert facts["definition"] == definition and facts["n_virtual_sites"] == 1
        assert facts["n_particles"] == 5 and facts["n_mobile"] == 2
        assert facts["n_constraints"] == 2 and facts["n_mobile_constraints"] == 1
        assert (
            facts["removes_center_of_mass"]
            and facts["momentum_correction"] == correction
        )
        assert count == facts["count"] == 5 - correction


def test_recipe_keeps_unit_bearing_settings_and_records_nm():
    system = mm.System()
    system.addParticle(12)
    force = mm.NonbondedForce()
    force.addParticle(0, 0.3, 0)
    force.setNonbondedMethod(force.CutoffNonPeriodic)
    force.setCutoffDistance(1.2)
    system.addForce(force)
    with puw.context(
        standard_units=["angstrom", "kcal/mol", "ps", "K", "radians", "e"]
    ):
        recipe, view = mechanics.get_model_recipe(system, return_recorda=True)
        settings = recipe["effective"]["nonbonded"][0]
        assert puw.get_value(
            settings["cutoff_distance"], to_unit="angstrom"
        ) == pytest.approx(12)
        measured = _outputs(view)["model_recipe"]["nonbonded"][0]
        assert measured["cutoff_distance_nm"] == pytest.approx(1.2)


@pytest.mark.parametrize("groups, expected", [(None, 2.0), ([4, 4], 2.0), ([], 0.0)])
def test_energy_and_forces_bind_one_live_state_each(
    context, groups, expected, monkeypatch
):
    read = Mock(wraps=context.getState)
    monkeypatch.setattr(context, "getState", read)
    energy, view = mechanics.get_potential_energy(
        context, force_groups=groups, return_recorda=True
    )
    measured = _outputs(view)["potential_energy"]
    assert read.call_count == 1
    assert (
        measured["energy_kj_mol"] == puw.get_value(energy, to_unit="kJ/mol") == expected
    )
    assert measured["force_groups"] == (None if groups is None else sorted(set(groups)))
    forces, view = mechanics.get_forces(
        context, selection=[1, 0, 1], structure_indices=[0, 0], return_recorda=True
    )
    outputs = _outputs(view)
    assert read.call_count == 2
    model = outputs["force_model"]
    assert model["n_states_evaluated"] == 1
    for key in (
        "system_sha256",
        "coordinates_nm_sha256",
        "box_nm",
        "global_parameters_sha256",
    ):
        assert measured[key] == model[key]
    for entry in (model, measured):
        assert entry["platform"] == "Reference" and entry["global_parameters"] == {
            "scale": 8.0
        }
        assert entry["parameter_synchronization"] == "unverified"
    assert outputs["force_axes"] == dict(
        atom_indices=[1, 0, 1], structure_indices=[0, 0]
    )
    assert outputs["potential_forces"]["shape"] == [2, 3, 3]
    np.testing.assert_allclose(
        puw.get_value(forces, to_unit="kJ/(mol*nm)")[:, :, 0], [[-8, 8, -8]] * 2
    )


def test_decomposition_reads_active_parameters_despite_later_unapplied_edits(context):
    force = context.getSystem().getForce(0)
    force.setEnergyFunction("scale*r+100")
    result, view = mechanics.get_potential_energy(
        context, decomposition=True, return_recorda=True
    )
    facts = _outputs(view)["potential_energy"]
    assert facts["parameter_synchronization"] == "unverified"
    assert facts["energy_kj_mol"] == 2.0 and facts["terms_kj_mol"] == [2.0]
    assert facts["decomposition"] and not facts["isolated_copy"]
    assert puw.get_value(next(iter(result.values())), to_unit="kJ/mol") == 2.0


def test_reconstructed_model_and_isolated_decomposition_agree(alanine_molsys):
    source = msm.extract(alanine_molsys, structure_indices=0)
    recipe, view = mechanics.get_model_recipe(source, return_recorda=True)
    model = _outputs(view)["model_recipe"]
    assert model["control_origins"] == {
        k: v["origin"] for k, v in recipe["requested"].items()
    }
    assert (
        model["source_structure_indices"] == [0]
        and model["resources"] == recipe["resources"]
    )
    terms, view = mechanics.get_potential_energy(
        source, decomposition=True, platform="Reference", return_recorda=True
    )
    measured = _outputs(view)["potential_energy"]
    assert measured["system_sha256"] == model["system_sha256"]
    assert measured["isolated_copy"] and measured["context_source"] == "converted"
    assert measured["n_terms"] == len(terms)
    assert measured["terms_kj_mol"] == pytest.approx(
        [puw.get_value(t, to_unit="kJ/mol") for t in terms.values()]
    )
    assert sum(measured["terms_kj_mol"]) == pytest.approx(
        measured["energy_kj_mol"], abs=1e-5
    )


@pytest.mark.parametrize(
    "name",
    [
        "get_model_recipe",
        "get_degrees_of_freedom",
        "get_potential_energy",
        "get_forces",
    ],
)
def test_policy_disabled_for_each_query(context, name, tmp_path, monkeypatch):
    query = getattr(mechanics, name)
    flag = inspect.signature(query).parameters["return_recorda"]
    assert flag.kind == inspect.Parameter.KEYWORD_ONLY and flag.default is False
    with pytest.raises(msm.ArgumentError):
        query(context, return_recorda=1)
    monkeypatch.setattr(
        mm.XmlSerializer, "serialize", lambda *a: pytest.fail("disabled XML capture")
    )
    query(context)
    assert not list(tmp_path.glob("*.jsonl"))
    policy = recorda.CapturePolicy(profiles=["molecular_mechanics"], outputs=False)
    with recorda.session(
        "opt-out", path=tmp_path / "limited.jsonl", capture_policy=policy
    ):
        _, view = query(context, return_recorda=True)
    assert _outputs(view) == {}
