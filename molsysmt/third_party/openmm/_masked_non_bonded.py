"""Evaluate selected subsets of one OpenMM NonbondedForce on a private copy."""

from collections import defaultdict

import numpy as np

from molsysmt._private.mechanical_identity import coordinates_nm_sha256, json_sha256
from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt._recorda import captures_outputs, record_execution

from ._energy_decomposition import context_from_snapshot
from ._non_bonded import exception_parameters, force_summary, particle_table
from ._system_identity import system_sha256


def _record_model(context, system, index, force, snapshot):
    """Identify the unmasked model and the State copied into the evaluation."""
    import openmm

    nm = openmm.unit.nanometer
    positions = snapshot.getPositions(asNumpy=True).value_in_unit(nm)
    box = snapshot.getPeriodicBoxVectors(asNumpy=True).value_in_unit(nm)
    parameters = snapshot.getParameters()
    values = {}
    for i in range(force.getNumGlobalParameters()):
        name = force.getGlobalParameterName(i)
        value = parameters[name]
        values[name] = value if np.isfinite(value) else str(value)
    include = len(values) <= 32 and all(0 < len(key) <= 128 for key in values)
    record_execution(
        "non_bonded_model",
        openmm_version=openmm.__version__,
        platform=context.getPlatform().getName(),
        system_sha256=system_sha256(system),
        n_particles=system.getNumParticles(),
        n_other_forces=system.getNumForces() - 1,
        **force_summary(system, index, force),
        n_particle_offsets=force.getNumParticleParameterOffsets(),
        n_exception_offsets=force.getNumExceptionParameterOffsets(),
        n_global_parameters=len(values),
        global_parameters=values if include else None,
        global_parameters_status="included" if include else "omitted_by_size",
        global_parameters_sha256=json_sha256(values),
        coordinates_nm_sha256=coordinates_nm_sha256(positions),
        box_nm=box.tolist(),
    )


def _working_context(context, caller):
    from openmm import NonbondedForce

    from molsysmt import copy

    system = copy(context.getSystem())
    forces = system.getForces()
    standard = [i for i, f in enumerate(forces) if isinstance(f, NonbondedForce)]
    if len(standard) != 1:
        raise NotImplementedMethodError(
            method="nonbonded decomposition with exactly one OpenMM NonbondedForce",
            arguments={"n_nonbonded_forces": len(standard)},
            caller=caller,
        )
    force = forces[standard[0]]
    snapshot = context.getState(getPositions=True, getParameters=True)
    if captures_outputs():
        _record_model(context, system, standard[0], force, snapshot)
    for other in forces:
        other.setForceGroup(1)
    force.setForceGroup(0)
    force.setReciprocalSpaceForceGroup(0)
    system.setDefaultPeriodicBoxVectors(*snapshot.getPeriodicBoxVectors())
    return context_from_snapshot(context, system, snapshot), force


def _offsets(count, read):
    """Group parameter scales by the particle or exception they modify."""
    by_target = defaultdict(list)
    for index in range(count):
        name, target, *scales = read(index)
        by_target[target].append((index, name, scales))
    return by_target


def masked_energy(context, rows, columns, *, caller):
    """Evaluate E(A), or E(A union B) - E(A) - E(B), in kJ/mol."""
    from openmm import unit

    evaluation, force = _working_context(context, caller)
    particles = particle_table(force, caller)
    particle_offsets = _offsets(
        force.getNumParticleParameterOffsets(), force.getParticleParameterOffset
    )
    exception_offsets = _offsets(
        force.getNumExceptionParameterOffsets(), force.getExceptionParameterOffset
    )
    exceptions = {}
    incident = defaultdict(list)
    for index, (a, b, q, sigma, epsilon) in enumerate(
        exception_parameters(force, caller)
    ):
        if q == 0 and epsilon == 0 and index not in exception_offsets:
            continue
        exceptions[index] = (a, b, (q, sigma, epsilon))
        incident[a].append(index)
        incident[b].append(index)

    active = set(range(len(particles)))
    zero = (0.0, 0.0, 0.0)

    def energy(selected):
        nonlocal active
        if not selected:
            return 0.0
        changed = active ^ selected
        for i in changed:
            keep = i in selected
            force.setParticleParameters(i, *(particles[i] if keep else zero))
            for index, name, scales in particle_offsets.get(i, ()):
                force.setParticleParameterOffset(
                    index, name, i, *(scales if keep else zero)
                )
        for i in {idx for p in changed for idx in incident.get(p, ())}:
            a, b, parameters = exceptions[i]
            keep = a in selected and b in selected
            force.setExceptionParameters(i, a, b, *(parameters if keep else zero))
            for index, name, scales in exception_offsets.get(i, ()):
                force.setExceptionParameterOffset(
                    index, name, i, *(scales if keep else zero)
                )
        if changed:
            force.updateParametersInContext(evaluation)
            active = selected
        state = evaluation.getState(getEnergy=True, groups={0})
        return state.getPotentialEnergy().value_in_unit(unit.kilojoule_per_mole)

    if columns is None:
        return energy(set(rows[0]))
    left, right = [set(row) for row in rows], [set(column) for column in columns]
    row_energy = [energy(row) for row in left]
    col_energy = [energy(column) for column in right]
    values = np.zeros((len(left), len(right)))
    for i, row in enumerate(left):
        for j, column in enumerate(right):
            if row and column:
                values[i, j] = energy(row | column) - row_energy[i] - col_energy[j]
    return values
