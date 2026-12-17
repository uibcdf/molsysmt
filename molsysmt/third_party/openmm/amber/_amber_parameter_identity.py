"""Bind the parameters and mappings of an imported AMBER model."""

from hashlib import file_digest, sha256
from json import dumps
from pathlib import Path

from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError


def amber_rejection(error):
    """Expose only bounded comparisons made by the AMBER adapters."""
    if isinstance(error, (ArgumentError, StructuralInconsistencyError)):
        return error.extra.get("amber_rejection") or error.extra.get(
            "amber_lj_rejection"
        )


def topology_digest(filename, *, caller, expected=None):
    """Bind each OpenMM read of a prmtop to the bytes verified for this operation."""
    with Path(filename).open("rb") as stream:
        observed = file_digest(stream, "sha256").hexdigest()
    if expected is not None and observed != expected:
        error = StructuralInconsistencyError(
            "The AMBER input changed during model construction.", caller=caller
        )
        error.extra["amber_rejection"] = dict(
            reason="changed_topology",
            expected_topology_sha256=expected,
            topology_sha256=observed,
        )
        raise error
    return observed


def carrier_sha256(atom_ids, names, elements, graph):
    """Hash the ordered atom labels and assigned bond graph without coordinates."""
    atoms = [
        (str(i), str(n), str(e))
        for i, n, e in zip(atom_ids, names, elements, strict=True)
    ]
    edges = sorted(sorted(map(int, edge)) for edge in graph.edges)
    return sha256(dumps([atoms, edges], ensure_ascii=True).encode()).hexdigest()


def verified_amber_frame(source, model, index, *, caller, complete=False):
    """Reproduce an imported model and gather the current pose in particle order."""
    import numpy as np
    from openmm import System

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.atom_maps import map_sha256
    from molsysmt.element.atom import compose_atom_maps
    from molsysmt.native import MolSys
    from molsysmt.third_party.openmm._system_identity import system_sha256

    from ._amber_parameter_inheritance import PROFILE
    from .import_amber_model import import_amber_model

    if (
        not isinstance(source, MolSys)
        or source.structures is None
        or source.topology is None
    ):
        raise ArgumentError(
            "molecular_system",
            caller=caller,
            message="Supply a native MolSys with coordinates.",
        )
    if (
        isinstance(index, (bool, np.bool_))
        or not 0 <= index < source.structures.n_structures
    ):
        raise ArgumentError("structure_index", caller=caller)
    if source.structures.box is not None:
        raise ArgumentError(
            "molecular_system",
            caller=caller,
            message="The mapped AMBER profile requires a nonperiodic carrier.",
        )
    report = model.get("report") if isinstance(model, dict) else None
    if (
        not isinstance(report, dict)
        or report.get("schema") != PROFILE
        or not isinstance(model.get("system"), System)
        or not isinstance(model.get("atom_map"), dict)
        or not isinstance(model.get("source_filename"), (str, Path))
    ):
        raise ArgumentError(
            "prepared_model",
            caller=caller,
            message="Supply the complete result of import_amber_model.",
        )
    scope = report.get("structure_indices")
    if (
        not isinstance(scope, list)
        or any(
            type(i) is not int or not 0 <= i < source.structures.n_structures
            for i in scope
        )
        or index not in scope
        or type(report.get("chemical_state_index")) is not int
    ):
        raise StructuralInconsistencyError(
            "The request is outside the imported structure or state scope.",
            caller=caller,
        )
    if system_sha256(model["system"]) != report.get("system_sha256"):
        raise StructuralInconsistencyError(
            "The imported AMBER System changed.", caller=caller
        )
    if not Path(model["source_filename"]).is_file():
        error = ArgumentError(
            "prepared_model",
            caller=caller,
            message="The original AMBER topology must be readable.",
        )
        error.extra["amber_rejection"] = dict(reason="unavailable_topology")
        raise error
    # Reimport from the source bytes to check the graph, labels, state and
    # effective parameters even if a caller also replaced the System digest.
    fresh = import_amber_model(
        source, model["source_filename"], model["atom_map"], structure_indices=scope
    )
    expected = dict(report)
    # Older clients supplied the same map and pose to the generic minimizer.
    embedded = expected.pop("atom_map", None)
    if expected != fresh["report"] or (
        embedded is not None
        and map_sha256(compose_atom_maps([embedded]))
        != fresh["report"]["atom_map_sha256"]
    ):
        raise StructuralInconsistencyError(
            "The AMBER carrier, map, file or import report changed.", caller=caller
        )
    mapping = fresh["atom_map"]
    axis = mapping["output_to_source_atom_indices"]
    if complete and (
        len(axis) != source.topology.n_atoms
        or np.any(mapping["source_to_output_atom_indices"] < 0)
    ):
        raise StructuralInconsistencyError(
            "This operation requires a complete AMBER complex map.", caller=caller
        )
    xyz = source.structures.get_coordinates(structure_indices=[int(index)])
    if xyz is None or xyz.shape != (1, source.topology.n_atoms, 3):
        raise StructuralInconsistencyError(
            "The AMBER carrier requires one coordinate triple per atom.", caller=caller
        )
    positions = np.asarray(puw.get_value(xyz, to_unit="nm"), dtype=float)[0, axis]
    if not np.isfinite(positions).all():
        raise StructuralInconsistencyError(
            "Mapped AMBER particle coordinates must be finite.", caller=caller
        )
    if "coordinates" in model:
        supplied = np.asarray(puw.get_value(model["coordinates"], to_unit="nm"))
        if supplied.shape == (1, *positions.shape):
            supplied = supplied[0]
        if supplied.shape != positions.shape or not np.allclose(
            supplied, positions, atol=2e-15, rtol=2e-15
        ):
            raise StructuralInconsistencyError(
                "The supplied AMBER positions disagree with the carrier.", caller=caller
            )
    return fresh, positions
