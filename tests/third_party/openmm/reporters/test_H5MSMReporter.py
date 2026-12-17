"""Testing OpenMM trajectory output and thermodynamic readback."""

from importlib.util import find_spec
from io import StringIO

import h5py
import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    ArgumentConflictError,
    ArgumentError,
    StructuralInconsistencyError,
)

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
            msm.pyunitwizard.get_value(energy, to_unit="kJ/mol")[1:], values, rtol=1e-12
        )
    for source in (output_file, molsys):
        temperature = msm.get(source, temperature=True)
        np.testing.assert_allclose(
            msm.pyunitwizard.get_value(temperature, to_unit="K"), expected, rtol=1e-12
        )
    with h5py.File(output_file) as trajectory:
        assert trajectory.attrs["version"] == "1.0"
        assert trajectory.attrs["creator"] == "MolSysMT"
        assert set(trajectory) == {
            "topology",
            "chemical_states",
            "structures",
            "associations",
        }
        structures = trajectory["structures"]
        assert structures["structure_id"].dtype == np.dtype("int64")
        assert structures["coordinates"].compression == "lzf"
        for field in ("coordinates", "velocities"):
            assert structures[field].chunks == (1, expected_n_atoms, 3)
        for name, unit_name in (
            ("coordinates", "nm"),
            ("velocities", "nm/ps"),
            ("time", "ps"),
            ("kinetic_energy", "kJ/mol"),
            ("potential_energy", "kJ/mol"),
            ("temperature", "K"),
            ("box", "nm"),
        ):
            assert structures[name].dtype == np.dtype("float64")
            assert structures[name].attrs["unit"] == unit_name
    assert molsys._get_structure_chemical_state_indices().tolist() == [0] * 11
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
        rtol=1e-12,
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
        assert set(trajectory) == {"structures"}
        np.testing.assert_allclose(
            structures["temperature"][:], [initial, final], rtol=1e-12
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
    assert not tmp_path.joinpath("fixed.h5msm").exists()


@pytest.mark.parametrize("constant", [True, False])
def test_early_close_keeps_only_completed_structures(tmp_path, constant):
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
        temperature=constant,
        kineticEnergy=True,
        potentialEnergy=True,
        constantReportInterval=constant,
        constantBox=constant,
    )
    simulation.reporters.append(reporter)
    try:
        simulation.step(4)
    finally:
        assert reporter.close() is None
    assert reporter.close() is None
    with h5py.File(output) as trajectory:
        structures = trajectory["structures"]
        assert structures.attrs["n_structures"] == 3
        assert bool(structures.attrs["constant_id_step"]) == constant
        assert bool(structures.attrs["constant_time_step"]) == constant
        assert bool(structures.attrs["constant_box"]) == constant
        for name in ("structure_id", "box", "time"):
            assert len(structures[name]) == 3
        for name in ("potential_energy", "kinetic_energy", "velocities", "coordinates"):
            assert len(structures[name]) == 3
        assert ("temperature" in structures) == constant
        if constant:
            assert len(structures["temperature"]) == 3
    restored = msm.convert(output).structures
    np.testing.assert_array_equal(restored.structure_id, [0, 2, 4])
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(restored.time, to_unit="ps"), [0, 0.002, 0.004]
    )
    x = msm.pyunitwizard.get_value(restored.coordinates, to_unit="nm")[:, 0, 0]
    np.testing.assert_allclose(x, [0.1, 0.1004, 0.1008])
    assert (restored.temperature is not None) == constant


def _simulation():
    topology = app.Topology()
    group = topology.addResidue("LIG", topology.addChain("A"), id="7")
    system = mm.System()
    for index in range(3):
        topology.addAtom(f"C{index}", app.element.carbon, group, id=str(index + 11))
        system.addParticle(12.0)
    atoms = list(topology.atoms())
    topology.addBond(atoms[0], atoms[2], order=1)
    simulation = app.Simulation(
        topology,
        system,
        mm.VerletIntegrator(0.001),
        mm.Platform.getPlatformByName("Reference"),
    )
    simulation.context.setPositions([[0.1 + 2**-40, 0, 0], [0.2, 0, 0], [0.3, 0, 0]])
    simulation.context.setVelocities([[0.1, 0, 0], [0.2, 0, 0], [0.3, 0, 0]])
    return simulation


