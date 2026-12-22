"""Resolve captured fields before requesting OpenMM vector buffers."""

from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all


def has_vectors(state, attribute):
    flags = state.getDataTypes()
    if attribute == "coordinates":
        return bool(flags & state.Positions)
    if attribute == "velocities":
        return bool(flags & state.Velocities)
    return bool(flags & (state.Positions | state.Velocities | state.Forces))


def particle_count(state):
    for flag, getter in (
        (state.Positions, state.getPositions),
        (state.Velocities, state.getVelocities),
        (state.Forces, state.getForces),
    ):
        if state.getDataTypes() & flag:
            return len(getter(asNumpy=True))
    return None


def selected_axes(state, atoms, structures, caller):
    from molsysmt.basic._index_validation import (
        validate_element_indices,
        validate_structure_indices,
    )

    structures = validate_structure_indices(
        state, structures, caller, count_getter=lambda _: 1
    )
    if atoms is not None and not is_all(atoms) and not has_vectors(state, "atom_index"):
        raise ArgumentError(
            "atom_indices",
            caller=caller,
            message="The State has no captured particle axis.",
        )
    atoms = validate_element_indices(
        state,
        atoms,
        "atom",
        "atom_indices",
        caller,
        count_getter=lambda _: particle_count(state),
    )
    return atoms, structures


def omitted_snapshot_fields(state, target, atoms, structures):
    """Identify captured fields outside the requested structural projection."""
    if structures is None or (not is_all(structures) and len(structures) == 0):
        return []
    fields = ["step_count"]
    flags = state.getDataTypes()
    if target == "XYZ":
        fields.extend(("box", "time"))
    if atoms is not None and (is_all(atoms) or len(atoms)):
        if target == "XYZ" and flags & state.Velocities:
            fields.append("velocities")
        if flags & state.Forces:
            fields.append("forces")
    if flags & state.Energy:
        fields.extend(("potential_energy", "kinetic_energy"))
    if flags & state.Parameters and state.getParameters():
        fields.append("context_parameters")
    if flags & state.ParameterDerivatives and state.getEnergyParameterDerivatives():
        fields.append("energy_parameter_derivatives")
    if flags & state.IntegratorParameters:
        fields.append("integrator_parameters")
    return fields


def record_snapshot(state, *, coordinates, velocities, cell, projection=None):
    from molsysmt._recorda import captures_outputs, record_conversion_result

    if captures_outputs():
        record_conversion_result(
            "openmm_snapshot",
            step=state.getStepCount(),
            positions_captured=has_vectors(state, "coordinates"),
            velocities_captured=has_vectors(state, "velocities"),
            coordinates_delivered=coordinates,
            velocities_delivered=velocities,
            box_delivered=cell,
        )
        if projection is not None:
            target, atoms, structures = projection
            record_conversion_result(
                "openmm_snapshot_projection",
                target=target,
                omitted_fields=omitted_snapshot_fields(
                    state, target, atoms, structures
                ),
            )
