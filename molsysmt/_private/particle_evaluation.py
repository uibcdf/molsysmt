"""Resolve a native potential, chemical state and pose before choosing an evaluator."""

from typing import NamedTuple

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.mechanical_identity import coordinates_nm_sha256, json_sha256
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import captures_outputs, record_execution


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
    require_no_cutoff(method, caller)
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


def require_no_cutoff(non_bonded_method, caller):
    if not isinstance(non_bonded_method, str) or non_bonded_method.lower() not in {
        "no cutoff",
        "nocutoff",
        "no_cutoff",
        "no-cutoff",
    }:
        raise ArgumentError(
            "non_bonded_method",
            caller=caller,
            message="Use 'no cutoff' for an explicit nonperiodic particle model.",
        )


def has_particle_positions(block):
    """Check that each particle has either an atom or a site definition."""
    covered = np.zeros(len(block["mass"]), dtype=bool)
    covered[block["atom_to_particle"]] = True
    for group in block["virtual_sites"]:
        covered[group["site_indices"]] = True
    return bool(covered.all())


def check_state(source, request, frames, caller):
    """Check the structure-to-state association independently of the binding."""
    facts = request.facts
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


def model_evidence(source, request, unused):
    """Identify the selected native table and its chemical inventory."""
    from molsysmt.chemical_states._chemical_graph import chemical_graph_digest
    from molsysmt.native._particle_parameters import evidence

    block, facts = request
    mapping = block["atom_to_particle"]
    return dict(
        **facts,
        non_bonded_method="no_cutoff",
        n_mapped_atoms=len(mapping),
        atom_to_particle_sha256=json_sha256(mapping),
        chemical_graph_sha256=chemical_graph_digest(
            source, facts["chemical_state_index"]
        ),
        unused_working_parameters=unused,
        **evidence(block, len(mapping)),
    )


def atom_positions_nm(source, request, caller):
    """Return a single finite atom pose without applying distance constraints."""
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
    if captures_outputs():
        record_execution(
            "energy_pose",
            structure_index=0,
            coordinates_nm_sha256=coordinates_nm_sha256(xyz),
        )
    return xyz


def pair_atom_positions_nm(source, request, caller):
    """Resolve the pose and require a declared position for every pair particle."""
    atoms = atom_positions_nm(source, request, caller)
    check_state(source, request, [0], caller)
    block, facts = request
    if "virtual_sites" not in block or not has_particle_positions(block):
        error = StructuralInconsistencyError(
            reason="Declare virtual_sites and supply a position rule for every particle without an atom.",
            caller=caller,
        )
        error.extra["particle_selection"] = dict(
            reason="incomplete_particle_geometry", **facts
        )
        raise error
    return atoms
