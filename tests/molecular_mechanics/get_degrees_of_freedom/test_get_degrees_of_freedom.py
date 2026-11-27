"""Qualify the independent mechanical and kinetic degree-of-freedom counts."""

import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError

openmm = pytest.importorskip("openmm")


@pytest.mark.parametrize(
    (
        "masses",
        "constraint_pairs",
        "virtual_site",
        "remove_momentum",
        "mechanical",
        "kinetic",
    ),
    [
        ([12, 12], [], False, False, 6, 6),
        ([12, 12], [(0, 1)], False, False, 5, 5),
        ([12, 0], [], False, False, 3, 3),
        ([12, 12, 0], [], True, False, 6, 6),
        ([12, 12, 0], [(0, 1)], True, True, 5, 2),
        ([12, 12, 12], [], False, True, 9, 6),
        ([0, 0], [(0, 1)], False, True, 0, 0),
    ],
)
def test_conventions_for_parameterized_systems(
    masses, constraint_pairs, virtual_site, remove_momentum, mechanical, kinetic
):
    system = openmm.System()
    for mass in masses:
        system.addParticle(mass)
    if virtual_site:
        system.setVirtualSite(2, openmm.TwoParticleAverageSite(0, 1, 0.5, 0.5))
    for first, second in constraint_pairs:
        system.addConstraint(first, second, 0.1)
    if remove_momentum:
        system.addForce(openmm.CMMotionRemover())
        system.addForce(openmm.CMMotionRemover())

    count = msm.molecular_mechanics.get_degrees_of_freedom
    assert count(system) == mechanical
    assert count(system, definition="kinetic_temperature") == kinetic
    assert system.getNumParticles() == len(masses)
    assert system.getNumConstraints() == len(constraint_pairs)


def test_live_openmm_context_and_simulation_share_the_parameterized_count():
    from openmm import app

    system = openmm.System()
    for mass in (12, 12, 0):
        system.addParticle(mass)
    system.setVirtualSite(2, openmm.TwoParticleAverageSite(0, 1, 0.5, 0.5))
    system.addForce(openmm.CMMotionRemover())
    simulation = app.Simulation(
        app.Topology(),
        system,
        openmm.VerletIntegrator(0.001),
        openmm.Platform.getPlatformByName("Reference"),
    )
    for value in (simulation, simulation.context):
        assert msm.molecular_mechanics.get_degrees_of_freedom(value) == 6
        assert (
            msm.molecular_mechanics.get_degrees_of_freedom(
                value, definition="kinetic_temperature"
            )
            == 3
        )


def test_native_model_counts_the_same_as_its_explicit_openmm_system(alanine_molsys):
    source = msm.extract(alanine_molsys, structure_indices=0)
    system = msm.convert(source, to_form="openmm.System")
    count = msm.molecular_mechanics.get_degrees_of_freedom
    assert count(source) == count(system)
    assert count(source, definition="kinetic_temperature") == count(source) - 3
    with pytest.raises(ArgumentError, match="definition"):
        count(source, definition="unknown")
