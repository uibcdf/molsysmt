"""Evaluate selected subsets of one OpenMM NonbondedForce on a private copy."""

from collections import defaultdict

import numpy as np

from molsysmt._private.smonitor import NotImplementedMethodError

from ._energy_decomposition import context_from_snapshot
from ._non_bonded import exception_parameters, particle_table


def _working_context(context, caller):
    from openmm import NonbondedForce

    from molsysmt import copy

    system = copy(context.getSystem())
    forces = system.getForces()
    standard = [f for f in forces if isinstance(f, NonbondedForce)]
    if len(standard) != 1:
        raise NotImplementedMethodError(
            method="nonbonded decomposition with exactly one OpenMM NonbondedForce",
            arguments={"n_nonbonded_forces": len(standard)},
            caller=caller,
        )
    for force in forces:
        force.setForceGroup(1)
    force = standard[0]
    force.setForceGroup(0)
    force.setReciprocalSpaceForceGroup(0)
    snapshot = context.getState(getPositions=True, getParameters=True)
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
