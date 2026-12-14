"""Verify the two original axes before projecting generated hydrogen positions."""

import json
from hashlib import sha256

import numpy as np
import pandas as pd

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import StructuralInconsistencyError

_CALLER = "molsysmt.build.apply_hydrogen_addition"


def _fail(reason):
    raise StructuralInconsistencyError(reason=reason, caller=_CALLER)


def _positions(coordinates, n):
    if coordinates is None or not puw.check(coordinates, dimensionality={"[L]": 1}):
        _fail("The full coordinate axis requires a length quantity.")
    values = np.asarray(puw.get_value(coordinates, to_unit="nm"), dtype="<f8")
    if values.shape != (1, n, 3) or not np.isfinite(values).all():
        _fail(f"Expected one structure with finite coordinates for all {n} atoms.")
    return values


def _identity(system):
    from molsysmt._private.protonation_preparation import _context, _signature
    from molsysmt.native import MolSys
    from molsysmt.native._atom_molecules import resolve

    if (
        not isinstance(system, MolSys)
        or system.topology is None
        or system.chemical_states is None
        or system.chemical_states.n_chemical_states != 1
        or system.structures is None
        or system.structures.n_structures != 1
    ):
        _fail(
            "Projection requires native MolSys objects with one structure and one chemical state."
        )
    digest = sha256(_signature(_context(system)).encode())
    digest.update(resolve(system.topology).tobytes())
    digest.update(
        _positions(system.structures.coordinates, system.get_n_atoms()).tobytes()
    )
    return digest.hexdigest()


def _serializable(value):
    if isinstance(value, (np.ndarray, np.generic)):
        return value.tolist()
    if value is pd.NA:
        return None
    raise TypeError("Unsupported value in the reported hydrogen correspondence.")


def projection_evidence(source, output, report):
    """Bind unchanged poses and chemistry to an in-memory addition report."""
    fields = {k: v for k, v in report.items() if k != "projection_evidence"}
    try:
        data = json.dumps(
            fields, sort_keys=True, allow_nan=False, default=_serializable
        )
    except (TypeError, ValueError):
        _fail("Cannot verify the hydrogen-addition report fields.")
    return dict(
        source_sha256=_identity(source),
        addition_sha256=_identity(output),
        report_sha256=sha256(data.encode()).hexdigest(),
    )


def _verified_axes(source, addition):
    from molsysmt.element.atom import compose_atom_maps

    output, report = addition["molecular_system"], addition["report"]
    if report.get("schema") != "molsysmt.ph_hydrogen_addition@1" or not isinstance(
        report.get("projection_evidence"), dict
    ):
        _fail(
            "Regenerate a verified OpenMM pH addition with return_report=True before projection."
        )
    expected = projection_evidence(source, output, report)
    for key, digest in expected.items():
        if report["projection_evidence"].get(key) != digest:
            _fail(
                f"Hydrogen-addition identity mismatch ({key}). Keep the source and addition unchanged and pass updated coordinates separately."
            )

    mapping = compose_atom_maps([report["atom_map"]])
    retained = mapping["source_to_output_atom_indices"]
    inverse = mapping["output_to_source_atom_indices"]
    generated = np.flatnonzero(inverse < 0)
    if (
        len(retained) != source.get_n_atoms()
        or len(inverse) != output.get_n_atoms()
        or np.any(retained < 0)
        or not np.array_equal(generated, report["generated_output_atom_indices"])
    ):
        _fail(
            "The map must retain every source atom exactly once and identify every generated atom."
        )
    parents = np.asarray(report["generated_parent_source_atom_indices"], dtype=np.int64)
    if (
        parents.shape != generated.shape
        or np.any(parents < 0)
        or np.any(parents >= len(retained))
        or not np.array_equal(
            retained[parents], report["generated_parent_output_atom_indices"]
        )
        or not np.array_equal(
            np.column_stack((parents, generated)),
            report["atom_map"]["parent_atom_pairs"],
        )
    ):
        _fail("Parent positions disagree between the source and addition axes.")

    # The engine may renumber IDs. Check each side against its own labels.
    for system, key in [(source, "source_atom_ids"), (output, "output_atom_ids")]:
        if not np.array_equal(
            mapping[key], system.topology.atoms["atom_id"].to_numpy()
        ):
            _fail("Atom labels disagree with the declared axis.")
    original = _positions(source.structures.coordinates, len(retained))
    placement = _positions(output.structures.coordinates, len(inverse))
    if not np.array_equal(original, placement[:, retained]):
        _fail("The addition must retain all original coordinates.")

    atoms = output.topology.atoms
    for key in ("atom_name", "atom_type", "group_index", "chain_index"):
        if not np.array_equal(
            atoms[key].to_numpy()[retained], source.topology.atoms[key].to_numpy()
        ):
            _fail(f"Retained {key} values disagree with the source.")
    neighbors = {i: [] for i in generated}
    existing = set()
    names = atoms["atom_name"].to_numpy()
    elements = atoms["atom_type"].to_numpy()
    for bond in output.chemical_states._states[0].bonds.itertuples(index=False):
        for i, j in (
            (bond.atom1_index, bond.atom2_index),
            (bond.atom2_index, bond.atom1_index),
        ):
            if i in neighbors:
                neighbors[i].append(j)
            elif elements[i] == "H":
                existing.add((j, names[i]))
    groups = atoms["group_index"].to_numpy()
    for child, parent in zip(generated, retained[parents], strict=True):
        if (
            elements[child] != "H"
            or elements[parent] == "H"
            or neighbors[child] != [parent]
            or groups[child] != groups[parent]
            or not isinstance(names[child], str)
            or not names[child].strip()
            or (parent, names[child]) in existing
        ):
            _fail(
                "Each new hydrogen needs a distinct name at one retained heavy parent in the same group."
            )
        existing.add((parent, names[child]))
    return retained, generated, parents, placement


