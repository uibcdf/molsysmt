"""Submit an explicitly chosen native potential to a private OpenMM Context."""

import numpy as np

from molsysmt._private.mechanical_model import disclose_unused_parameters
from molsysmt._private.particle_evaluation import (
    atom_positions_nm,
    check_state,
    model_evidence,
)
from molsysmt._recorda import captures_outputs, record_execution

from . import _particle_transfer as transfer
from .platforms._resolve import resolve_platform


def create_context(source, request, frames, platform, caller):
    """Build one private Context for a single chemical state and ordered atom axis."""
    import openmm

    check_state(source, request, frames, caller)
    system = transfer.build_system(request.block)
    context = openmm.Context(
        system, openmm.VerletIntegrator(0.001), resolve_platform(platform, caller)
    )
    unused = disclose_unused_parameters(source, caller=caller)
    if captures_outputs():
        record_execution("particle_model", **model_evidence(source, request, unused))
    return context


def set_positions(context, xyz, mapping):
    """Scatter one pose in nm. The evaluator recomputes dependent particles."""
    from openmm import unit

    if mapping is not None:
        positions = np.zeros((context.getSystem().getNumParticles(), 3))
        positions[mapping] = xyz
    else:
        positions = xyz
    context.setPositions(positions * unit.nanometer)


def energy_context(source, request, platform, caller):
    """Submit exactly one native pose for an energy query."""
    xyz = atom_positions_nm(source, request, caller)
    context = create_context(source, request, [0], platform, caller)
    set_positions(context, xyz, request.block["atom_to_particle"])
    return context
