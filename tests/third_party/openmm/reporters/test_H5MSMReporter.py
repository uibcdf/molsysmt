"""Testing OpenMM trajectory output and thermodynamic readback."""

from importlib.util import find_spec
from io import StringIO

import h5py
import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import StructuralInconsistencyError

if find_spec("openmm") is None:
    pytest.skip("OpenMM is an optional backend", allow_module_level=True)

import openmm as mm  # noqa: E402
from openmm import app, unit  # noqa: E402


@pytest.mark.parametrize(
    ("selection", "expected_n_atoms"),
    [
        ("all", 304),
        ([0, 1, 2], 3),
    ],
)
def test_trajectory_keeps_system_temperature_for_any_atom_selection(
    tmp_path, selection, expected_n_atoms
):

    modeller = msm.convert(
        msm.systems["Trp-Cage"]["1l2y.h5msm"],
        to_form="openmm.Modeller",
        structure_indices=0,
    )
    forcefield = app.ForceField("amber14-all.xml", "amber14/tip3p.xml")
    system = forcefield.createSystem(
        modeller.topology, nonbondedMethod=app.NoCutoff, constraints=app.HBonds
    )
    integrator = mm.LangevinIntegrator(
        300 * unit.kelvin, 1.0 / unit.picosecond, 2.0 * unit.femtoseconds
    )
    integrator.setRandomNumberSeed(218)
    platform = mm.Platform.getPlatformByName("CPU")
    simulation = app.Simulation(modeller.topology, system, integrator, platform)
    simulation.context.setPositions(modeller.positions)
    simulation.minimizeEnergy()
    simulation.context.setVelocitiesToTemperature(300 * unit.kelvin, 612)
    initial_energy = simulation.context.getState(getEnergy=True).getKineticEnergy()
    dof = 3 * system.getNumParticles() - system.getNumConstraints() - 3
    initial_temperature = 2 * initial_energy / (dof * unit.MOLAR_GAS_CONSTANT_R)
    output_file = str(tmp_path / "test.h5msm")
    reporter = msm.third_party.openmm.reporters.H5MSMReporter(
        output_file,
        100,
        1000,
        selection=selection,
        topology=True,
        time=True,
        box=True,
        coordinates=True,
        velocities=True,
        potentialEnergy=True,
        kineticEnergy=True,
        temperature=True,
    )
    reference = StringIO()
    simulation.reporters.append(
        app.StateDataReporter(
            reference, 100, potentialEnergy=True, kineticEnergy=True, temperature=True
        )
    )
    simulation.reporters.append(reporter)
    try:
        simulation.step(1000)
    finally:
        reporter.close()
    potential, kinetic, temperature = np.loadtxt(
        StringIO(reference.getvalue()), delimiter=",", unpack=True
    )
    expected = np.r_[initial_temperature.value_in_unit(unit.kelvin), temperature]
    assert expected.shape == (11,)
    assert msm.has_attribute(output_file, "temperature")
    molsys = msm.convert(output_file)
    for name, values in (("potential_energy", potential), ("kinetic_energy", kinetic)):
        energy = getattr(molsys.structures, name)
        np.testing.assert_allclose(
            msm.pyunitwizard.get_value(energy, to_unit="kJ/mol")[1:], values, rtol=1e-6
        )
    for source in (output_file, molsys):
        temperature = msm.get(source, temperature=True)
        np.testing.assert_allclose(
            msm.pyunitwizard.get_value(temperature, to_unit="K"), expected, rtol=1e-6
        )
    with h5py.File(output_file) as trajectory:
        metadata = trajectory["structures"].attrs
        assert metadata["n_degrees_of_freedom"] == dof
        assert metadata["temperature_method"] == "kinetic_energy"
        assert metadata["temperature_scope"] == "system"
    n_atoms, n_structures = msm.get(molsys, n_atoms=True, n_structures=True)
    assert n_atoms == expected_n_atoms
    assert n_structures == 11
    source_atoms = (
        list(range(modeller.topology.getNumAtoms()))
        if selection == "all"
        else selection
    )
    source_to_output = {atom: index for index, atom in enumerate(source_atoms)}
    expected_pairs = sorted(
        tuple(
            sorted((source_to_output[bond[0].index], source_to_output[bond[1].index]))
        )
        for bond in modeller.topology.bonds()
        if bond[0].index in source_to_output and bond[1].index in source_to_output
    )
    assert molsys.chemical_states.n_chemical_states == 1
    assert molsys.chemical_states.n_atoms == expected_n_atoms
    assert (
        sorted(
            map(
                tuple,
                molsys.chemical_states.get_bonds()[
                    ["atom1_index", "atom2_index"]
                ].to_numpy(),
            )
        )
        == expected_pairs
    )
    assert not hasattr(molsys.topology, "bonds")
    assert np.array_equal(
        molsys.structures.structure_id,
        np.arange(0, 1001, 100),
    )
    assert molsys.structures.time.shape == (11,)
    assert molsys.structures.box.shape == (11, 3, 3)

    repeated = msm.convert(
        output_file,
        to_form="molsysmt.MolSys",
        structure_indices=[10, 0, 10],
    )
    assert np.array_equal(
        repeated.structures.structure_id,
        [1000, 0, 1000],
    )
    assert repeated.structures.time.shape == (3,)
    assert repeated.structures.box.shape == (3, 3, 3)
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(repeated.structures.temperature, to_unit="K"),
        expected[[10, 0, 10]],
        rtol=1e-6,
    )


