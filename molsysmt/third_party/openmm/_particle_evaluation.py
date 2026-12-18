"""Evaluate an explicitly chosen native particle table on native atom coordinates."""

from typing import NamedTuple

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.mechanical_identity import coordinates_nm_sha256, json_sha256
from molsysmt._private.mechanical_model import disclose_unused_parameters
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import captures_outputs, record_execution

from . import _particle_transfer as transfer
from .platforms._resolve import resolve_platform


class _ParticleRequest(NamedTuple):
    block: dict
    facts: dict

    def selection_state(self, source):
        """Resolve state-dependent selectors without restricting reference-state syntaxes."""
        state = self.facts["chemical_state_index"]
        if state == source.chemical_states.reference_chemical_state_index:
            return "reference"
        return state


def resolve_request(source, table, position, method, caller):
    """Leave automatic construction and supplied engine models on their usual route."""
    if table is None and position is None and method is None:
        return None

    from molsysmt.native._mechanical_parameter_sets import select_particles

    block, facts = select_particles(source, table, None, position, caller=caller)
    transfer.require_no_cutoff(method, caller)
    structures = source.structures
    if (
        structures is None
        or structures.coordinates is None
        or structures.n_atoms != len(block["atom_to_particle"])
    ):
        raise ArgumentError(
            "molecular_system",
            caller=caller,
            message="Supply coordinates for the complete native atom inventory.",
        )
    return _ParticleRequest(block, facts)


def create_context(source, request, frames, platform, caller):
    """Build one private Context for a single chemical state and ordered atom axis."""
    import openmm

    block, facts = request
    state = source._resolve_structure_chemical_state_index(frames)
    if state != facts["chemical_state_index"]:
        error = StructuralInconsistencyError(
            reason="The selected structures and particle parameters refer to different chemical states.",
            caller=caller,
        )
        error.extra["particle_selection"] = dict(
            reason="chemical_state_mismatch", **facts
        )
        raise error

    system = transfer.build_system(block)
    context = openmm.Context(
        system, openmm.VerletIntegrator(0.001), resolve_platform(platform, caller)
    )
    unused = disclose_unused_parameters(source, caller=caller)
    if captures_outputs():
        from molsysmt.chemical_states._chemical_graph import chemical_graph_digest
        from molsysmt.native._particle_parameters import evidence

        mapping = block["atom_to_particle"]
        record_execution(
            "particle_model",
            **facts,
            non_bonded_method="no_cutoff",
            n_mapped_atoms=len(mapping),
            atom_to_particle_sha256=json_sha256(mapping),
            chemical_graph_sha256=chemical_graph_digest(source, state),
            unused_working_parameters=unused,
            **evidence(block, len(mapping)),
        )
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
    if source.structures.n_structures != 1:
        raise ArgumentError(
            "molecular_system",
            caller=caller,
            message="Extract a single structure for a potential energy measurement.",
        )
    xyz = puw.get_value(source.structures.coordinates[0], to_unit="nm")
    mapping = request.block["atom_to_particle"]
    if xyz.shape != (len(mapping), 3) or not np.all(np.isfinite(xyz)):
        raise StructuralInconsistencyError(
            reason="Supply one finite position for each native atom.", caller=caller
        )
    context = create_context(source, request, [0], platform, caller)
    set_positions(context, xyz, mapping)
    if captures_outputs():
        record_execution(
            "energy_pose",
            structure_index=0,
            coordinates_nm_sha256=coordinates_nm_sha256(xyz),
        )
    return context
