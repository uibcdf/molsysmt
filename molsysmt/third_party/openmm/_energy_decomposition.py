"""Evaluate identifiable OpenMM force contributions without editing the source."""

from collections import Counter
from copy import copy
from math import fsum, isclose, isfinite

from molsysmt._private.mechanical_identity import float64_sha256, json_sha256
from molsysmt._private.smonitor import (
    NotImplementedMethodError,
    StructuralInconsistencyError,
)
from molsysmt._recorda import captures_outputs, record_execution

from ._system_identity import state_facts
from ._system_inspection import includes_live_context

_CALLER = "molsysmt.molecular_mechanics.get_potential_energy"


def _force_keys(forces):
    names = [force.getName() for force in forces]
    counts = Counter(names)
    reserved = set(names)
    for index, name in enumerate(names):
        if counts[name] == 1:
            yield name
            continue
        key = f"{name} [force {index}]"
        while key in reserved:
            key += f" [force {index}]"
        reserved.add(key)
        yield key


def _groups(force, nonbonded_type):
    direct = force.getForceGroup()
    if not isinstance(force, nonbonded_type):
        return {direct}
    method = force.getNonbondedMethod()
    groups = {direct} if force.getIncludeDirectSpace() else set()
    if method in (force.Ewald, force.PME, force.LJPME):
        reciprocal = force.getReciprocalSpaceForceGroup()
        groups.add(direct if reciprocal == -1 else reciprocal)
    return groups


def _isolated(groups):
    return len(set().union(*groups)) == sum(map(len, groups))


def _independent_context(context, forces, snapshot, openmm):
    if len(forces) > 32:
        raise NotImplementedMethodError(
            method="OpenMM per-force energy decomposition",
            message="The constructed OpenMM model has more than 32 forces. "
            "Per-force decomposition requires a distinct group for each force.",
            caller=_CALLER,
        )
    system = copy(context.getSystem())
    for index, force in enumerate(system.getForces()):
        force.setForceGroup(index)
        if isinstance(force, openmm.NonbondedForce):
            force.setReciprocalSpaceForceGroup(-1)
    return context_from_snapshot(context, system, snapshot)


def context_from_snapshot(context, system, snapshot):
    """Use the source platform, execution properties and current State."""
    import openmm

    platform = context.getPlatform()
    properties = {
        name: platform.getPropertyValue(context, name)
        for name in platform.getPropertyNames()
    }
    evaluation = openmm.Context(
        system, openmm.VerletIntegrator(0.001), platform, properties
    )
    evaluation.setState(snapshot)
    return evaluation


def potential_energy(
    context, *, form, selected, decomposition, force_groups, particle_source=None
):
    """Evaluate one requested group mask or a verified per-force breakdown."""
    import openmm

    supplied = includes_live_context(form)
    isolate = False
    if decomposition:
        forces = context.getSystem().getForces()
        groups = [_groups(force, openmm.NonbondedForce) for force in forces]
        isolate = not _isolated(groups)
        if isolate and supplied:
            raise NotImplementedMethodError(
                method="OpenMM per-force energy decomposition",
                message="Per-force decomposition is unavailable with overlapping force "
                "groups in the live OpenMM Context. Assign each force distinct groups "
                "before constructing the Context or request the total potential energy.",
                caller=_CALLER,
            )

    if not supplied:
        context.computeVirtualSites()
    capture = captures_outputs()
    snapshot = context.getState(
        getEnergy=True,
        groups=-1 if force_groups is None else force_groups or 0,
        getPositions=isolate or capture,
        getParameters=isolate or capture,
    )
    total = snapshot.getPotentialEnergy()
    if decomposition:
        evaluation = context
        if isolate:
            evaluation = _independent_context(context, forces, snapshot, openmm)
            groups = [{i} for i in range(len(forces))]
        result, terms = _terms(evaluation, forces, groups, total)
    else:
        result = total
    if particle_source is not None:
        from molsysmt._private.scientific_attribution import credit_executed_software

        credit_executed_software(
            "openmm",
            openmm.__version__,
            _CALLER,
            observable="potential_energy",
            environment="complete_model",
        )
    if capture:
        from openmm import unit

        value = total.value_in_unit(unit.kilojoule_per_mole)
        facts = dict(
            **state_facts(context, snapshot),
            context_source=particle_source
            or (form if isinstance(form, str) and supplied else "converted"),
            parameter_synchronization="unverified" if supplied else "constructed",
            virtual_site_policy="as_supplied" if supplied else "recompute",
            scope="selected_subsystem" if selected else "complete_model",
            force_groups=None if force_groups is None else sorted(force_groups),
            status="evaluated" if isfinite(value) else "nonfinite",
            energy_kj_mol=value if isfinite(value) else None,
            decomposition=decomposition,
        )
        if decomposition:
            names = list(result)
            facts.update(
                isolated_copy=isolate,
                n_terms=len(terms),
                term_names_sha256=json_sha256(names),
                terms_kj_mol_sha256=float64_sha256(terms),
                terms_kj_mol=terms if len(terms) <= 32 else None,
                n_omitted_terms=len(terms) if len(terms) > 32 else 0,
            )
        record_execution("potential_energy", **facts)
    return result


def _terms(evaluation, forces, groups, total_energy):
    from openmm import unit

    zero = 0.0 * unit.kilojoule_per_mole
    energies = {
        key: (
            evaluation.getState(getEnergy=True, groups=mask).getPotentialEnergy()
            if mask
            else zero
        )
        for key, mask in zip(_force_keys(forces), groups, strict=True)
    }
    total = total_energy.value_in_unit(unit.kilojoule_per_mole)
    terms = [
        energy.value_in_unit(unit.kilojoule_per_mole) for energy in energies.values()
    ]
    if (
        not isfinite(total)
        or not all(map(isfinite, terms))
        or not isclose(fsum(terms), total, rel_tol=1e-6, abs_tol=1e-5)
    ):
        raise StructuralInconsistencyError(
            "The OpenMM force contributions do not reproduce the finite Context "
            "potential energy. Check that force groups reflect the initialized "
            "model and the platform supports their independent evaluation.",
            caller=_CALLER,
        )
    return energies, terms
