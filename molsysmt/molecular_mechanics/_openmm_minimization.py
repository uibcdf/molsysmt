"""Run OpenMM minimization with a budget shared by constraint-penalty cycles."""

import numpy as np

from molsysmt import pyunitwizard as puw

_HISTORY_LIMIT = 256


class _CoordinateSamples:
    """Keep the tail of the *retained* scalar history and one pending endpoint."""

    def __init__(self, context, selection, limit):
        from molsysmt._private.smonitor import ArgumentError

        count = context.getSystem().getNumParticles()
        self.indices = (
            np.arange(count)
            if isinstance(selection, str)
            else np.asarray(selection, dtype=np.int64).copy()
        )
        if not len(self.indices) or np.any(self.indices >= count):
            raise ArgumentError(
                "history_selection",
                caller="molsysmt.molecular_mechanics.potential_energy_minimization",
                message="Choose particles present in this Context.",
            )
        self.limit = limit
        self.samples = {}
        self.pending = None

    def observe(self, x):
        # An off-stride callback may be the last. Advanced indexing owns the copy.
        self.pending = np.asarray(x, dtype=float).reshape(-1, 3)[self.indices]

    def retain(self, callback, dropped):
        if dropped is not None:
            self.samples.pop(dropped, None)
        if len(self.samples) == self.limit:
            del self.samples[next(iter(self.samples))]
        self.samples[callback] = self.pending
        self.pending = None

    def finish(self, history, callbacks, projected):
        rows = history["rows"][-self.limit :]
        values = np.empty((len(rows), len(self.indices), 3), dtype=np.float64)
        for i, row in enumerate(rows):
            values[i] = self.samples.pop(row["callback"])
        metadata = dict(
            schema="molsysmt.openmm_coordinate_history@1",
            axis="openmm_particle",
            particle_indices=self.indices.tolist(),
            source="MinimizationReporter.x",
            coordinate_unit="nm",
            policy="last_retained_optimizer_rows",
            stride=history["stride"],
            max_samples=self.limit,
            n_samples=len(rows),
            n_callbacks=callbacks,
            omitted_callbacks=callbacks - len(rows),
            omitted_scalar_rows=len(history["rows"]) - len(rows),
            truncated_by_limit=len(history["rows"]) > self.limit
            or history["truncated_by_limit"],
            scalar_history_truncated=history["truncated_by_limit"],
            projected_after_budget_stop=projected,
            rows=[
                {k: r[k] for k in ("callback", "local_iteration", "penalty_phase")}
                for r in rows
            ],
        )
        self.coordinates = puw.quantity(values, "nm")
        return metadata


class _OptimizerHistory:
    """Keep sampled scalars, prioritizing penalty-phase starts and the final row."""

    def __init__(self, stride, samples=None):
        self.samples = samples
        self.stride = stride
        self.rows = []
        self.last = None
        self.phase = -1
        self.dropped = 0

    def _append(self, row):
        dropped = None
        if len(self.rows) == _HISTORY_LIMIT:
            position = next(
                (i for i, entry in enumerate(self.rows) if not entry["phase_start"]), 0
            )
            dropped = self.rows.pop(position)["callback"]
            self.dropped += 1
        self.rows.append(row)
        if self.samples is not None:
            self.samples.retain(row["callback"], dropped)

    def record(self, callback, iteration, gradient_rms, constraint_error, stats):
        strength = float(stats["restraint strength"])
        phase_start = self.last is None or strength != self.last["penalty_strength"]
        if phase_start:
            self.phase += 1
        self.last = {
            "callback": callback,
            "local_iteration": iteration,
            "penalty_phase": self.phase,
            "phase_start": phase_start,
            "potential_energy": float(stats["system energy"]),
            "penalty_energy": float(stats["restraint energy"]),
            "penalty_strength": strength,
            "objective_gradient_rms": gradient_rms,
            "max_relative_constraint_error": constraint_error,
        }
        if phase_start or (callback - 1) % self.stride == 0:
            self._append(self.last)

    def report(self, callbacks):
        if self.last is not None and self.rows[-1] is not self.last:
            self._append(self.last)
        return {
            "schema": "molsysmt.openmm_optimizer_history@1",
            "stride": self.stride,
            "max_records": _HISTORY_LIMIT,
            "omitted_callbacks": callbacks - len(self.rows),
            "truncated_by_limit": self.dropped > 0,
            "units": {
                "potential_energy": "kJ/mol",
                "penalty_energy": "kJ/mol",
                "penalty_strength": "kJ/(mol*nm**2)",
                "objective_gradient_rms": "kJ/(mol*nm)",
            },
            "rows": self.rows,
        }


