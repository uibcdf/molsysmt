"""Verify mapped center restraints against analytical energies and forces."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentConflictError, ArgumentError
from molsysmt.native import Structures

openmm = pytest.importorskip("openmm")


def _coordinates(n_atoms):
    return Structures(coordinates=puw.quantity(np.zeros((1, n_atoms, 3)), "nm"))


def _context(force, positions):
    system = openmm.System()
    for _ in positions:
        system.addParticle(1.0)
    system.setDefaultPeriodicBoxVectors(
        openmm.Vec3(2, 0, 0), openmm.Vec3(0, 2, 0), openmm.Vec3(0, 0, 2)
    )
    system.addForce(force)
    context = openmm.Context(
        system,
        openmm.VerletIntegrator(0.001),
        openmm.Platform.getPlatformByName("Reference"),
    )
    context.setPositions(positions)
    return context


@pytest.mark.parametrize(
    ("method", "separation", "energy", "force_x"),
    [
        ("harmonic", 0.75, 0.25, -2.0),
        ("harmonic", 1.25, 0.25, 2.0),
        ("flat_bottom", 0.00, 0.0, 0.0),
        ("flat_bottom", 0.75, 0.0, 0.0),
        ("flat_bottom", 1.00, 0.0, 0.0),
        ("flat_bottom", 1.25, 0.25, 2.0),
    ],
)
def test_two_particle_energies_and_forces(method, separation, energy, force_x):
    force = msm.third_party.openmm.forces.build_distance_restraint(
        _coordinates(2), 2, [0], [1], "1 nm", "8 kJ/(mol*nm**2)", method=method
    )
    context = _context(force, [[0, 0, 0], [separation, 0, 0]])
    state = context.getState(getEnergy=True, getForces=True)
    assert puw.get_value(state.getPotentialEnergy(), to_unit="kJ/mol") == pytest.approx(
        energy
    )
    np.testing.assert_allclose(
        puw.get_value(state.getForces(asNumpy=True), to_unit="kJ/(mol*nm)"),
        [[force_x, 0, 0], [-force_x, 0, 0]],
        atol=1e-12,
    )


@pytest.mark.parametrize("units", ["nm", "angstrom"])
def test_mapped_weighted_centers_and_isolated_energy(units):
    molsys = _coordinates(4)
    distance = "1 nm" if units == "nm" else "10 angstrom"
    k = "8 kJ/(mol*nm**2)" if units == "nm" else "0.08 kJ/(mol*angstrom**2)"
    result = msm.third_party.openmm.forces.build_distance_restraint(
        molsys,
        5,
        [2, 0],
        [1, 3],
        distance,
        k,
        particle_indices=[4, 1],
        particle_indices_2=[2, 0],
        weights=[3, 1],
        force_group=7,
        return_report=True,
    )
    report = result["report"]
    np.testing.assert_array_equal(report["source_atom_indices"], [[2, 0], [1, 3]])
    np.testing.assert_array_equal(report["particle_indices"], [[4, 1], [2, 0]])
    np.testing.assert_array_equal(report["weights"], [[0.75, 0.25], [0.5, 0.5]])
    assert puw.get_value(report["distance"], to_unit="nm") == pytest.approx(1.0)
    assert puw.get_value(
        report["force_constant"], to_unit="kJ/(mol*nm**2)"
    ) == pytest.approx(8.0)
    assert report["force_group"] == 7

    positions = [[3, 0, 0], [0, 0, 0], [3, 0, 0], [100, 0, 0], [2, 0, 0]]
    context = _context(result["force"], positions)
    state = context.getState(getEnergy=True, getForces=True, groups={7})
    assert puw.get_value(state.getPotentialEnergy(), to_unit="kJ/mol") == pytest.approx(
        1.0
    )
    np.testing.assert_allclose(
        puw.get_value(state.getForces(asNumpy=True), to_unit="kJ/(mol*nm)"),
        [[-2, 0, 0], [1, 0, 0], [-2, 0, 0], [0, 0, 0], [3, 0, 0]],
        atol=1e-12,
    )
    excluded = context.getState(getEnergy=True, groups={0})
    assert puw.get_value(excluded.getPotentialEnergy(), to_unit="kJ/mol") == 0.0
    assert np.all(puw.get_value(molsys.coordinates, to_unit="nm") == 0)


@pytest.mark.parametrize(("pbc", "energy"), [(False, 112.5), (True, 0.0)])
def test_periodic_distance_uses_centers_of_already_whole_selections(pbc, energy):
    force = msm.third_party.openmm.forces.build_distance_restraint(
        _coordinates(4),
        4,
        [0, 1],
        [2, 3],
        "0.3 nm",
        "100 kJ/(mol*nm**2)",
        method="flat_bottom",
        pbc=pbc,
    )
    positions = [[0.05, 0, 0], [0.15, 0, 0], [1.85, 0, 0], [1.95, 0, 0]]
    context = _context(force, positions)
    assert force.usesPeriodicBoundaryConditions() is pbc
    assert puw.get_value(
        context.getState(getEnergy=True).getPotentialEnergy(), to_unit="kJ/mol"
    ) == pytest.approx(energy)


def test_mass_weighted_center_respects_reordered_atom_indices_and_text_selection():
    from openmm import app

    topology = app.Topology()
    group = topology.addResidue("HOH", topology.addChain())
    topology.addAtom("H1", app.element.hydrogen, group)
    topology.addAtom("O", app.element.oxygen, group)
    topology.addAtom("H2", app.element.hydrogen, group)

    result = msm.third_party.openmm.forces.build_distance_restraint(
        topology,
        3,
        [1, 0],
        'atom_name == "H2"',
        "0.3 nm",
        "10 kJ/(mol*nm**2)",
        weights="masses",
        return_report=True,
    )
    outcome = result["report"]
    np.testing.assert_array_equal(outcome["source_atom_indices"][0], [1, 0])
    np.testing.assert_array_equal(outcome["source_atom_indices"][1], [2])
    oxygen, hydrogen = outcome["weights"][0]
    # Standard oxygen and hydrogen atomic masses give this ratio.
    assert oxygen / hydrogen == pytest.approx(15.87, rel=0.003)
    assert outcome["weights"][1].tolist() == [1.0]


def test_inconsistent_or_invalid_particle_maps_are_rejected():
    build = msm.third_party.openmm.forces.build_distance_restraint
    molsys = _coordinates(3)
    distance, constant = "1 nm", "12 kJ/(mol*nm**2)"
    force = build(
        molsys,
        3,
        [0, 1],
        [1, 2],
        distance,
        constant,
        particle_indices=[2, 1],
        particle_indices_2=[1, 0],
    )
    assert force.getNumGroups() == 2
    with pytest.raises(ArgumentConflictError, match="one-to-one"):
        build(
            molsys,
            3,
            [0, 1],
            [1, 2],
            distance,
            constant,
            particle_indices=[2, 1],
            particle_indices_2=[0, 1],
        )
    with pytest.raises(ArgumentError, match="explicit particle map"):
        build(molsys, 4, [0], [1], distance, constant)
    with pytest.raises(ArgumentError, match="selection_2"):
        build(molsys, 3, [0], [], distance, constant)
    with pytest.raises(ArgumentError, match="particle_indices_2"):
        build(molsys, 3, [0], [1], distance, constant, particle_indices_2=[3])


@pytest.mark.parametrize(
    ("distance", "constant", "parameter"),
    [
        ("-1 nm", "12 kJ/(mol*nm**2)", "distance"),
        ("1 ps", "12 kJ/(mol*nm**2)", "distance"),
        ("1 nm", "-12 kJ/(mol*nm**2)", "force_constant"),
        ("1 nm", "12 kJ/mol", "force_constant"),
    ],
)
def test_invalid_force_parameters_are_rejected(distance, constant, parameter):
    with pytest.raises(ArgumentError, match=parameter):
        msm.third_party.openmm.forces.build_distance_restraint(
            _coordinates(2), 2, [0], [1], distance, constant
        )


def test_invalid_center_weights_name_the_correct_selection():
    with pytest.raises(ArgumentError, match="non-negative") as caught:
        msm.third_party.openmm.forces.build_distance_restraint(
            _coordinates(2),
            2,
            [0],
            [1],
            "1 nm",
            "12 kJ/(mol*nm**2)",
            weights_2=[-1],
        )
    assert caught.value.extra["argument"] == "weights_2"


def test_physical_parameters_under_picometer_and_kilocalorie_policy():
    before = puw.configure.report()
    with puw.context(standard_units=["pm", "fs", "e", "kilocalorie/mole"]):
        policy = puw.configure.report()
        result = msm.third_party.openmm.forces.build_distance_restraint(
            _coordinates(2),
            2,
            [0],
            [1],
            "500 pm",
            "10 kcal/(mol*nm**2)",
            return_report=True,
        )
        assert puw.has_unit(result["report"]["distance"], "pm")
        assert puw.get_value(
            result["report"]["distance"], to_unit="nm"
        ) == pytest.approx(0.5)
        context = _context(result["force"], [[0, 0, 0], [0.6, 0, 0]])
        energy = context.getState(getEnergy=True).getPotentialEnergy()
        assert puw.get_value(energy, to_unit="kcal/mol") == pytest.approx(0.05)
        assert puw.configure.report() == policy
    assert puw.configure.report() == before


def test_attribution_distinguishes_executed_engine_and_reference():
    ackredit = pytest.importorskip("ackredit")

    with ackredit.session("distance-restraint-workflow"):
        with ackredit.capture("flat-bottom-restraint") as capture:
            result = msm.third_party.openmm.forces.build_distance_restraint(
                _coordinates(2),
                2,
                [0],
                [1],
                "1 nm",
                "12 kJ/(mol*nm**2)",
                method="flat_bottom",
                return_report=True,
            )
        observed = capture.attribution.to_dict()
    roles = {use["item_id"]: use["roles"] for use in observed["uses"]}
    recorded = result["report"]["attribution"]["portable"]
    assert roles == {use["item_id"]: use["roles"] for use in recorded["uses"]}
    assert any(
        name.startswith("software:openmm:") and value == ["executed_software"]
        for name, value in roles.items()
    )
    assert any(
        name.startswith("software:openmmtools:")
        and value == ["reference_implementation"]
        for name, value in roles.items()
    )