def _axis_map(before, after, inverse):
    forward = np.full(before.get_n_atoms(), -1, dtype=np.int64)
    kept = np.flatnonzero(inverse >= 0)
    forward[inverse[kept]] = kept
    return dict(
        schema="molsysmt.atom_map@1",
        n_source_atoms=len(forward),
        n_output_atoms=len(inverse),
        source_to_output_atom_indices=forward,
        output_to_source_atom_indices=inverse,
        source_atom_ids=before.topology.atoms["atom_id"].tolist(),
        output_atom_ids=after.topology.atoms["atom_id"].tolist(),
    )


def project(source, addition, parent_selection, coordinates, attribute_policy, syntax):
    from copy import deepcopy

    from molsysmt import __version__
    from molsysmt._private.preparation_history import append_report
    from molsysmt.basic import select
    from molsysmt.basic._index_validation import validate_element_indices
    from molsysmt.build import add_terminal_atoms

    retained, generated, parents, placement = _verified_axes(source, addition)
    engine = addition["molecular_system"]
    original_report = addition["report"]
    positions = (
        placement
        if coordinates is None
        else _positions(coordinates, engine.get_n_atoms())
    )
    selection = select(source, selection=parent_selection, syntax=syntax)
    selected = np.unique(
        validate_element_indices(
            source,
            selection,
            "atom",
            "parent_selection",
            _CALLER,
            count_getter=lambda _: source.get_n_atoms(),
        )
    ).astype(np.int64)
    keep = np.isin(parents, selected)
    attached = generated[keep]
    chosen = parents[keep]
    attributes = source.chemical_states._states[0].atom_attributes
    for key in ("n_implicit_hydrogens", "n_explicit_hydrogens"):
        if key in attributes and attributes[key].iloc[chosen].fillna(0).ne(0).any():
            _fail(
                "Selected parents with virtual hydrogen counts require fixed-state materialization first."
            )
    names = engine.topology.atoms["atom_name"].to_numpy()
    descriptors = [
        dict(parent_atom_index=int(parent), atom_type="H", atom_name=names[child])
        for parent, child in zip(chosen, attached, strict=True)
    ]
    attached_xyz = positions[:, attached, :]
    result = add_terminal_atoms(
        source,
        descriptors,
        puw.quantity(attached_xyz, "nm"),
        attribute_policy=attribute_policy,
    )
    output, terminal = result["molecular_system"], result["report"]
    n = source.get_n_atoms()
    atom_map = _axis_map(
        source,
        output,
        np.concatenate(
            (np.arange(n, dtype=np.int64), np.full(len(attached), -1, dtype=np.int64))
        ),
    )
    atom_map["parent_atom_pairs"] = terminal["parent_atom_pairs"]
    atom_map["generated_atom_ids"] = terminal["generated_atom_ids"]
    addition_map = _axis_map(engine, output, np.concatenate((retained, attached)))
    report = dict(
        schema="molsysmt.hydrogen_projection@1",
        method="verified_terminal_attachment",
        status=terminal["status"],
        atom_map=atom_map,
        addition_atom_map=addition_map,
        selected_parent_source_atom_indices=selected,
        attached_addition_atom_indices=attached,
        skipped_addition_atom_indices=generated[~keep],
        generated_parent_source_atom_indices=parents.copy(),
        generated_addition_atom_indices=generated.copy(),
        attached_output_atom_indices=addition_map["source_to_output_atom_indices"][
            attached
        ],
        coordinate_evidence="placement" if coordinates is None else "supplied",
        attached_coordinates_nm_sha256=sha256(attached_xyz.tobytes()).hexdigest(),
        parameters=dict(attribute_policy=deepcopy(attribute_policy)),
        addition_evidence=deepcopy(original_report["projection_evidence"]),
        placement_policy=deepcopy(original_report["placement_policy"]),
        addition_parameters=deepcopy(original_report["parameters"]),
        selected_group_variants=tuple(original_report["selected_group_variants"]),
        structural_attributes=terminal["structural_attributes"],
        dropped_attributes=terminal["dropped_attributes"],
        invalidated_interactions=terminal["invalidated_interactions"],
        chemical_scope="hydrogen_attachments_only",
        software=dict(
            molsysmt=__version__, openmm=original_report["software"]["openmm"]
        ),
    )
    append_report(output.chemical_states._states[0], report, 0)
    return output, report