def force_tolerance_value(force_tolerance):
    """Return the requested RMS tolerance in kJ/(mol nm), including the default."""
    if force_tolerance is None:
        return 10.0
    return float(puw.get_value(force_tolerance, to_unit="kJ/(mol*nm)"))


def record_model_selection(source, system, settings, control_origins, **facts):
    """Identify the physical request and the System used for optimization."""
    from molsysmt._recorda import record_execution
    from molsysmt.third_party.openmm._system_inspection import (
        inspect_system,
        recorded_settings,
    )

    facts.update(
        source=source,
        control_origins=control_origins,
        forcefield=settings.get("forcefield"),
        water_model=settings.get("water_model"),
        implicit_solvent=settings.get("implicit_solvent"),
        constraints=settings.get("constraints"),
        **recorded_settings(inspect_system(system)),
    )
    record_execution("model_selection", **facts)


def record_context(context, controls, initial, final):
    """Identify the actual Context independently of optional child conversions."""
    from openmm import unit

    from molsysmt._private.mechanical_identity import coordinates_nm_sha256
    from molsysmt.third_party.openmm._system_identity import state_facts

    facts = state_facts(context, initial)
    positions = final.getPositions(asNumpy=True).value_in_unit(unit.nanometer)
    record_model_selection(
        "on_demand" if controls else "provided_engine_model",
        context.getSystem(),
        {key: item["value"] for key, item in controls.items()},
        {key: item["origin"] for key, item in controls.items()},
        initial_positions_nm_sha256=facts.pop("coordinates_nm_sha256"),
        final_positions_nm_sha256=coordinates_nm_sha256(positions),
        **facts,
    )


def minimize(
    context,
    force_tolerance,
    max_iterations,
    return_report,
    history_stride=None,
    *,
    samples=None,
):
    """Minimize a complete Context, retaining its all-particle RMS convention."""
    from openmm import LocalEnergyMinimizer, unit

    if force_tolerance is None and max_iterations == 0 and not return_report:
        LocalEnergyMinimizer.minimize(context)
        return None

    tolerance = force_tolerance_value(force_tolerance)
    if not max_iterations and not return_report:
        LocalEnergyMinimizer.minimize(context, tolerance=tolerance)
        return None

    report = run_lbfgs(
        context,
        tolerance,
        max_iterations,
        return_report,
        history_stride,
        samples=samples,
    )
    system = context.getSystem()
    if report is None or system.getNumConstraints():
        return report

    groups = context.getIntegrator().getIntegrationForceGroups()
    forces = context.getState(getForces=True, groups=groups).getForces(asNumpy=True)
    value = np.array(puw.get_value(forces, to_unit="kJ/(mol*nm)"), copy=True)
    mobile = [
        system.getParticleMass(i).value_in_unit(unit.dalton) > 0
        for i in range(system.getNumParticles())
    ]
    value[~np.asarray(mobile, dtype=bool)] = 0.0
    rms = float(np.sqrt(np.mean(value**2)))
    report.update(
        force_measure="final_physical_force_rms",
        force_rms=puw.standardize(puw.quantity(rms, "kJ/(mol*nm)")),
        converged=rms <= tolerance,
    )
    return report


