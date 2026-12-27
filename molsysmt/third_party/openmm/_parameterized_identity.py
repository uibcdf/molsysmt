"""Capture the immediate prepared source and the exact OpenMM export separately."""

from re import fullmatch

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.atom_maps import map_sha256
from molsysmt._private.mechanical_identity import (
    chemistry_sha256,
    coordinates_nm_sha256,
    json_sha256,
    stored_parameters_sha256,
)
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

from ._system_identity import system_sha256

SCHEMA = "molsysmt.openmm_parameterization_identity@2"
MODEL_SCHEMA = "molsysmt.openmm_parameterization@1"
SOURCE_DIGESTS = (
    "chemistry_sha256",
    "source_coordinates_nm_sha256",
    "scope_sha256",
)
EXPORT_DIGESTS = (
    "coordinates_nm_sha256",
    "atom_map_sha256",
    "immediate_map_sha256",
    "topology_sha256",
    "system_sha256",
    "recipe_sha256",
)
DIGESTS = SOURCE_DIGESTS + EXPORT_DIGESTS


def _recipe(report):
    fields = (
        "schema",
        "group_templates",
        "forcefield",
        "water_model",
        "implicit_solvent",
        "non_bonded_method",
        "constraints",
        "rigid_water",
        "remove_cm_motion",
        "reaction_field_dielectric",
        "recipe_files",
        "parameter_files",
        "software",
    )
    recipe = {name: report[name] for name in fields}
    if "rigid_water_scope" in report:
        recipe["rigid_water_scope"] = report["rigid_water_scope"]
    if "lennard_jones_switch" in report:
        recipe["lennard_jones_switch"] = report["lennard_jones_switch"]
    # Typed index/name pairs keep integer keys distinct from textual IDs.
    recipe["group_templates"] = sorted(recipe["group_templates"].items())
    cutoff = report["cutoff_distance"]
    if cutoff is not None and (
        not puw.is_quantity(cutoff)
        or not puw.check(puw.get_unit(cutoff), dimensionality={"[L]": 1})
        or np.ndim(puw.get_value(cutoff)) != 0
    ):
        raise ValueError("Invalid recipe cutoff.")
    recipe["cutoff_nm"] = (
        None if cutoff is None else float(puw.get_value(cutoff, to_unit="nm"))
    )
    return json_sha256(recipe)


def _topology(topology):
    from openmm import unit

    box = topology.getPeriodicBoxVectors()
    return json_sha256(
        dict(
            state=topology._molsysmt_chemical_state_index,
            chains=[(c.index, c.id) for c in topology.chains()],
            groups=[
                (r.index, r.chain.index, r.id, r.name, r.insertionCode)
                for r in topology.residues()
            ],
            atoms=[
                (
                    a.index,
                    a.residue.index,
                    a.id,
                    a.name,
                    None if a.element is None else a.element.symbol,
                    getattr(a, "formalCharge", None),
                )
                for a in topology.atoms()
            ],
            bonds=[
                (b[0].index, b[1].index, str(b.type), b.order) for b in topology.bonds()
            ],
            box_nm=None
            if box is None
            else np.asarray(box.value_in_unit(unit.nanometer)),
        )
    )


def _coordinates(value, size):
    from ._particle_axis import coordinates_nm

    return coordinates_nm_sha256(coordinates_nm(value, size))


def fingerprint(source, model):
    report = model["report"]
    structure = report["structure_index"]
    state = report["chemical_state_index"]
    for index, count in (
        (structure, source.structures.n_structures),
        (state, source.chemical_states.n_chemical_states),
    ):
        if type(index) is not int or not 0 <= index < count:
            raise ValueError("Invalid parameterization scope.")
    association = source._get_structure_chemical_state_indices([structure]).to_numpy(
        dtype=object, na_value=None
    )
    box = source.structures.get_box(structure_indices=[structure])
    return dict(
        chemistry_sha256=chemistry_sha256(source, state, include_atom_parameters=False),
        source_coordinates_nm_sha256=_coordinates(
            source.structures.get_coordinates(structure_indices=[structure]),
            source.topology.n_atoms,
        ),
        scope_sha256=json_sha256(
            dict(
                structure=structure,
                state=state,
                association=association,
                reference=source.chemical_states.reference_chemical_state_index,
                box_nm=None if box is None else puw.get_value(box, to_unit="nm"),
            )
        ),
        **export_fingerprint(model),
    )


