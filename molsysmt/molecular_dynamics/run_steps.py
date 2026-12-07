"""Advancing an initialized simulation and capturing its endpoint."""

from math import isfinite

import numpy as np
from depdigest import dep_digest
from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentConflictError, ArgumentError

_CALLER = "molsysmt.molecular_dynamics.run_steps"


@signal(tags=["api", "molecular_dynamics"])
@arg_digest()
@dep_digest("openmm")
def run_steps(molecular_system, n_steps, *, temperature=None, random_seed=None):
    """Advancing a prepared OpenMM simulation by a bounded number of steps.

    Parameters
    ----------
    molecular_system : openmm.Context or openmm.app.Simulation
        Initialized live engine with positions and a configured integrator.
        The call operates in place. Registered Simulation reporters run on
        their normal schedule.
    n_steps : int
        Positive integration-step budget in the OpenMM signed-integer range.
    temperature : quantity or None, default=None
        Finite positive temperature in K for an explicit, initial thermal
        velocity draw. None leaves existing velocities in use. The integrator
        settings and random number generator remain as supplied by the caller.
    random_seed : int or None, default=None
        Positive OpenMM seed for the thermal velocity draw. Supply both
        temperature and random_seed to initialize velocities.

    Returns
    -------
    dict
        A detached ``structures`` object with one snapshot in engine particle
        order, and ``report`` with engine, platform, integrator, step counts,
        physical time and potential and kinetic energies. Coordinates are in
        nm, velocities in nm/ps, time in ps and energies in kJ/mol. Periodic
        systems also include the live box vectors.

    Raises
    ------
    ArgumentError
        If the form, step budget, temperature or seed is invalid.
    ArgumentConflictError
        If only one of temperature and random_seed is supplied.
    RuntimeError
        If stepping or endpoint capture fails. The exception records the
        number of steps observed in the live context and chains the cause.

    Notes
    -----
    For a continuation, omit temperature and random_seed. For reproducibility
    of a stochastic integrator, control its seed when constructing the engine
    and use the same platform and configuration. Failed runs can leave a
    partially advanced context. The result carries no molecular topology or
    chemical-state assignment. When transferring the snapshot to a native
    model, use the atom order and chemical state established at preparation.

    See Also
    --------
    molsysmt.molecular_mechanics.potential_energy_minimization
        Relaxing the coordinates of a prepared model before dynamics.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from openmm import Context, Platform, System, VerletIntegrator, unit
    >>> system = System()
    >>> _ = system.addParticle(12.0)
    >>> context = Context(system, VerletIntegrator(0.001), Platform.getPlatformByName('Reference'))
    >>> context.setPositions([[0, 0, 0]] * unit.nanometer)
    >>> result = msm.molecular_dynamics.run_steps(context, 2)
    >>> result['report']['steps_completed']
    2

    .. versionadded:: 1.0.0
    """
    from openmm import Context, unit, version
    from openmm.app import Simulation

    from molsysmt.native import Structures

    if isinstance(molecular_system, Simulation):
        context = molecular_system.context
        step = molecular_system.step
    elif isinstance(molecular_system, Context):
        context = molecular_system
        step = context.getIntegrator().step
    else:
        raise ArgumentError(
            "molecular_system",
            value=molecular_system,
            caller=_CALLER,
            message="Expected a prepared OpenMM Context or Simulation.",
        )
    if (temperature is None) != (random_seed is None):
        raise ArgumentConflictError(
            "temperature",
            "random_seed",
            caller=_CALLER,
            reason="Provide both arguments for an explicit thermal velocity draw.",
        )
    temperature_kelvin = None
    if temperature is not None:
        temperature_kelvin = float(puw.get_value(temperature, to_unit="K"))
        if not isfinite(temperature_kelvin) or temperature_kelvin <= 0:
            raise ArgumentError("temperature", value=temperature, caller=_CALLER)
        if not 1 <= random_seed <= 2**31 - 1:
            raise ArgumentError("random_seed", value=random_seed, caller=_CALLER)

    platform = context.getPlatform().getName()
    integrator = type(context.getIntegrator()).__name__
    start_step = context.getStepCount()
    start_time = context.getTime().value_in_unit(unit.picosecond)
    try:
        if temperature_kelvin is not None:
            context.setVelocitiesToTemperature(
                temperature_kelvin * unit.kelvin, random_seed
            )
        step(n_steps)
        state = context.getState(positions=True, velocities=True, energy=True)
    except Exception as error:
        completed = context.getStepCount() - start_step
        raise RuntimeError(
            f"OpenMM {integrator} on {platform} failed after {completed} of "
            f"{n_steps} requested integration steps."
        ) from error

    final_step = state.getStepCount()
    final_time = state.getTime().value_in_unit(unit.picosecond)
    potential = state.getPotentialEnergy().value_in_unit(unit.kilojoule_per_mole)
    kinetic = state.getKineticEnergy().value_in_unit(unit.kilojoule_per_mole)
    box = None
    if context.getSystem().usesPeriodicBoundaryConditions():
        box = puw.quantity(
            state.getPeriodicBoxVectors(asNumpy=True).value_in_unit(unit.nanometer)[
                None
            ],
            "nm",
        )
    structures = Structures()
    structures.append(
        structure_id=[str(final_step)],
        time=puw.quantity(np.array([final_time]), "ps"),
        coordinates=puw.quantity(
            state.getPositions(asNumpy=True).value_in_unit(unit.nanometer)[None], "nm"
        ),
        velocities=puw.quantity(
            state.getVelocities(asNumpy=True).value_in_unit(
                unit.nanometer / unit.picosecond
            )[None],
            "nm/ps",
        ),
        box=box,
        potential_energy=puw.quantity(np.array([potential]), "kJ/mol"),
        kinetic_energy=puw.quantity(np.array([kinetic]), "kJ/mol"),
    )
    return {
        "structures": structures,
        "report": {
            "schema": "molsysmt.openmm_dynamics@1",
            "engine": "OpenMM",
            "engine_version": version.version,
            "platform": platform,
            "integrator": integrator,
            "start_step": start_step,
            "final_step": final_step,
            "steps_requested": n_steps,
            "steps_completed": final_step - start_step,
            "start_time_ps": start_time,
            "final_time_ps": final_time,
            "elapsed_time_ps": final_time - start_time,
            "potential_energy_kj_per_mol": potential,
            "kinetic_energy_kj_per_mol": kinetic,
            "velocity_temperature_kelvin": temperature_kelvin,
            "velocity_seed": random_seed,
        },
    }