def test_live_prefix_and_actual_state_axes_after_restart(tmp_path):
    simulation = _simulation()
    simulation.currentStep = 1
    simulation.context.setTime(0.5)
    output = tmp_path / "growing.h5msm"
    reporter = msm.third_party.openmm.reporters.H5MSMReporter(
        output,
        2,
        None,
        topology=simulation.topology,
        selection=[2, 0, 2],
        velocities=True,
        compression="gzip",
        compression_opts=2,
    )
    simulation.reporters.append(reporter)
    try:
        simulation.step(1)
        first = msm.h5msm.read(output)
        assert first.topology.atoms["atom_id"].tolist() == ["11", "13"]
        assert first._get_structure_chemical_state_indices().tolist() == [0, 0]
        assert first.chemical_states.get_bonds()[
            ["atom1_index", "atom2_index"]
        ].values.tolist() == [[0, 1]]
        np.testing.assert_array_equal(first.structures.structure_id, [1, 2])
        x = msm.pyunitwizard.get_value(first.structures.coordinates, to_unit="nm")
        np.testing.assert_array_equal(x[0, :, 0], [0.1 + 2**-40, 0.3])
        simulation.context.setPeriodicBoxVectors([3, 0, 0], [0, 3, 0], [0, 0, 3])
        simulation.integrator.setStepSize(0.002)
        simulation.step(2)
        with h5py.File(output) as trajectory:
            assert trajectory["structures/coordinates"].compression_opts == 2
            assert trajectory["structures"].attrs["n_structures"] == 3
    finally:
        reporter.close()
    reopened = msm.h5msm.read(output)
    rows = reopened.structures
    assert reopened._get_structure_chemical_state_indices().tolist() == [0, 0, 0]
    assert (
        not rows.constant_box
        and not rows.constant_time_step
        and not rows.constant_id_step
    )
    np.testing.assert_array_equal(rows.structure_id, [1, 2, 4])
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(rows.time, to_unit="ps"), [0.5, 0.501, 0.505]
    )
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(rows.box, to_unit="nm")[:, 0, 0], [2, 2, 3]
    )
    state = simulation.context.getState(velocities=True, positions=True)
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(rows.velocities, to_unit="nm/ps")[-1],
        state.getVelocities(asNumpy=True).value_in_unit(
            unit.nanometer / unit.picosecond
        )[[0, 2]],
    )
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(rows.coordinates, to_unit="nm")[-1],
        state.getPositions(asNumpy=True).value_in_unit(unit.nanometer)[[0, 2]],
    )


def test_no_initial_row_and_auto_close_leave_no_unwritten_rows(tmp_path):
    simulation = _simulation()
    output = tmp_path / "series.h5msm"
    reporter = msm.third_party.openmm.reporters.H5MSMReporter(
        output,
        2,
        5,
        includeInitialContext=False,
        auto_close=True,
        topology=False,
        time=False,
        box=False,
        compression=None,
    )
    simulation.reporters.append(reporter)
    simulation.step(1)
    with h5py.File(output) as trajectory:
        assert trajectory["structures/coordinates"].shape == (0, 3, 3)
    simulation.step(7)
    with h5py.File(output) as trajectory:
        assert set(trajectory) == {"structures"}
        assert set(trajectory["structures"]) == {"structure_id", "coordinates"}
        assert trajectory["structures/coordinates"].compression is None
    restored = msm.h5msm.read_layers(output, layers=["structures"])["structures"]
    np.testing.assert_array_equal(restored.structure_id, [2, 4])
    assert restored.coordinates.shape == (2, 3, 3)
    assert restored.time is None and restored.box is None


