import numpy as np
import pytest

from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt.third_party.openmm import build_system_with_fixed_particles

openmm = pytest.importorskip("openmm")


@pytest.mark.parametrize("nested", [False, True])
def test_freezing_preserves_centroid_energies_and_forces(nested):
    system = openmm.System()
    system.addParticle(1)
    system.addParticle(1)
    centroid = openmm.CustomCentroidBondForce(1, "500*x1^2")
    centroid.addBond([centroid.addGroup([0, 1])], [])
    if nested:
        force = openmm.CustomCVForce("centroid")
        force.addCollectiveVariable("centroid", centroid)
    else:
        force = centroid
    system.addForce(force)
    fixed = build_system_with_fixed_particles(system, [0])
    assert system.getParticleMass(0).value_in_unit(openmm.unit.dalton) == 1
    assert fixed.getParticleMass(0).value_in_unit(openmm.unit.dalton) == 0

    def evaluate(model, first, second):
        context = openmm.Context(
            model,
            openmm.VerletIntegrator(0.001),
            openmm.Platform.getPlatformByName("Reference"),
        )
        context.setPositions([[first, 0, 0], [second, 0, 0]])
        state = context.getState(getEnergy=True, getForces=True)
        energy = state.getPotentialEnergy().value_in_unit(
            openmm.unit.kilojoule_per_mole
        )
        force = state.getForces(asNumpy=True)[1, 0]
        return energy, force.value_in_unit(
            openmm.unit.kilojoule_per_mole / openmm.unit.nanometer
        )

    np.testing.assert_allclose(evaluate(fixed, 0, 0.4), [20, -100])
    for pose in ((0, 0.4), (-0.3, 0.1)):
        np.testing.assert_array_equal(evaluate(fixed, *pose), evaluate(system, *pose))


def test_unsupported_distance_constraint_preserves_source():
    system = openmm.System()
    system.addParticle(1)
    system.addParticle(1)
    system.addConstraint(0, 1, 0.1)
    with pytest.raises(StructuralInconsistencyError, match="unconstrained"):
        build_system_with_fixed_particles(system, [0])
    assert system.getNumConstraints() == 1
    assert system.getParticleMass(0).value_in_unit(openmm.unit.dalton) == 1
