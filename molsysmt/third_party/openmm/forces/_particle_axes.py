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
