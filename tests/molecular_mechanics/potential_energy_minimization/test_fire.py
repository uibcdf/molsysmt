"""Checks against analytic gradients and an independent OpenMM context."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import StructuralInconsistencyError

mm = pytest.importorskip("openmm")
minimize = msm.molecular_mechanics.potential_energy_minimization


def _harmonic(x=0.02, k=1000):
    source = msm.extract(msm.build.build_peptide("Ala"), selection=[0, 1, 2, 3])
    xyz = np.full((4, 3), x, dtype=float)
    source.structures.set_coordinates(value=puw.quantity(xyz[None], "nm"))
    system = mm.System()
    force = mm.CustomExternalForce("0.5*k*(x^2+y^2+z^2)")
    force.addGlobalParameter("k", k)
    for i in range(4):
        system.addParticle(1)
        force.addParticle(i, [])
    force.setForceGroup(17)
    system.addForce(force)
    order = np.array([2, 0, 3, 1])
    mapping = dict(
        schema="molsysmt.atom_map@1",
        n_source_atoms=4,
        n_output_atoms=4,
        source_to_output_atom_indices=np.argsort(order),
        output_to_source_atom_indices=order,
        source_atom_ids=source.topology.atoms.atom_id.to_numpy(),
    )
    model = dict(
        system=system,
        coordinates=puw.quantity(xyz[order], "nm"),
        report=dict(atom_map=mapping),
    )
    return source, dict(method="FIRE", platform="Reference", prepared_model=model)


def _xyz(source):
    return puw.get_value(source.structures.get_coordinates(), to_unit="nm")[0]


def test_force_rms_uses_every_mobile_component():
    source, opts = _harmonic()
    trial = minimize(source, **opts, max_iterations=1, return_report=True)
    info = trial["report"]
    assert info["method"] == "FIRE" and info["experimental"]
    assert info["stop_reason"] == "iteration_budget" and not info["converged"]
    assert info["accepted_steps"] == 1
    # The initial Euclidean norm divided by 12 would already be below 10.
    np.testing.assert_allclose(_xyz(trial["molecular_system"]), 0.01999)
    assert puw.get_value(info["force_rms"], to_unit="kJ/(mol*nm)") == pytest.approx(
        19.99
    )
    with pytest.raises(StructuralInconsistencyError, match="iteration_budget"):
        minimize(source, **opts, max_iterations=1, in_place=True)
    np.testing.assert_array_equal(_xyz(source), 0.02)


def test_mobile_projection_convergence_and_recorda(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source, opts = _harmonic()
    opts["method"] = "fire"
    result, view = minimize(
        source,
        **opts,
        mobile_selection=[3, 0],
        force_tolerance="0.01 kJ/(mol*nm)",
        return_recorda=True,
        return_report=True,
        history_stride=3,
    )
    info = result["report"]
    assert info["converged"] and info["stop_reason"] == "force_tolerance"
    assert info["effective_max_iterations"] == 1000
    assert info["mobile_particle_indices"].tolist() == [2, 1]
    xyz = _xyz(result["molecular_system"])
    np.testing.assert_array_equal(xyz[[1, 2]], 0.02)
    np.testing.assert_array_equal(_xyz(source), 0.02)
    assert np.sqrt(np.mean((1000 * xyz[[3, 0]]) ** 2)) <= 0.01
    assert info["initial_energy"] > info["final_energy"]
    rows = info["optimizer_history"]["rows"]
    assert rows[0]["iteration"] == 1 and rows[-1]["iteration"] == info["iterations"]
    assert np.all(np.diff([r["potential_energy"] for r in rows]) <= 0)
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    facts = view.operations[0]["outputs"]
    assert facts["mobile"]["atom_indices"] == [3, 0]
    assert facts["minimization"]["stop_reason"] == info["stop_reason"]
    assert facts["minimization"]["force_rms_kj_mol_nm"] <= 0.01
    assert facts["minimization"]["settings"] == info["settings"]
    assert (
        facts["local_model"]["initial_positions_nm_sha256"]
        != facts["local_model"]["final_positions_nm_sha256"]
    )


@pytest.mark.parametrize("x,reason", [(0.001, "uphill"), (0.1, "displacement_limit")])
def test_rejected_trial_leaves_context_at_last_accepted_coordinates(x, reason):
    source, opts = _harmonic(x, 5e6)
    result = minimize(
        source, **opts, return_report=True, max_iterations=1, history_stride=1
    )
    info = result["report"]
    assert info["rejected_steps"][reason] == 1 and not info["accepted_steps"]
    assert info["initial_energy"] == info["final_energy"]
    assert info["optimizer_history"]["rows"][0]["status"] == reason
    np.testing.assert_array_equal(_xyz(result["molecular_system"]), x)


def test_zero_initial_force_and_constraints():
    source, opts = _harmonic(0)
    result = minimize(
        source, **opts, in_place=True, return_report=True, history_stride=1
    )
    assert result["molecular_system"] is None
    info = result["report"]
    assert info["iterations"] == 0 and info["converged"]
    assert info["optimizer_history"]["rows"] == []
    opts["prepared_model"]["system"].addConstraint(0, 1, 0.1)
    with pytest.raises(StructuralInconsistencyError, match="unconstrained"):
        minimize(source, **opts, in_place=True)
    np.testing.assert_array_equal(_xyz(source), 0)


def test_stalled_step_is_not_convergence():
    source, opts = _harmonic(0.1, 1e30)
    info = minimize(source, **opts, return_report=True, history_stride=100)["report"]
    assert not info["converged"] and info["stop_reason"] == "step_underflow"
    assert info["optimizer_history"]["rows"][-1]["iteration"] == info["iterations"]


def test_mapped_model_rescores_on_unmodified_system(alanine_molsys):
    source = alanine_molsys
    model = msm.third_party.openmm.build_parameterized_system(
        source, {}, constraints=None
    )
    result = minimize(
        source,
        method="FIRE",
        platform="Reference",
        prepared_model=model,
        return_report=True,
    )
    info = result["report"]
    assert info["converged"]
    context = mm.Context(
        model["system"],
        mm.VerletIntegrator(0.001),
        mm.Platform.getPlatformByName("Reference"),
    )
    context.setPositions(
        _xyz(result["molecular_system"])[
            info["atom_map"]["output_to_source_atom_indices"]
        ]
    )
    state = context.getState(getEnergy=True, getForces=True)
    force = state.getForces(asNumpy=True).value_in_unit(
        mm.unit.kilojoule_per_mole / mm.unit.nanometer
    )
    assert np.sqrt(np.mean(force**2)) == pytest.approx(
        puw.get_value(info["force_rms"], to_unit="kJ/(mol*nm)")
    )
    assert state.getPotentialEnergy().value_in_unit(
        mm.unit.kilojoule_per_mole
    ) == pytest.approx(puw.get_value(info["final_energy"], to_unit="kJ/mol"))
