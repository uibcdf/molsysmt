"""Run OpenMM minimization with a budget shared by constraint-penalty cycles."""

import numpy as np

from molsysmt import pyunitwizard as puw

_HISTORY_LIMIT = 256


class _OptimizerHistory:
    """Keep sampled scalars, prioritizing penalty-phase starts and the final row."""

    def __init__(self, stride):
        self.stride = stride
        self.rows = []
        self.last = None
        self.phase = -1
        self.dropped = 0

    def _append(self, row):
        if len(self.rows) == _HISTORY_LIMIT:
            position = next(
                (i for i, entry in enumerate(self.rows) if not entry["phase_start"]), 0
            )
            del self.rows[position]
            self.dropped += 1
        self.rows.append(row)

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


def minimize(
    context, force_tolerance, max_iterations, return_report, history_stride=None
):
    from openmm import LocalEnergyMinimizer, MinimizationReporter, unit, version

    if force_tolerance is None and max_iterations == 0 and not return_report:
        LocalEnergyMinimizer.minimize(context)
        return None

    tolerance = (
        10.0
        if force_tolerance is None
        else float(puw.get_value(force_tolerance, to_unit="kJ/(mol*nm)"))
    )
    if not max_iterations and not return_report:
        LocalEnergyMinimizer.minimize(context, tolerance=tolerance)
        return None

    class BudgetReached(Exception):
        pass

    history = None if history_stride is None else _OptimizerHistory(history_stride)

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

    if constrained:
        rms = reporter.rms_gradient
        measure = "last_objective_gradient_rms_including_constraint_penalties"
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
    else:
        groups = context.getIntegrator().getIntegrationForceGroups()
        forces = context.getState(getForces=True, groups=groups).getForces(asNumpy=True)
        value = np.array(puw.get_value(forces, to_unit="kJ/(mol*nm)"), copy=True)
        mobile = [
            system.getParticleMass(i).value_in_unit(unit.dalton) > 0
            for i in range(system.getNumParticles())
        ]
        value[~np.asarray(mobile, dtype=bool)] = 0.0
        rms = float(np.sqrt(np.mean(value**2)))
        measure = "final_physical_force_rms"
        constraint_error = None
        converged = rms <= tolerance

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
        force_measure=measure,
        force_rms=None
        if rms is None
        else puw.standardize(puw.quantity(rms, "kJ/(mol*nm)")),
        last_reported_constraint_error=reporter.constraint_error
        if constrained
        else None,
        final_constraint_error=constraint_error,
        converged=converged,
        stop_reason="iteration_budget" if exhausted else "engine_returned",
    )
    if history is not None:
        report["optimizer_history"] = history.report(reporter.iterations)
    return report
