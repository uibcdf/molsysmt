"""Validate ordered atom selections and their target OpenMM particles."""

import numpy as np

from molsysmt._private.smonitor import ArgumentError


def mapped_selection(
    molecular_system,
    selection,
    particle_indices,
    *,
    n_atoms,
    n_particles,
    syntax,
    caller,
    structure_indices="all",
    selection_argument="selection",
    particle_argument="particle_indices",
):
    """Resolve source membership once and validate its declared particle mapping."""
    source = selected_atoms(
        molecular_system,
        selection,
        n_atoms=n_atoms,
        syntax=syntax,
        structure_indices=structure_indices,
        caller=caller,
        selection_argument=selection_argument,
    )
    if particle_indices is None and n_particles != n_atoms:
        raise ArgumentError(
            particle_argument,
            caller=caller,
            message="Provide an explicit particle map for an unequal atom axis.",
        )
    target = source if particle_indices is None else np.asarray(particle_indices)
    if (
        target.shape != source.shape
        or target.dtype.kind not in "iu"
        or np.any(target < 0)
        or np.any(target >= n_particles)
        or np.unique(target).size != target.size
    ):
        raise ArgumentError(particle_argument, value=particle_indices, caller=caller)
    return source, target


def project_atoms(atoms, n_atoms, n_particles, forward, caller):
    """Check the entire forward map, then project the ordered source positions."""
    if forward is None:
        if n_atoms != n_particles:
            raise ArgumentError(
                "atom_to_particle",
                caller=caller,
                message="Provide a map when the two axes differ in size.",
            )
        return atoms
    if forward.shape != (n_atoms,):
        raise ArgumentError(
            "atom_to_particle",
            caller=caller,
            message="Supply one particle position per source atom.",
        )
    mapped = forward[forward >= 0]
    if (
        np.any(mapped >= n_particles)
        or len(np.unique(mapped)) != len(mapped)
        or np.any(forward[atoms] < 0)
    ):
        raise ArgumentError(
            "atom_to_particle",
            caller=caller,
            message="Map every restrained atom and use each mapped particle at most once.",
        )
    return forward[atoms]


def selected_atoms(
    molecular_system,
    selection,
    *,
    n_atoms,
    syntax,
    structure_indices,
    caller,
    selection_argument="selection",
):
    """Get a distinct ordered population on the source axis."""
    from molsysmt.basic import select

    if isinstance(selection, str):
        selected = select(
            molecular_system,
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
        )
    else:
        selected = selection
    try:
        source = np.asarray(selected)
    except (TypeError, ValueError) as error:
        raise ArgumentError(
            selection_argument, value=selection, caller=caller
        ) from error
    if (
        source.ndim != 1
        or not source.size
        or source.dtype.kind not in "iu"
        or n_atoms is None
        or np.any(source < 0)
        or np.any(source >= n_atoms)
        or np.unique(source).size != source.size
    ):
        raise ArgumentError(selection_argument, value=selection, caller=caller)
    return source
