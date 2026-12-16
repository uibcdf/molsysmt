"""Prepare the OpenMM working copy, axes and evidence for local minimization."""

from copy import deepcopy
from dataclasses import dataclass

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.atom_maps import map_sha256
from molsysmt._private.smonitor import (
    ArgumentConflictError,
    ArgumentError,
    StructuralInconsistencyError,
)
from molsysmt._recorda import captures_outputs
from molsysmt.third_party.openmm._system_inspection import inspect_system

from ._parameterized_identity import (
    DIGESTS,
    MODEL_SCHEMA,
    SCHEMA,
    compare_parameterization,
)


@dataclass(frozen=True, slots=True)
class _LocalModel:
    """Inputs to one optimization, with separate report and journal fields."""

    working: object
    positions_nm: np.ndarray
    mobile_particles: np.ndarray
    fixed_particles: np.ndarray
    report_fields: dict
    recorda_fields: dict


def prepare_local_model(source, model, mobile, coordinates, *, method, inputs, caller):
    """Resolve the producer once, before entering the common optimizer."""
    from openmm import unit

    from molsysmt.molecular_mechanics._amber_parameter_inheritance import (
        POLAR_PROFILE,
        PROFILE,
    )
    from molsysmt.molecular_mechanics._amber_solvation import SCHEMA as SOLVATED
    from molsysmt.third_party.openmm import build_system_with_fixed_particles

    metadata = model.get("report")
    schema = metadata.get("schema") if isinstance(metadata, dict) else None
    solvated = schema == SOLVATED
    # Legacy imports can embed a second map in the report. They still
    # require the original topology and a complete carrier correspondence.
    imported = schema in (PROFILE, POLAR_PROFILE) or (
        "source_filename" in model and "atom_map" in model
    )
    if solvated != (inputs is not None) or (solvated and "source_filename" in model):
        raise ArgumentConflictError(
            "prepared_model",
            "model_inputs",
            caller=caller,
            reason="Supply the original periodic model and both dry inputs together.",
        )
    fields = {}
    evidence = {}
    check = None
    system_digest = None
    if solvated:
        from ._solvated_minimization import prepare_solvent_relaxation

        positions = coordinates
        working, atom_map, dry_map, relaxation = prepare_solvent_relaxation(
            source, model, inputs, mobile, positions, caller
        )
        fields.update(
            solvent_relaxation=relaxation, dry_atom_map=dry_map, chemical_state_index=0
        )
        system_digest = relaxation["initial_system_sha256"]
    elif imported:
        from molsysmt.molecular_mechanics._amber_parameter_identity import (
            verified_amber_frame,
        )

        if method != "L-BFGS":
            raise ArgumentConflictError(
                "method",
                "prepared_model",
                caller=caller,
                reason="The imported AMBER profile supports L-BFGS.",
            )
        model, positions = verified_amber_frame(
            source, model, 0, caller=caller, complete=True
        )
        atom_map = model["atom_map"]
        metadata = model["report"]
        fields["chemical_state_index"] = metadata["chemical_state_index"]
        system_digest = metadata["system_sha256"]
        evidence.update(
            structure_index=0,
            chemical_state_index=metadata["chemical_state_index"],
            topology_sha256=metadata["topology_sha256"],
            carrier_sha256=metadata["carrier_sha256"],
        )
    else:
        atom_map, positions, check = _mapped_positions(
            source, model, mobile, coordinates, caller
        )
        if check is not None:
            fields["parameterization_check"] = check
            system_digest = check["observed"].get("system_sha256")

    system = model["system"]
    forward = atom_map["source_to_output_atom_indices"]
    particles = forward[mobile]
    fixed = np.setdiff1d(np.arange(len(positions)), particles)
    if not solvated:
        if any(
            system.getParticleMass(int(i)).value_in_unit(unit.dalton) <= 0
            for i in particles
        ):
            raise ArgumentError(
                "mobile_selection",
                caller=caller,
                message="Each mobile particle needs positive mass.",
            )
        working = build_system_with_fixed_particles(system, fixed)

    parameterization = {
        key: value
        for key, value in metadata.items()
        if key not in ("atom_map", "source_atom_map")
    }
    # Dry imports already have a fresh report from the independent read.
    if solvated or check is not None:
        parameterization = deepcopy(parameterization)
    if imported or solvated:
        fields["structure_index"] = 0
        fields["fixed_atom_indices"] = np.setdiff1d(np.arange(len(forward)), mobile)
    fields.update(
        atom_map=atom_map,
        mobile_atom_indices=mobile,
        mobile_particle_indices=particles,
        fixed_particle_indices=fixed,
        omitted_atom_indices=np.flatnonzero(forward < 0),
        physical_model=inspect_system(system),
        parameterization=parameterization,
    )
    if captures_outputs():
        from ._system_identity import system_sha256

        evidence.update(
            system_sha256=system_digest or system_sha256(system),
            atom_map_sha256=map_sha256(atom_map),
            n_mobile=len(mobile),
            n_fixed=len(fixed),
            n_omitted=len(fields["omitted_atom_indices"]),
        )
    return _LocalModel(working, positions, particles, fixed, fields, evidence)


