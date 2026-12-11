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


def record_snapshot(state, *, coordinates, velocities, cell):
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
