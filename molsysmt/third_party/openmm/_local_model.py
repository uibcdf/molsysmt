"""Resolve a mapped OpenMM model against the carrier used for minimization."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

from ._parameterized_identity import (
    DIGESTS,
    MODEL_SCHEMA,
    SCHEMA,
    compare_parameterization,
)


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


def mapped_positions(source, model, mobile, coordinates, caller):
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
    return system, atom_map, positions, check