def export_fingerprint(model):
    """Identify the exported model independently of access to its native source."""
    from openmm import System
    from openmm.app import Topology

    if not isinstance(model["system"], System) or not isinstance(
        model["topology"], Topology
    ):
        raise TypeError("Missing OpenMM model.")
    report = model["report"]
    mapping = report["atom_map"]
    return dict(
        coordinates_nm_sha256=_coordinates(
            model["coordinates"], model["system"].getNumParticles()
        ),
        atom_map_sha256=map_sha256(mapping),
        immediate_map_sha256=json_sha256(
            dict(
                mapping=mapping,
                particle_order=report["particle_order"],
                omitted_atom_indices=report["omitted_atom_indices"],
                n_mapped_bonds=report["n_mapped_bonds"],
            )
        ),
        topology_sha256=_topology(model["topology"]),
        system_sha256=system_sha256(model["system"]),
        recipe_sha256=_recipe(report),
    )


def _finish(report, status, reason=None):
    report.update(status=status, reason=reason)
    return report


def compare_parameterization(molecular_system, prepared_model):
    """Check the export alone when the immediate prepared carrier is unavailable."""
    export_only = molecular_system is None
    report = dict(
        schema="molsysmt.openmm_parameterization_verification@1",
        structure_index=None,
        chemical_state_index=None,
        expected=None,
        observed=None,
        changed_fields=[],
        stored_parameters=None,
    )
    metadata = prepared_model.get("report")
    if not isinstance(metadata, dict):
        return _finish(report, "unevaluated", "missing_report")
    for field in ("structure_index", "chemical_state_index"):
        if type(metadata.get(field)) is int and metadata[field] >= 0:
            report[field] = metadata[field]
    identity = metadata.get("identity")
    if identity is None:
        return _finish(report, "unevaluated", "missing_identity")
    if (
        not isinstance(identity, dict)
        or type(identity.get("schema")) is not str
        or identity["schema"] != SCHEMA
        or any(
            type(identity.get(k)) is not str
            or fullmatch("[0-9a-f]{64}", identity[k]) is None
            for k in DIGESTS
        )
    ):
        return _finish(report, "unevaluated", "invalid_identity")
    report["expected"] = {k: identity[k] for k in DIGESTS}
    try:
        if export_only and (
            report["structure_index"] is None
            or report["chemical_state_index"] is None
            or report["chemical_state_index"]
            != prepared_model["topology"]._molsysmt_chemical_state_index
        ):
            return _finish(report, "unevaluated", "invalid_export_scope")
        observed = (
            export_fingerprint(prepared_model)
            if export_only
            else fingerprint(molecular_system, prepared_model)
        )
        # A precursor cannot establish the prepared carrier's original values.
        stored = metadata.get("stored_parameters_sha256")
        if (
            not export_only
            and type(stored) is str
            and fullmatch("[0-9a-f]{64}", stored)
        ):
            current = stored_parameters_sha256(molecular_system)
            report["stored_parameters"] = dict(
                construction_sha256=stored,
                current_sha256=current,
                changed=stored != current,
            )
    except (
        ArgumentError,
        StructuralInconsistencyError,
        IndexError,
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        OverflowError,
    ):
        return _finish(report, "unevaluated", "invalid_source_or_model")
    report["observed"] = observed
    fields = EXPORT_DIGESTS if export_only else DIGESTS
    changed = [k for k in fields if identity[k] != observed[k]]
    report["changed_fields"] = changed
    if changed:
        return _finish(
            report, "mismatch", "changed_" + changed[0].removesuffix("_sha256")
        )
    if export_only:
        return _finish(report, "partial", "prepared_source_unavailable")
    return _finish(report, "verified")
