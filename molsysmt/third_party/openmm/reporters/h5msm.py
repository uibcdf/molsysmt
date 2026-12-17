from math import isfinite

from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt._private.variables import is_all
from molsysmt.basic import get, select


class H5MSMReporter(object):
    """Writing an OpenMM trajectory incrementally to an H5MSM 0.4 file.

    Supply the planned number of steps and the reporting interval. By default
    the initial state is included. Set ``constantBox=False`` for a variable box.
    Atom selection limits the saved topology, coordinates and velocities.
    Energies and instantaneous temperature describe the entire simulated system.

    With ``temperature=True``, store kinetic energy in kJ/mol and temperature
    in kelvin at each report. Use the integrator's system temperature when available.
    Otherwise derive temperature from kinetic energy and the system's kinetic
    degrees of freedom. This requires a positive count.
    """

    def __init__(
        self,
        file,
        reportInterval,
        steps,
        selection="all",
        topology=True,
        time=True,
        box=True,
        coordinates=True,
        velocities=False,
        potentialEnergy=False,
        kineticEnergy=False,
        temperature=False,
        includeInitialContext=True,
        constantReportInterval=True,
        constantStepSize=True,
        constantBox=True,
        compression="lzf",
        compression_opts=None,
        int_precision="single",
        float_precision="single",
        auto_close=False,
        syntax="MolSysMT",
    ):

        import openmm as mm

        from molsysmt.native import H5MSMFileHandler

        self._initialized = False

        self._needs_positions = coordinates
        self._needs_velocities = velocities
        self._needs_forces = False
        self._needs_energy = potentialEnergy or kineticEnergy or temperature

        self._id = True
        self._topology = topology
        self._time = time
        self._box = box
        self._coordinates = coordinates
        self._velocities = velocities
        self._potential_energy = potentialEnergy
        self._kinetic_energy = kineticEnergy or temperature
        self._temperature = temperature

        self._include_initial_context = includeInitialContext
        self._constant_report_interval = constantReportInterval
        self._constant_step_size = constantStepSize
        self._constant_box = constantBox

        self._report_interval = reportInterval
        self._step_size = None
        self._steps = steps

        self._n_atoms = 0
        self._selection = selection
        self._selection_is_all = False
        self._syntax = syntax

        self._n_structures = 0
        self._n_structures_reported = 0

        self._file_handler = H5MSMFileHandler(
            file,
            io_mode="w",
            creator="OpenMM",
            compression=compression,
            compression_opts=compression_opts,
            int_precision=int_precision,
            float_precision=float_precision,
            length_unit="nm",
            time_unit="ps",
            energy_unit="kJ/mol",
            temperature_unit="kelvin",
            charge_unit="e",
            mass_unit="dalton",
        )

        if isinstance(topology, mm.app.Topology):
            if not is_all(self._selection):
                self._selection = select(
                    topology, selection=self._selection, syntax=self._syntax
                )
                self._selection_is_all = False
                self._n_atoms = len(self._selection)
            else:
                self._selection_is_all = True
                self._n_atoms = get(topology, element="system", n_atoms=True)

            self._file_handler.write_topology(topology, selection=self._selection)

            self._topology = False

        self._structures_sd = self._file_handler.file["structures"]

        self._auto_close = auto_close

    def _initialize(self, simulation):

        from openmm import unit

        system = simulation.system
        topology = simulation.topology
        integrator = simulation.integrator

        if self._topology:
            if not is_all(self._selection):
                self._selection = select(
                    topology, selection=self._selection, syntax=self._syntax
                )
                self._selection_is_all = False
                self._n_atoms = len(self._selection)
            else:
                self._selection_is_all = True
                self._n_atoms = get(topology, element="system", n_atoms=True)

            self._file_handler.write_topology(topology, selection=self._selection)

        elif self._n_atoms == 0:
            if not is_all(self._selection):
                self._selection = select(
                    topology, selection=self._selection, syntax=self._syntax
                )
                self._selection_is_all = False
                self._n_atoms = len(self._selection)
            else:
                self._selection_is_all = True
                self._n_atoms = get(topology, element="system", n_atoms=True)

        if self._temperature:
            self._compute_temperature = getattr(
                simulation.context.getIntegrator(), "computeSystemTemperature", None
            )
            metadata = self._structures_sd.attrs
            metadata["temperature_scope"] = "system"
            if self._compute_temperature is None:
                from molsysmt.molecular_mechanics import get_degrees_of_freedom

                self._dof = get_degrees_of_freedom(
                    simulation.context, definition="kinetic_temperature"
                )
                if self._dof <= 0:
                    raise StructuralInconsistencyError(
                        reason="Kinetic temperature requires positive degrees of freedom.",
                        caller="molsysmt.third_party.openmm.reporters.H5MSMReporter",
                    )
                metadata["n_degrees_of_freedom"] = self._dof
                metadata["temperature_method"] = "kinetic_energy"
            else:
                metadata["temperature_method"] = "computeSystemTemperature"

        if self._box:
            if self._constant_box:
                self._structures_sd.attrs["constant_box"] = True
            if system.usesPeriodicBoundaryConditions():
                self._structures_sd.attrs["pbc"] = "continuous"

        if self._constant_report_interval:
            self._structures_sd.attrs["constant_id_step"] = True
            self._structures_sd.attrs["id_step"] = self._report_interval
            if self._constant_step_size:
                self._step_size = integrator.getStepSize()
                self._structures_sd.attrs["constant_time_step"] = True
                self._structures_sd.attrs["time_step"] = (
                    self._step_size.in_units_of(unit.picoseconds)._value
                ) * self._report_interval

        if self._steps is not None:
            self._n_structures = int(self._steps / self._report_interval)

            if self._include_initial_context:
                self._n_structures += 1

            if self._constant_report_interval:
                self._structures_sd["id"].resize((1,))
            else:
                self._structures_sd["id"].resize((self._n_structures,))

            if self._time:
                if self._constant_report_interval and self._constant_step_size:
                    self._structures_sd["time"].resize((1,))
                else:
                    self._structures_sd["time"].resize((self._n_structures,))

            if self._box:
                if self._constant_box:
                    self._structures_sd["box"].resize((1, 3, 3))
                else:
                    self._structures_sd["box"].resize((self._n_structures, 3, 3))

            if self._coordinates:
                self._structures_sd["coordinates"].resize(
                    (self._n_structures, self._n_atoms, 3)
                )

            if self._velocities:
                self._structures_sd["velocities"].resize(
                    (self._n_structures, self._n_atoms, 3)
                )

            if self._kinetic_energy:
                self._structures_sd["kinetic_energy"].resize((self._n_structures,))

            if self._potential_energy:
                self._structures_sd["potential_energy"].resize((self._n_structures,))

            if self._temperature:
                self._structures_sd["temperature"].resize((self._n_structures,))

            self._structures_sd.attrs["n_structures"] = self._n_structures
            self._structures_sd.attrs["n_atoms"] = self._n_atoms

        if self._include_initial_context:
            initial_state = simulation.context.getState(
                getPositions=self._needs_positions,
                getVelocities=self._needs_velocities,
                getForces=self._needs_forces,
                getEnergy=self._needs_energy,
            )
            self.report(simulation, initial_state)
            del initial_state

        self._initialized = True

    def describeNextReport(self, simulation):

        if not self._initialized:
            self._initialize(simulation)

        steps_left = simulation.currentStep % self._report_interval
        steps = self._report_interval - steps_left
        return (
            steps,
            self._needs_positions,
            self._needs_velocities,
            self._needs_forces,
            self._needs_energy,
        )

    def _temperature_kelvin(self, kinetic_energy):
        from openmm import unit

        if self._compute_temperature is None:
            temperature = 2 * kinetic_energy / (self._dof * unit.MOLAR_GAS_CONSTANT_R)
        else:
            temperature = self._compute_temperature()
        kelvin = temperature.value_in_unit(unit.kelvin)
        if not isfinite(kelvin):
            raise StructuralInconsistencyError(
                reason="OpenMM returned a non-finite system temperature.",
                caller="molsysmt.third_party.openmm.reporters.H5MSMReporter",
            )
        return kelvin

    def report(self, simulation, state):
        from openmm import unit

        index = self._n_structures_reported
        kinetic_energy = state.getKineticEnergy() if self._kinetic_energy else None
        if self._temperature:
            kelvin = self._temperature_kelvin(kinetic_energy)

        if self._id:
            self._structures_sd["id"][index] = simulation.currentStep
            if self._constant_report_interval:
                self._id = False

        if self._time:
            self._structures_sd["time"][index] = state.getTime()._value
            if self._constant_report_interval and self._constant_step_size:
                self._time = False

        if self._box:
            self._structures_sd["box"][index, :, :] = state.getPeriodicBoxVectors(
                asNumpy=True
            )._value
            if self._constant_box:
                self._box = False

        if self._coordinates:
            if self._selection_is_all:
                self._structures_sd["coordinates"][index, :, :] = state.getPositions(
                    asNumpy=True
                )._value
            else:
                self._structures_sd["coordinates"][index, :, :] = state.getPositions(
                    asNumpy=True
                )[self._selection, :]._value

        if self._velocities:
            if self._selection_is_all:
                self._structures_sd["velocities"][index, :, :] = state.getVelocities(
                    asNumpy=True
                )._value
            else:
                self._structures_sd["velocities"][index, :, :] = state.getVelocities(
                    asNumpy=True
                )[self._selection, :]._value

        if self._potential_energy:
            self._structures_sd["potential_energy"][index] = (
                state.getPotentialEnergy().value_in_unit(unit.kilojoules_per_mole)
            )

        if self._kinetic_energy:
            self._structures_sd["kinetic_energy"][index] = kinetic_energy.value_in_unit(
                unit.kilojoules_per_mole
            )

        if self._temperature:
            self._structures_sd["temperature"][index] = kelvin

        self._n_structures_reported += 1
        self._structures_sd.attrs["n_structures_written"] = self._n_structures_reported

        if self._auto_close and self._steps is not None:
            if (self._steps - simulation.currentStep) < self._report_interval:
                self.close()

    def close(self):
        """Closing the trajectory and discarding any unwritten preallocated rows."""
        try:
            written = self._n_structures_reported
            if self._structures_sd and written < self._n_structures:
                for dataset in self._structures_sd.values():
                    if dataset.shape[0] > written:
                        dataset.resize(written, axis=0)
                self._structures_sd.attrs["n_structures"] = written
        finally:
            self._file_handler.close()