def run_lbfgs(
    context, tolerance, max_iterations, return_report, history_stride, *, samples=None
):
    """Run the optimizer and report constraint penalties when present.

    For an unconstrained model the caller evaluates the physical forces on
    its own axis. A local selection and a complete Context differ there.
    """
    from openmm import LocalEnergyMinimizer, MinimizationReporter, unit, version

    class BudgetReached(Exception):
        pass

    history = (
        None if history_stride is None else _OptimizerHistory(history_stride, samples)
    )

    class Reporter(MinimizationReporter):
        iterations = 0
        rms_gradient = None
        constraint_error = None
        positions = None

        def report(self, iteration, x, grad, args):
            self.iterations += 1
            if return_report:
                gradient = np.asarray(grad, dtype=float)
                self.rms_gradient = float(np.sqrt(np.mean(gradient**2)))
                self.constraint_error = float(args["max constraint error"])
                if history is not None:
                    if samples is not None:
                        samples.observe(x)
                    history.record(
                        self.iterations,
                        iteration,
                        self.rms_gradient,
                        self.constraint_error,
                        args,
                    )
            if max_iterations and self.iterations == max_iterations:
                self.positions = np.asarray(x, dtype=float).reshape(-1, 3)
                raise BudgetReached
            return False

    reporter = Reporter()
    system = context.getSystem()
    constrained = system.getNumConstraints() > 0
    exhausted = False
    try:
        LocalEnergyMinimizer.minimize(context, tolerance=tolerance, reporter=reporter)
    except BudgetReached:
        exhausted = True
        context.setPositions(reporter.positions * unit.nanometer)
        if constrained:
            context.applyConstraints(context.getIntegrator().getConstraintTolerance())

    if not return_report:
        return None

    from molsysmt._private.scientific_attribution import credit_executed_software

    credit_executed_software(
        "openmm",
        version.version,
        "molsysmt.molecular_mechanics.potential_energy_minimization",
        method="LocalEnergyMinimizer",
        max_iterations=max_iterations,
    )
    report = dict(
        schema="molsysmt.energy_minimization@1",
        method="L-BFGS",
        engine="OpenMM",
        engine_version=version.version,
        platform=context.getPlatform().getName(),
        force_tolerance=puw.standardize(puw.quantity(tolerance, "kJ/(mol*nm)")),
        max_iterations=max_iterations,
        iterations=reporter.iterations,
        last_reported_constraint_error=reporter.constraint_error
        if constrained
        else None,
        final_constraint_error=None,
        stop_reason="iteration_budget" if exhausted else "engine_returned",
    )
    if constrained:
        rms = reporter.rms_gradient
        positions = context.getState(getPositions=True).getPositions(asNumpy=True)
        positions = positions.value_in_unit(unit.nanometer)
        constraint_error = 0.0
        for index in range(system.getNumConstraints()):
            first, second, distance = system.getConstraintParameters(index)
            length = distance.value_in_unit(unit.nanometer)
            error = abs(
                np.linalg.norm(positions[first] - positions[second]) / length - 1
            )
            constraint_error = max(constraint_error, float(error))
        constraint_tolerance = context.getIntegrator().getConstraintTolerance()
        converged = (
            None
            if rms is None
            else rms <= tolerance
            and reporter.constraint_error <= max(1e-4, constraint_tolerance)
            and constraint_error <= constraint_tolerance
        )
        report.update(
            force_measure="last_objective_gradient_rms_including_constraint_penalties",
            force_rms=None
            if rms is None
            else puw.standardize(puw.quantity(rms, "kJ/(mol*nm)")),
            final_constraint_error=constraint_error,
            converged=converged,
        )
    if history is not None:
        report["optimizer_history"] = history.report(reporter.iterations)
        if samples is not None:
            report["coordinate_history"] = samples.finish(
                report["optimizer_history"],
                reporter.iterations,
                projected=exhausted and constrained,
            )
    return report