def test_recoverable_failure_keeps_previous_structure_and_state_link(
    tmp_path, monkeypatch
):
    from molsysmt._private.h5msm_storage import trajectory

    simulation = _simulation()
    output = tmp_path / "interrupted.h5msm"
    reporter = msm.third_party.openmm.reporters.H5MSMReporter(output, 2, 8)
    simulation.reporters.append(reporter)
    append = trajectory.append_independent_structures

    def interrupted(file, rows):
        append(file, rows)
        raise OSError("interrupted before updating the state link")

    try:
        simulation.step(2)
        monkeypatch.setattr(trajectory, "append_independent_structures", interrupted)
        with pytest.raises(OSError, match="interrupted"):
            simulation.step(2)
    finally:
        reporter.close()
    restored = msm.h5msm.read(output)
    np.testing.assert_array_equal(restored.structures.structure_id, [0, 2])
    assert restored.structures.coordinates.shape == (2, 3, 3)
    assert restored._get_structure_chemical_state_indices().tolist() == [0, 0]


def test_recorda_reports_observed_trajectory_at_close(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))
    simulation = _simulation()
    reporter = msm.third_party.openmm.reporters.H5MSMReporter(
        tmp_path / "recorded.h5msm", 2, 20, selection=[2, 0], temperature=True
    )
    simulation.reporters.append(reporter)
    try:
        simulation.step(4)
    finally:
        result, receipt = reporter.close(return_recorda=True)
    assert result is None
    journal = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    op = next(op for op in journal.operations if op["id"] == receipt.operation_id)
    facts = op["outputs"]["trajectory"]
    assert facts["format_version"] == "1.0"
    assert facts["file_created"] and facts["topology"]
    assert facts["atom_indices"] == [0, 2]
    assert facts["n_atoms"] == 2 and facts["n_structures"] == 3
    assert facts["first_step"] == 0 and facts["last_step"] == 4
    assert facts["thermodynamic_scope"] == "system"
    assert facts["temperature_method"] == "kinetic_energy"
    assert facts["kinetic_degrees_of_freedom"] == 9
    assert not facts["mechanical_parameters_saved"]


@pytest.mark.parametrize(
    "options,error",
    [
        (dict(int_precision="single"), ArgumentConflictError),
        (dict(float_precision="double"), ArgumentConflictError),
        (dict(compression="lzf", compression_opts=4), ArgumentError),
        (dict(reportInterval=0), ArgumentError),
        (dict(steps=-1), ArgumentError),
        (dict(steps=None, auto_close=True), ArgumentConflictError),
        (dict(temperature=1), ArgumentError),
    ],
)
def test_refused_options_leave_no_trajectory(tmp_path, options, error):
    output = tmp_path / "invalid.h5msm"
    with pytest.raises(error):
        msm.third_party.openmm.reporters.H5MSMReporter(
            output, **{"reportInterval": 1, "steps": 2, **options}
        )
    assert not output.exists()


def test_existing_trajectory_is_never_replaced(tmp_path):
    output = tmp_path / "existing.h5msm"
    output.write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        msm.third_party.openmm.reporters.H5MSMReporter(output, 1, 2)
    assert output.read_bytes() == b"existing"


@pytest.mark.parametrize("topology", [True, False])
def test_energy_only_rows_keep_absent_axes_and_declared_observables(tmp_path, topology):
    simulation = _simulation()
    output = tmp_path / "scalars.h5msm"
    reporter = msm.third_party.openmm.reporters.H5MSMReporter(
        output,
        1,
        None,
        topology=topology,
        coordinates=False,
        box=False,
        time=False,
        kineticEnergy=True,
    )
    simulation.reporters.append(reporter)
    try:
        simulation.step(3)
    finally:
        reporter.close()
    with h5py.File(output) as trajectory:
        assert trajectory["structures"].attrs["n_atoms"] == -1
        assert set(trajectory["structures"]) == {"structure_id", "kinetic_energy"}
    data = msm.h5msm.read_layers(output)
    assert (data["topology"] is not None) == topology
    assert (data["chemical_states"] is not None) == topology
    rows = data["structures"]
    assert rows.coordinates is None and rows.temperature is None
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(rows.kinetic_energy, to_unit="kJ/mol"),
        [0.84] * 4,
        rtol=1e-10,
    )
