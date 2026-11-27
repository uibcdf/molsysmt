"""Exercise configured Integrator ownership and initialization."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentConflictError

openmm = pytest.importorskip("openmm")


def test_configured_integrator_initializes_a_repeatable_reference_context():
    system = openmm.System()
    system.addParticle(12)
    trajectories = []
    for _ in range(2):
        integrator = openmm.LangevinMiddleIntegrator(290, 2, 0.001)
        integrator.setRandomNumberSeed(7)
        context = msm.convert(
            system,
            to_form="openmm.Context",
            integrator=integrator,
            platform="Reference",
        )
        assert context.getIntegrator().getRandomNumberSeed() == 7
        assert (
            context.getIntegrator().getStepSize().value_in_unit(openmm.unit.picosecond)
            == 0.001
        )
        assert (
            context.getIntegrator()
            .getFriction()
            .value_in_unit(openmm.unit.picosecond**-1)
            == 2
        )
        context.setPositions([[0, 0, 0]])
        context.setVelocities([[0, 0, 0]])
        integrator.step(4)
        trajectories.append(
            context.getState(getPositions=True).getPositions(asNumpy=True)._value
        )
        with pytest.raises(openmm.OpenMMException, match="already bound") as error:
            msm.convert(
                system,
                to_form="openmm.Context",
                integrator=integrator,
                platform="Reference",
            )
        assert any(
            "separate unbound Integrator" in note for note in error.value.__notes__
        )
        del context
    assert np.any(trajectories[0] != 0)
    np.testing.assert_array_equal(*trajectories)


def test_configured_integrator_on_native_molsys_and_conflicting_controls(
    alanine_molsys,
):
    source = msm.extract(alanine_molsys, structure_indices=0)
    integrator = openmm.VerletIntegrator(0.0015)
    with pytest.raises(ArgumentConflictError, match="time_step"):
        msm.convert(
            source,
            to_form="openmm.Context",
            integrator=integrator,
            time_step="3 fs",
            platform="Reference",
        )
    context = msm.convert(
        source,
        to_form="openmm.Context",
        integrator=integrator,
        platform="Reference",
    )
    assert context.getSystem().getNumParticles() == source.get_n_atoms()
    assert (
        context.getIntegrator().getStepSize().value_in_unit(openmm.unit.femtosecond)
        == 1.5
    )
    assert np.isfinite(context.getState(getEnergy=True).getPotentialEnergy()._value)
