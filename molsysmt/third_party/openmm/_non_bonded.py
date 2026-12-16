"""Read the current mapped OpenMM force without reconstructing its original recipe."""

from numbers import Integral

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.atom_maps import compose, map_sha256
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt.third_party.openmm._system_inspection import inspect_system

from ._parameterized_identity import MODEL_SCHEMA
from ._system_identity import system_sha256


def _mapping(model, n, caller):
    from openmm.app import Topology

    metadata = model.get("report")
    if not isinstance(metadata, dict) or metadata.get("schema") != MODEL_SCHEMA:
        raise ArgumentError(
            "model",
            caller=caller,
            message="Supply the complete result of build_parameterized_system.",
        )
    raw = metadata.get("atom_map")
    if not isinstance(raw, dict) or np.size(metadata.get("omitted_atom_indices")) != 0:
        return None
    if any(
        not isinstance(metadata.get(name), Integral)
        or isinstance(metadata[name], bool)
        or metadata[name] < 0
        for name in ("structure_index", "chemical_state_index")
    ):
        return None
    try:
        mapping = compose([raw])
    except (
        ArgumentError,
        StructuralInconsistencyError,
        TypeError,
        ValueError,
        KeyError,
    ):
        return None
    if (
        mapping["n_source_atoms"] != n
        or mapping["n_output_atoms"] != n
        or np.any(mapping["source_to_output_atom_indices"] < 0)
    ):
        return None
    top = model.get("topology")
    if (
        not isinstance(top, Topology)
        or top.getNumAtoms() != n
        or metadata["chemical_state_index"]
        != getattr(top, "_molsysmt_chemical_state_index", None)
    ):
        return None
    inverse = mapping["output_to_source_atom_indices"]
    for j, atom in enumerate(top.atoms()):
        if atom.index != j:
            return None
        for key, value in (("ids", atom.id), ("names", atom.name)):
            for axis, i in (("output", j), ("source", inverse[j])):
                labels = raw.get(f"{axis}_atom_{key}")
                if labels is None or labels[i] != value:
                    return None
    return mapping


def inspect_force(model, caller):
    """Return the observed settings, immediate map and single usable force."""
    import openmm as mm

    system = model.get("system")
    if not isinstance(system, mm.System):
        raise ArgumentError("model", caller=caller)
    n = system.getNumParticles()
    facts = dict(
        n_particles=n,
        openmm_version=mm.__version__,
        system_sha256=system_sha256(system),
    )

    def unavailable(reason):
        facts["reason"] = reason
        return facts, None, None

    mapping = _mapping(model, n, caller)
    if mapping is None:
        return unavailable("incomplete_atom_map")
    facts.update(
        n_source_atoms=mapping["n_source_atoms"],
        atom_map_sha256=map_sha256(mapping),
        structure_index=int(model["report"]["structure_index"]),
        chemical_state_index=int(model["report"]["chemical_state_index"]),
    )
    forces = list(system.getForces())
    indices = [i for i, f in enumerate(forces) if isinstance(f, mm.NonbondedForce)]
    facts["non_bonded_force_indices"] = indices
    if len(indices) > 1:
        return unavailable("multiple_non_bonded_forces")
    allowed = (
        mm.NonbondedForce,
        mm.HarmonicBondForce,
        mm.HarmonicAngleForce,
        mm.PeriodicTorsionForce,
        mm.RBTorsionForce,
        mm.CMMotionRemover,
    )
    unsupported = sorted(
        {type(f).__name__ for f in forces if not isinstance(f, allowed)}
    )
    if unsupported:
        facts["unsupported_force_types"] = unsupported
        return unavailable("unsupported_force")
    if not indices:
        return unavailable("missing_non_bonded_force")
    force = forces[indices[0]]
    facts.update(force_summary(system, indices[0], force), force_name=force.getName())
    if force.getNumParticles() != n:
        return unavailable("incomplete_particle_axis")
    if (
        force.getNumParticleParameterOffsets()
        or force.getNumExceptionParameterOffsets()
    ):
        return unavailable("parameter_offsets")

    return facts, mapping, force


def force_summary(system, index, force):
    """Describe the single standard force before any subset masking."""
    settings = inspect_system(system)["nonbonded"][0]
    cutoff = settings["cutoff_distance"]
    return dict(
        force_index=index,
        force_group=force.getForceGroup(),
        non_bonded_method=settings["method"],
        cutoff_distance_nm=None
        if cutoff is None
        else float(puw.get_value(cutoff, to_unit="nm")),
        n_exceptions=force.getNumExceptions(),
    )


def particle_parameters(force, index):
    from openmm import unit

    q, s, e = force.getParticleParameters(index)
    return (
        q.value_in_unit(unit.elementary_charge),
        s.value_in_unit(unit.nanometer),
        e.value_in_unit(unit.kilojoule_per_mole),
    )


def exception_parameters(force, caller):
    from openmm import unit

    n = force.getNumParticles()
    seen = set()
    for index in range(force.getNumExceptions()):
        a, b, q, s, e = force.getExceptionParameters(index)
        if min(a, b) < 0 or max(a, b) >= n or a == b:
            raise StructuralInconsistencyError(
                reason="Invalid OpenMM exception particle indices.", caller=caller
            )
        key = tuple(sorted((a, b)))
        if key in seen:
            raise StructuralInconsistencyError(
                reason="Duplicate OpenMM exception pair.", caller=caller
            )
        seen.add(key)
        yield (
            a,
            b,
            q.value_in_unit(unit.elementary_charge**2),
            s.value_in_unit(unit.nanometer),
            e.value_in_unit(unit.kilojoule_per_mole),
        )


def partition_recipe(model, force, facts, caller):
    """Limit partition energies to supported nonperiodic direct interactions."""
    from openmm import unit

    method = facts["non_bonded_method"]
    if method not in ("no_cutoff", "cutoff_nonperiodic"):
        return None, "unsupported_non_bonded_method"
    if not force.getIncludeDirectSpace():
        return None, "direct_space_disabled"
    if any(model["system"].isVirtualSite(i) for i in range(facts["n_particles"])):
        return None, "virtual_sites"
    cutoff = facts["cutoff_distance_nm"]
    dielectric = switch = None
    if method == "cutoff_nonperiodic":
        dielectric = force.getReactionFieldDielectric()
        if (
            not np.isfinite([cutoff, dielectric]).all()
            or cutoff <= 0
            or dielectric <= 0
        ):
            raise ArgumentError(
                "model", caller=caller, message="Invalid reaction field or cutoff."
            )
        if force.getUseSwitchingFunction():
            switch = force.getSwitchingDistance().value_in_unit(unit.nanometer)
            if not 0 <= switch < cutoff:
                raise ArgumentError(
                    "model", caller=caller, message="Invalid switching distance."
                )
    recipe = dict(
        forcefield=model["report"].get("forcefield"),
        non_bonded_method=method,
        cutoff_distance_nm=cutoff,
        reaction_field_dielectric=dielectric,
        switching_distance_nm=switch,
    )
    return recipe, None


def particle_table(force, caller):
    """Validate the complete particle table for energy evaluation."""
    n = force.getNumParticles()
    values = np.empty((n, 3))
    for i in range(n):
        values[i] = particle_parameters(force, i)
    if not np.isfinite(values).all() or np.any(values[:, 1:] < 0):
        raise ArgumentError(
            "model", caller=caller, message="Invalid particle parameters."
        )
    return values
