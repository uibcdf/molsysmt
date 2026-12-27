"""Exercise bounded integration through live OpenMM Context and Simulation objects."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw

mm = pytest.importorskip("openmm")


def _context(integrator, *, positions=True):
    system = mm.System()
    system.addParticle(12.0)
    system.addParticle(15.0)
    context = mm.Context(system, integrator, mm.Platform.getPlatformByName("Reference"))
    if positions:
        context.setPositions([[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]] * mm.unit.nanometer)
    return context


def test_run_steps_uses_live_velocities_and_continues_in_particle_order():
    context = _context(mm.VerletIntegrator(0.1))
    context.setStepCount(11)
    context.setTime(5 * mm.unit.picosecond)
    context.setVelocities([[1, 0, 0], [0, -2, 0]])

    result = msm.molecular_dynamics.run_steps(context, 3)
    endpoint, report = result["structures"], result["report"]
    assert report["platform"] == "Reference"
    assert report["integrator"] == "VerletIntegrator"
    assert report["steps_completed"] == 3
    assert (report["start_step"], report["final_step"]) == (11, 14)
    assert report["elapsed_time_ps"] == pytest.approx(0.3)
    coordinates, velocities, time, energy, box = msm.get(
        endpoint,
        coordinates=True,
        velocities=True,
        time=True,
        kinetic_energy=True,
        box=True,
    )
    np.testing.assert_allclose(
        puw.get_value(coordinates, to_unit="nm"), [[[0.4, 0.2, 0.3], [0.4, -0.1, 0.6]]]
    )
    np.testing.assert_allclose(
        puw.get_value(velocities, to_unit="nm/ps"), [[[1, 0, 0], [0, -2, 0]]]
    )
    np.testing.assert_allclose(puw.get_value(time, to_unit="ps"), [5.3])
    np.testing.assert_allclose(puw.get_value(energy, to_unit="kJ/mol"), [36.0])
    assert box is None

    continued = msm.molecular_dynamics.run_steps(context, 2)
    assert (continued["report"]["start_step"], continued["report"]["final_step"]) == (
        14,
        16,
    )
    np.testing.assert_allclose(
        puw.get_value(msm.get(continued["structures"], coordinates=True), to_unit="nm"),
        [[[0.6, 0.2, 0.3], [0.4, -0.5, 0.6]]],
    )
    np.testing.assert_array_equal(
        puw.get_value(msm.get(endpoint, coordinates=True), to_unit="nm"),
        puw.get_value(coordinates, to_unit="nm"),
    )


def test_run_steps_replays_addressed_velocity_draws_on_reference():
    def run(seed):
        integrator = mm.LangevinMiddleIntegrator(300, 1, 0.001)
        integrator.setRandomNumberSeed(34)
        context = _context(integrator)
        return msm.molecular_dynamics.run_steps(
            context, 5, temperature="300 K", random_seed=seed
        )

    first, replay, independent = run(71), run(71), run(72)
    for attribute in ("coordinates", "velocities"):
        first_values, replay_values, independent_values = [
            puw.get_value(msm.get(result["structures"], **{attribute: True}))
            for result in (first, replay, independent)
        ]
        np.testing.assert_array_equal(first_values, replay_values)
        assert not np.array_equal(first_values, independent_values)
    assert first["report"]["velocity_seed"] == 71
    assert first["report"]["velocity_temperature_kelvin"] == 300


def test_run_steps_keeps_simulation_reporters_and_live_box():
    from openmm.app import Simulation, Topology

    system = mm.System()
    system.addParticle(12)
    force = mm.CustomExternalForce("periodicdistance(x, y, z, 0, 0, 0)^2")
    force.addParticle(0, [])
    system.addForce(force)
    simulation = Simulation(
        Topology(),
        system,
        mm.VerletIntegrator(0.01),
        mm.Platform.getPlatformByName("Reference"),
    )
    simulation.context.setPeriodicBoxVectors(*np.diag([3.0, 4.0, 5.0]))
    simulation.context.setPositions([[0.1, 0.0, 0.0]])

    class Reporter:
        def __init__(self):
            self.steps = []

        def describeNextReport(self, simulation):
            return {"steps": 2, "include": ["positions"], "periodic": False}

        def report(self, simulation, state):
            self.steps.append(state.getStepCount())

    recorder = Reporter()
    simulation.reporters.append(recorder)
    result = msm.molecular_dynamics.run_steps(simulation, 5)
    assert recorder.steps == [2, 4]
    box = msm.get(result["structures"], box=True)
    np.testing.assert_array_equal(
        puw.get_value(box, to_unit="nm"), [np.diag([3, 4, 5])]
    )


@pytest.mark.parametrize("steps", [0, -1, True, 2.0, 2**31])
def test_run_steps_rejects_invalid_budget_before_touching_the_engine(steps):
    context = _context(mm.VerletIntegrator(0.1))
    with pytest.raises(msm.ArgumentError, match="n_steps"):
        msm.molecular_dynamics.run_steps(context, steps)
    assert context.getStepCount() == 0


def test_run_steps_rejects_unpaired_velocity_options_and_preserves_engine_failure():
    context = _context(mm.VerletIntegrator(0.1), positions=False)
    with pytest.raises(msm.ArgumentConflictError):
        msm.molecular_dynamics.run_steps(context, 1, temperature="300 K")
    with pytest.raises(msm.ArgumentError, match="random_seed"):
        msm.molecular_dynamics.run_steps(context, 1, temperature="300 K", random_seed=0)
    with pytest.raises(RuntimeError, match="failed after 0 of 1") as failure:
        msm.molecular_dynamics.run_steps(context, 1)
    assert isinstance(failure.value.__cause__, mm.OpenMMException)


def test_concatenated_endpoints_keep_their_instantaneous_observables():
    system = mm.System()
    spring = mm.HarmonicBondForce()
    spring.addBond(0, 1, 0.4, 100.0)
    spring.setUsesPeriodicBoundaryConditions(True)
    system.addForce(spring)
    system.addParticle(12.0)
    system.addParticle(15.0)
    context = mm.Context(
        system, mm.VerletIntegrator(0.01), mm.Platform.getPlatformByName("Reference")
    )
    context.setPositions([[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]])
    context.setVelocities([[1, 0, 0], [0, -2, 0]])
    endpoints = [
        msm.molecular_dynamics.run_steps(context, n)["structures"] for n in (2, 3)
    ]
    result = msm.concatenate_structures(endpoints, attribute_policy="strict")
    for key, unit in (
        ("coordinates", "nm"),
        ("velocities", "nm/ps"),
        ("box", "nm"),
        ("time", "ps"),
        ("potential_energy", "kJ/mol"),
        ("kinetic_energy", "kJ/mol"),
    ):

        def read(item, key=key, unit=unit):
            return puw.get_value(msm.get(item, **{key: True}), to_unit=unit)

        expected = np.concatenate([read(source) for source in endpoints])
        assert expected.shape[0] == 2
        np.testing.assert_array_equal(read(result), expected)
    assert context.getStepCount() == 5