def test_drude_uses_integrator_temperature(tmp_path):
    system = mm.System()
    topology = app.Topology()
    group = topology.addResidue("UNK", topology.addChain())
    for index, mass in enumerate([11.6, 0.4, 12.0]):
        system.addParticle(mass)
        topology.addAtom(f"C{index}", app.element.carbon, group)
    force = mm.DrudeForce()
    force.addParticle(1, 0, -1, -1, -1, -0.5, 0.001, 1.0, 1.0)
    system.addForce(force)
    integrator = mm.DrudeLangevinIntegrator(300, 1, 1, 10, 0.0005)
    integrator.setRandomNumberSeed(4214)
    simulation = app.Simulation(
        topology, system, integrator, mm.Platform.getPlatformByName("Reference")
    )
    simulation.context.setPositions([[0, 0, 0], [0, 0, 0], [0.3, 0, 0]])
    simulation.context.setVelocities([[0.1, 0, 0], [0.2, 0, 0], [0.3, 0, 0]])
    initial = integrator.computeSystemTemperature().value_in_unit(unit.kelvin)
    kinetic = simulation.context.getState(getEnergy=True).getKineticEnergy()
    naive = 2 * kinetic / (9 * unit.MOLAR_GAS_CONSTANT_R)
    assert not np.isclose(initial, naive.value_in_unit(unit.kelvin))
    output = str(tmp_path / "drude.h5msm")
    reporter = msm.third_party.openmm.reporters.H5MSMReporter(
        output, reportInterval=2, steps=2, topology=False, temperature=True
    )
    simulation.reporters.append(reporter)
    try:
        simulation.step(2)
    finally:
        reporter.close()
    final = integrator.computeSystemTemperature().value_in_unit(unit.kelvin)
    with h5py.File(output) as trajectory:
        structures = trajectory["structures"]
        assert structures.attrs["temperature_method"] == "computeSystemTemperature"
        np.testing.assert_allclose(
            structures["temperature"][:], [initial, final], rtol=1e-6
        )


def test_fixed_system_has_no_kinetic_temperature(tmp_path):
    topology = app.Topology()
    topology.addAtom(
        "C", app.element.carbon, topology.addResidue("UNK", topology.addChain())
    )
    system = mm.System()
    system.addParticle(0.0)
    simulation = app.Simulation(
        topology,
        system,
        mm.VerletIntegrator(0.001),
        mm.Platform.getPlatformByName("Reference"),
    )
    simulation.context.setPositions([[0, 0, 0]])
    output = str(tmp_path / "fixed.h5msm")
    reporter = msm.third_party.openmm.reporters.H5MSMReporter(
        output, 1, 1, topology=False, temperature=True
    )
    simulation.reporters.append(reporter)
    try:
        with pytest.raises(StructuralInconsistencyError, match="degrees of freedom"):
            simulation.step(1)
    finally:
        reporter.close()
    with h5py.File(output) as trajectory:
        assert trajectory["structures"]["temperature"].shape == (0,)


@pytest.mark.parametrize("compressed", [True, False])
def test_early_close_keeps_only_completed_structures(tmp_path, compressed):
    system = mm.System()
    system.addParticle(12.0)
    topology = app.Topology()
    group = topology.addResidue("UNK", topology.addChain())
    topology.addAtom("C", app.element.carbon, group)
    simulation = app.Simulation(
        topology,
        system,
        mm.VerletIntegrator(0.001),
        mm.Platform.getPlatformByName("Reference"),
    )
    simulation.context.setPositions([[0.1, 0, 0]])
    simulation.context.setVelocities([[0.2, 0, 0]])
    output = str(tmp_path / "short.h5msm")
    reporter = msm.third_party.openmm.reporters.H5MSMReporter(
        output,
        2,
        6,
        velocities=True,
        temperature=compressed,
        kineticEnergy=True,
        potentialEnergy=True,
        constantReportInterval=compressed,
        constantBox=compressed,
    )
    simulation.reporters.append(reporter)
    try:
        simulation.step(4)
    finally:
        reporter.close()
    reporter.close()
    with h5py.File(output) as trajectory:
        structures = trajectory["structures"]
        assert (
            structures.attrs["n_structures_written"]
            == structures.attrs["n_structures"]
            == 3
        )
        for name in ("id", "box", "time"):
            assert len(structures[name]) == (1 if compressed else 3)
        for name in ("potential_energy", "kinetic_energy", "velocities", "coordinates"):
            assert len(structures[name]) == 3
        assert len(structures["temperature"]) == (3 if compressed else 0)
    restored = msm.convert(output).structures
    np.testing.assert_array_equal(restored.structure_id, [0, 2, 4])
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(restored.time, to_unit="ps"), [0, 0.002, 0.004]
    )
    x = msm.pyunitwizard.get_value(restored.coordinates, to_unit="nm")[:, 0, 0]
    np.testing.assert_allclose(x, [0.1, 0.1004, 0.1008])
    assert (restored.temperature is not None) == compressed
