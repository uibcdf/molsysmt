"""Experimental, energy-checked FIRE on mobile Cartesian coordinates."""

import numpy as np

from molsysmt._private.smonitor import StructuralInconsistencyError

from ._openmm_minimization import _HISTORY_LIMIT

_CALLER = "molsysmt.molecular_mechanics.potential_energy_minimization"
_SETTINGS = dict(
    initial_step_ps=0.001,
    max_step_ps=0.01,
    min_step_ps=1e-12,
    max_displacement_nm=0.005,
    initial_mixing=0.1,
    mixing_decay=0.99,
    growth=1.1,
    reduction=0.5,
    delay=5,
)


def _evaluate(context, mobile):
    from openmm import unit

    state = context.getState(
        getPositions=True,
        getEnergy=True,
        getForces=True,
        groups=context.getIntegrator().getIntegrationForceGroups(),
    )
    xyz = state.getPositions(asNumpy=True).value_in_unit(unit.nanometer)
    energy = float(state.getPotentialEnergy().value_in_unit(unit.kilojoule_per_mole))
    force = state.getForces(asNumpy=True).value_in_unit(
        unit.kilojoule_per_mole / unit.nanometer
    )[mobile]
    rms = float(np.linalg.norm(force.ravel()) / np.sqrt(force.size))
    return xyz, energy, force, rms


def _trial(context, mobile, current, velocity, mass, dt):
    # Velocity Verlet in OpenMM units. kJ/(mol nm Da) equals nm/ps**2.
    xyz, energy, force, _ = current
    half = velocity + 0.5 * dt * force / mass
    delta = dt * half
    cap = _SETTINGS["max_displacement_nm"]
    if not np.isfinite(delta).all() or np.max(np.linalg.norm(delta, axis=1)) > cap:
        return "displacement_limit", current, velocity

    candidate = xyz.copy()
    candidate[mobile] += delta
    context.setPositions(candidate)
    new = _evaluate(context, mobile)
    if not np.isfinite([new[1], new[3]]).all() or not np.isfinite(new[0]).all():
        reason = "nonfinite"
    elif new[1] > energy:
        reason = "uphill"
    else:
        return "accepted", new, half + 0.5 * dt * new[2] / mass
    context.setPositions(xyz)
    return reason, current, velocity


def minimize_fire(context, mobile, tolerance, max_iterations, history_stride):
    from openmm import unit, version

    from molsysmt._private.scientific_attribution import credit_fire

    system = context.getSystem()
    mass = np.array(
        [system.getParticleMass(int(i)).value_in_unit(unit.dalton) for i in mobile]
    )[:, None]
    current = _evaluate(context, mobile)
    if not np.isfinite([current[1], current[3]]).all():
        raise StructuralInconsistencyError(
            caller=_CALLER,
            reason="FIRE requires finite initial energy and mobile forces.",
        )
    velocity = np.zeros_like(current[2])
    dt = _SETTINGS["initial_step_ps"]
    mixing = _SETTINGS["initial_mixing"]
    iterations = positive = resets = 0
    rejected = dict(displacement_limit=0, uphill=0, nonfinite=0)
    budget = max_iterations or 1000
    history = []
    sampled = 0
    while (
        current[3] > tolerance
        and iterations < budget
        and dt >= _SETTINGS["min_step_ps"]
    ):
        iterations += 1
        status, current, velocity = _trial(context, mobile, current, velocity, mass, dt)
        _, energy, force, rms = current
        trial_dt = dt
        if status != "accepted":
            rejected[status] += 1
        if rms > tolerance and status == "accepted" and np.sum(velocity * force) > 0:
            velocity = (1 - mixing) * velocity + (
                mixing * np.linalg.norm(velocity) / np.linalg.norm(force)
            ) * force
            positive += 1
            if positive > _SETTINGS["delay"]:
                dt = min(dt * _SETTINGS["growth"], _SETTINGS["max_step_ps"])
                mixing *= _SETTINGS["mixing_decay"]
        elif rms > tolerance:
            resets += 1
            positive = 0
            velocity.fill(0)
            dt *= _SETTINGS["reduction"]
            mixing = _SETTINGS["initial_mixing"]

        if history_stride is not None and (
            (iterations - 1) % history_stride == 0
            or iterations == budget
            or rms <= tolerance
            or dt < _SETTINGS["min_step_ps"]
        ):
            if len(history) == _HISTORY_LIMIT:
                del history[1]
            history.append(
                dict(
                    iteration=iterations,
                    status=status,
                    step_ps=trial_dt,
                    potential_energy=energy,
                    force_rms=rms,
                )
            )
            sampled += 1

    if current[3] <= tolerance:
        stop = "force_tolerance"
    elif iterations == budget:
        stop = "iteration_budget"
    else:
        stop = "step_underflow"
    doi = credit_fire(version.version, _CALLER, budget)
    report = dict(
        method="FIRE",
        experimental=True,
        implementation="molsysmt.fire_velocity_verlet@1",
        method_doi=doi,
        engine="OpenMM",
        engine_version=version.version,
        platform=context.getPlatform().getName(),
        settings=dict(_SETTINGS),
        max_iterations=max_iterations,
        effective_max_iterations=budget,
        iterations=iterations,
        accepted_steps=iterations - sum(rejected.values()),
        rejected_steps=rejected,
        velocity_resets=resets,
        stop_reason=stop,
    )
    if history_stride is not None:
        report["optimizer_history"] = dict(
            schema="molsysmt.fire_history@1",
            stride=history_stride,
            max_records=_HISTORY_LIMIT,
            omitted_iterations=iterations - len(history),
            truncated_by_limit=sampled > len(history),
            units=dict(
                potential_energy="kJ/mol", force_rms="kJ/(mol*nm)", step_ps="ps"
            ),
            rows=history,
        )
    return report
