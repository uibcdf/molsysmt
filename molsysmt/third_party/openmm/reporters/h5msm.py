"""OpenMM trajectory output through the native H5MSM codecs."""

from math import isfinite

import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.openmm_reporter import DIGEST_OPTIONS
from molsysmt._private.h5msm_storage.versions import DEFAULT_WRITE_VERSION
from molsysmt._private.smonitor import (
    ArgumentConflictError,
    StructuralInconsistencyError,
)
from molsysmt._private.variables import is_all
from molsysmt._recorda import (
    _recorded_indices,
    captures_outputs,
    record_execution,
    recorded_call,
)

_CALLER = "molsysmt.third_party.openmm.reporters.H5MSMReporter"


class H5MSMReporter:
    """Writing an OpenMM trajectory incrementally to a new H5MSM 1.0 file.

    Parameters
    ----------
    file : str or pathlib.Path
        New output path. An existing file is never overwritten.
    reportInterval : int
        Positive interval in integration steps. Reports occur at multiples of this interval.
    steps : int or None
        Planned duration from attachment, used for automatic closing. Use None
        for an open-ended simulation and close the reporter explicitly.
    selection : str or array-like, default='all'
        Save each selected atom once in topology order.
    topology : bool or openmm.app.Topology, default=True
        Save the simulation topology and its declared chemistry. Supply a
        topology in particle order to override it or False for structures alone.
    time : bool, default=True
        Save state times in ps.
    box : bool, default=True
        Save the OpenMM box vectors in nm.
    coordinates : bool, default=True
        Save positions in nm.
    velocities : bool, default=False
        Save velocities in nm/ps.
    potentialEnergy : bool, default=False
        Save potential energy in kJ/mol for the integration force groups.
    kineticEnergy : bool, default=False
        Save kinetic energy in kJ/mol.
    temperature : bool, default=False
        Save instantaneous system temperature in kelvin and kinetic energy.
    includeInitialContext : bool, default=True
        Include the state before the first integration step.
    constantReportInterval : bool, default=True
        Check whether stored step IDs follow the reporting interval.
    constantStepSize : bool, default=True
        Check for uniform time intervals when the reporting interval is constant.
    constantBox : bool, default=True
        Check for a constant box. Every reported box is stored.
    compression : str or None, default='lzf'
        Structural series compression. Choose 'lzf', 'gzip' or None.
    compression_opts : int or None, default=None
        Optional gzip level from 0 to 9.
    int_precision, float_precision : None, default=None
        Omit both legacy options. H5MSM 1.0 stores step IDs as int64 and
        structural floating series as float64.
    auto_close : bool, default=False
        Close after the last scheduled report within the planned duration.
    syntax : str, default='MolSysMT'
        Language used to interpret the atom selection.

    Notes
    -----
    Energies and temperature describe the simulation even when coordinates
    are restricted to selected atoms. The integrator supplies its own system
    temperature when available. Otherwise kinetic temperature requires a
    positive count of kinetic degrees of freedom. Mechanical parameters and
    restart information stay with the simulation.

    .. admonition:: Tutorial

       See :ref:`Tutorial_OpenMM_H5MSMReporter` for a complete simulation.

    .. versionchanged:: Unreleased
       Write the modular H5MSM 1.0 format and preserve actual state times.
    """

    @dep_digest("openmm")
    @arg_digest(**DIGEST_OPTIONS)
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
        int_precision=None,
        float_precision=None,
        auto_close=False,
        syntax="MolSysMT",
    ):
        if file.exists():
            raise FileExistsError(f"Output already exists: {file}")
        if auto_close and steps is None:
            raise ArgumentConflictError(
                "auto_close",
                "steps",
                reason="Automatic closing requires a planned duration.",
                caller=_CALLER,
            )
        self._path = file
        self._interval = reportInterval
        self._steps = steps
        self._auto_close = auto_close
        self._initial = includeInitialContext
        self._selection = selection
        self._syntax = syntax
        self._topology = topology
        self._compression = (
            compression if compression_opts is None else compression_opts
        )
        self._fields = tuple(
            name
            for name, enabled in (
                ("structure_id", True),
                ("time", time),
                ("box", box),
                ("coordinates", coordinates),
                ("velocities", velocities),
                ("potential_energy", potentialEnergy),
                ("kinetic_energy", kineticEnergy or temperature),
                ("temperature", temperature),
            )
            if enabled
        )
        self._include = [
            name
            for name, enabled in (
                ("positions", coordinates),
                ("velocities", velocities),
                ("energy", potentialEnergy or kineticEnergy or temperature),
            )
            if enabled
        ]
        self._constants = dict(
            constant_box=box and constantBox,
            constant_id_step=constantReportInterval,
            constant_time_step=time and constantReportInterval and constantStepSize,
        )
        self._writer = None
        self._closed = False
        self._dof = None
        self._temperature_method = None
        self._first_step = self._last_step = None

    def _initialize(self, simulation):
        from openmm import unit

        from molsysmt._private.h5msm_storage.trajectory import TrajectoryWriter
        from molsysmt.basic import select
        from molsysmt.form.openmm_Topology._read_native import read_native
        from molsysmt.form.openmm_Topology._selection import retained_atoms

        context = simulation.context
        integrator = context.getIntegrator()
        topology = (
            simulation.topology if isinstance(self._topology, bool) else self._topology
        )
        size = context.getSystem().getNumParticles()
        if topology.getNumAtoms() != size:
            raise StructuralInconsistencyError(
                reason="OpenMM topology and Context must have matching particle counts.",
                caller=_CALLER,
            )
        indices = (
            "all"
            if is_all(self._selection)
            else select(topology, selection=self._selection, syntax=self._syntax)
        )
        self._atoms = retained_atoms(topology, indices, _CALLER)
        self._n_atoms = size if is_all(self._atoms) else len(self._atoms)
        self._groups = integrator.getIntegrationForceGroups()
        self._start = simulation.currentStep
        if self._constants["constant_id_step"]:
            self._constants["id_step"] = self._interval
        if self._constants["constant_time_step"]:
            self._constants["time_step"] = (
                self._interval * integrator.getStepSize().value_in_unit(unit.picosecond)
            )
        if "temperature" in self._fields:
            self._temperature_method = "computeSystemTemperature"
            if not hasattr(integrator, "computeSystemTemperature"):
                from molsysmt.molecular_mechanics import get_degrees_of_freedom

                self._temperature_method = "kinetic_energy"
                self._dof = get_degrees_of_freedom(
                    context, definition="kinetic_temperature"
                )
                if self._dof <= 0:
                    raise StructuralInconsistencyError(
                        reason="Kinetic temperature requires positive degrees of freedom.",
                        caller=_CALLER,
                    )

        inventory = {}
        if self._topology is not False:
            native = read_native(
                topology, atom_indices=self._atoms, get_missing_bonds=False
            )
            inventory.update(
                topology=native.topology, chemical_states=native.chemical_states
            )
        self._writer = TrajectoryWriter(
            self._path,
            n_atoms=self._n_atoms,
            fields=self._fields,
            compression=self._compression,
            **inventory,
        )
        if self._initial:
            state = context.getState(
                **dict.fromkeys(self._include, True),
                groups=self._groups,
                enforcePeriodicBox=context.getSystem().usesPeriodicBoundaryConditions(),
            )
            self.report(simulation, state)

    def describeNextReport(self, simulation):
        """Requesting only the OpenMM State components used at the next step."""
        if not self._closed and self._writer is None:
            self._initialize(simulation)
        until = self._interval - simulation.currentStep % self._interval
        if (
            self._auto_close
            and not self._closed
            and simulation.currentStep + until > self._start + self._steps
        ):
            self.close()
        if self._closed:
            return {"steps": 0, "include": []}
        return {"steps": until, "include": self._include, "periodic": None}

    def _temperature_kelvin(self, simulation, kinetic_energy):
        from openmm import unit

        if self._dof is None:
            temperature = simulation.context.getIntegrator().computeSystemTemperature()
        else:
            temperature = 2 * kinetic_energy / (self._dof * unit.MOLAR_GAS_CONSTANT_R)
        kelvin = temperature.value_in_unit(unit.kelvin)
        if not isfinite(kelvin):
            raise StructuralInconsistencyError(
                reason="OpenMM returned a non-finite system temperature.",
                caller=_CALLER,
            )
        return kelvin

    def report(self, simulation, state):
        """Appending one complete structure from the supplied OpenMM State."""
        from openmm import unit

        from molsysmt.native import Structures

        step = simulation.currentStep
        data = {"structure_id": np.array([step], dtype=np.int64)}
        if "time" in self._fields:
            data["time"] = np.array([state.getTime().value_in_unit(unit.picosecond)])
        if "box" in self._fields:
            data["box"] = state.getPeriodicBoxVectors(asNumpy=True).value_in_unit(
                unit.nanometer
            )[None]
        for name, getter, target in (
            ("coordinates", state.getPositions, unit.nanometer),
            ("velocities", state.getVelocities, unit.nanometer / unit.picosecond),
        ):
            if name in self._fields:
                values = getter(asNumpy=True).value_in_unit(target)
                data[name] = (values if is_all(self._atoms) else values[self._atoms])[
                    None
                ]
        if "potential_energy" in self._fields:
            data["potential_energy"] = np.array(
                [state.getPotentialEnergy().value_in_unit(unit.kilojoules_per_mole)]
            )
        if "kinetic_energy" in self._fields:
            kinetic = state.getKineticEnergy()
            data["kinetic_energy"] = np.array(
                [kinetic.value_in_unit(unit.kilojoules_per_mole)]
            )
            if "temperature" in self._fields:
                data["temperature"] = np.array(
                    [self._temperature_kelvin(simulation, kinetic)]
                )
        self._writer.append(Structures(**data, **self._constants, skip_digestion=True))
        if self._first_step is None:
            self._first_step = step
        self._last_step = step
        if (
            self._auto_close
            and step + self._interval - step % self._interval
            > self._start + self._steps
        ):
            self.close()

    @recorded_call(_CALLER + ".close", "molecular_mechanics")
    @arg_digest()
    def close(self, *, return_recorda=False):
        """Closing the trajectory and optionally reporting the completed output.

        Parameters
        ----------
        return_recorda : bool, default=False
            Request a bounded Recorda summary of the written trajectory.

        Returns
        -------
        None or tuple
            With return_recorda=True, return (None, operation_record).
        """
        import openmm

        if self._writer is not None and not self._closed:
            self._writer.close()
        self._closed = True
        if captures_outputs():
            record_execution(
                "trajectory",
                format_version=DEFAULT_WRITE_VERSION,
                openmm_version=openmm.__version__,
                output=self._path.name,
                n_structures=self._writer.n_structures if self._writer else 0,
                first_step=self._first_step,
                last_step=self._last_step,
                report_interval=self._interval,
                fields=list(self._fields),
                n_atoms=getattr(self, "_n_atoms", None),
                atom_indices=_recorded_indices(getattr(self, "_atoms", None)),
                topology=self._topology is not False,
                temperature_method=self._temperature_method,
                thermodynamic_scope="system",
                kinetic_degrees_of_freedom=self._dof,
                initial_integration_force_groups=getattr(self, "_groups", None),
                mechanical_parameters_saved=False,
                file_created=self._writer is not None,
            )