def _check_construction(source, model, map_name, caller):
    """Check all available construction evidence before fixing any particles."""
    metadata = model["report"]
    identity = metadata.get("identity")
    if metadata.get("schema") != MODEL_SCHEMA and not (
        isinstance(identity, dict) and identity.get("schema") == SCHEMA
    ):
        return None

    # The 0.24.0 builder already used @1, before identity was introduced.
    if "identity" not in metadata:
        return dict(
            status="unevaluated",
            reason="missing_identity",
            map_name=map_name,
            observed={},
            unchecked_fields=list(DIGESTS),
        )
    # The precursor can carry fewer atoms than the prepared model. Its
    # chemistry cannot be substituted for that of the prepared carrier.
    prepared = source if map_name == "atom_map" else None
    check = compare_parameterization(prepared, model)
    if check["status"] not in ("verified", "partial"):
        raise StructuralInconsistencyError(
            reason=f"OpenMM construction evidence failed ({check['reason']}).",
            caller=caller,
        )
    return dict(
        status=check["status"],
        reason=check["reason"],
        map_name=map_name,
        observed=check["observed"],
        unchecked_fields=[key for key in DIGESTS if key not in check["observed"]],
    )


def _mapped_positions(source, model, mobile, coordinates, caller):
    from openmm import System

    from molsysmt.element.atom import compose_atom_maps

    try:
        system = model["system"]
        metadata = model["report"]
        if not isinstance(system, System):
            raise TypeError("The prepared model requires an OpenMM System.")
        maps = [
            (name, compose_atom_maps([metadata[name]]))
            for name in ("atom_map", "source_atom_map")
            if metadata.get(name) is not None
        ]
        if not maps:
            raise KeyError("atom_map")
        positions = np.asarray(puw.get_value(model["coordinates"], to_unit="nm"))
    except (KeyError, AttributeError, TypeError, ValueError) as error:
        raise ArgumentError("prepared_model", caller=caller, cause=error) from error

    particles = system.getNumParticles()
    if positions.shape == (1, particles, 3):
        positions = positions[0]
    topology = source.topology.atoms
    ids = topology["atom_id"].to_numpy()
    names = topology["atom_name"].to_numpy()
    candidates = [
        (name, atom_map)
        for name, atom_map in maps
        if atom_map["n_source_atoms"] == len(topology)
        and atom_map["n_output_atoms"] == particles
        and np.array_equal(atom_map.get("source_atom_ids"), ids)
        and (
            "source_atom_names" not in atom_map
            or np.array_equal(atom_map["source_atom_names"], names)
        )
        and not np.any(atom_map["source_atom_status"] == "merged")
    ]
    if (
        not candidates
        or positions.shape != (particles, 3)
        or not np.isfinite(positions).all()
    ):
        raise StructuralInconsistencyError(
            reason="The prepared particle model does not match the source atom axis.",
            caller=caller,
        )

    # Accept equivalent unit encodings within floating point roundoff and send
    # the source values themselves to the context.
    epsilon = 8 * np.finfo(float).eps
    forward_key = "source_to_output_atom_indices"
    matches = []
    for name, candidate in candidates:
        forward = candidate[forward_key]
        retained = forward >= 0
        if retained.any() and np.allclose(
            positions[forward[retained]],
            coordinates[retained],
            atol=epsilon,
            rtol=epsilon,
        ):
            matches.append((name, candidate))
    if not matches:
        raise StructuralInconsistencyError(
            reason="The prepared particle positions do not match the source structure.",
            caller=caller,
        )
    map_name, atom_map = matches[0]
    forward = atom_map[forward_key]
    if any(not np.array_equal(forward, match[forward_key]) for _, match in matches[1:]):
        raise StructuralInconsistencyError(
            reason="The prepared model has conflicting maps for the source structure.",
            caller=caller,
        )
    if np.any(forward[mobile] < 0):
        raise StructuralInconsistencyError(
            reason="The prepared model does not represent every mobile atom.",
            caller=caller,
        )
    retained = forward >= 0
    if not retained.all():
        if (
            source.chemical_states is None
            or source.chemical_states.n_chemical_states != 1
        ):
            raise StructuralInconsistencyError(
                reason="An omitted atom requires a single source chemical state to verify bonds.",
                caller=caller,
            )
        bonds = source.chemical_states.get_bonds()[
            ["atom1_index", "atom2_index"]
        ].to_numpy(dtype=int)
        endpoints = retained[bonds]
        if np.any(endpoints[:, 0] != endpoints[:, 1]):
            raise StructuralInconsistencyError(
                reason="The prepared particle model cuts a source covalent bond.",
                caller=caller,
            )
    check = _check_construction(source, model, map_name, caller)
    positions = np.array(positions, dtype=float, copy=True)
    positions[forward[retained]] = coordinates[retained]
    return atom_map, positions, check
