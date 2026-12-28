"""Validate whole-object access separately from snapshot projection."""

from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt._private.variables import is_all
from molsysmt._recorda import record_conversion_result


def record_integrator(integrator):
    """Read back the settings of the integrator bound to this runtime."""
    from molsysmt._recorda import captures_outputs

    if not captures_outputs():
        return

    from openmm import LangevinMiddleIntegrator, unit

    facts = {"integrator": type(integrator).__name__}
    if isinstance(integrator, LangevinMiddleIntegrator):
        facts.update(
            temperature_K=integrator.getTemperature().value_in_unit(unit.kelvin),
            friction_per_ps=integrator.getFriction().value_in_unit(unit.picosecond**-1),
        )
    record_conversion_result(
        "openmm_integrator",
        time_step_ps=integrator.getStepSize().value_in_unit(unit.picosecond),
        **facts,
    )


def require_one_pose(item, structure_indices, caller):
    from molsysmt.basic._index_validation import validate_structure_indices

    models = validate_structure_indices(
        item, structure_indices, caller, count_getter=lambda _: 1
    )
    if not is_all(models) and models != [0]:
        raise NotImplementedMethodError(
            method="exporting zero or multiple structures to a single OpenMM pose",
            caller=caller,
        )


def require_whole(item, atom_indices, structure_indices, caller):
    require_one_pose(item, structure_indices, caller)
    if not is_all(atom_indices):
        raise NotImplementedMethodError(
            method="projecting a live OpenMM runtime or its System onto selected atoms",
            caller=caller,
        )
    record_conversion_result("openmm_access", ownership="borrowed")


def reuse(item, atom_indices, structure_indices, copy_if_all, form):
    if copy_if_all or not is_all(atom_indices) or not is_all(structure_indices):
        raise NotImplementedMethodError(
            method=f"independent copy or subset of {form}",
            message=f"{form} supports only unrestricted reuse with copy_if_all=False.",
        )
    record_conversion_result("openmm_access", ownership="same_object")
    return item


def snapshot_for_get(context, requested, *, spatial=False):
    """Capture compatible live fields once, keeping inventory on its owner."""
    from ..openmm_State import attributes

    fields = {
        name
        for name in requested
        if attributes.get(name, False) and name not in {"n_atoms", "atom_index"}
    }
    if not any(
        name in ("coordinates", "velocities", "time") or name.startswith("box")
        for name in fields
    ):
        return None
    state = context.getState(
        getPositions=spatial or "coordinates" in fields,
        getVelocities="velocities" in fields,
    )
    return state, fields
