"""Describe the exact input pairs and native rigid transformations used in a fit."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all
from molsysmt._recorda import captures_outputs, record_execution

_CALLER = "molsysmt.structure.least_rmsd_fit"


def atom_axis(source, selection, structures, syntax):
    from molsysmt.basic import select
    from molsysmt.basic._index_validation import normalize_mask

    if isinstance(selection, str):
        selection = select(
            source, selection=selection, structure_indices=structures, syntax=syntax
        )
    values = normalize_mask(source, selection, "atom", _CALLER)
    if values is None:
        raise ArgumentError("selection", caller=_CALLER)
    return list(map(int, values))


def start_report(system, structures, reference_index, moving):
    from molsysmt.basic import get
    from molsysmt.basic._index_validation import validate_structure_indices

    if is_all(structures):
        structures = range(get(system, n_structures=True))
    axes = list(map(int, validate_structure_indices(system, structures, _CALLER)))
    if not axes:
        raise ArgumentError(
            "structure_indices",
            caller=_CALLER,
            message="A reported fit requires at least one structure.",
        )
    return dict(
        schema="molsysmt.rigid_fit@1",
        status="ok",
        reason=None,
        basis="explicit",
        alignment=None,
        atom_correspondence=[],
        group_correspondence=[],
        moving_atom_indices=moving,
        structure_indices=axes,
        reference_structure_index=int(reference_index),
        length_unit="nm",
        convention="(X - rotation_center) @ rotation.T + rotation_center + translation",
        transforms=[],
    )


def pair_groups(system, reference, atoms, other):
    """Expose group pairs when both explicit axes have group assignments."""
    from molsysmt.basic import get, has_attribute

    if not all(has_attribute(item, "group_index") for item in (system, reference)):
        return []
    left = get(system, element="atom", selection=atoms, group_index=True)
    right = get(reference, element="atom", selection=other, group_index=True)
    if left is None or right is None:
        return []
    from pandas import isna

    return [
        list(pair)
        for pair in dict.fromkeys(
            (int(a), int(b))
            for a, b in zip(left, right, strict=True)
            if not isna(a) and not isna(b)
        )
    ]


def transformations(report, fit, ref, unit, centers, rotations, translations):
    scale = float(puw.get_value(puw.quantity(1.0, unit), to_unit="nm"))
    for i, index in enumerate(report["structure_indices"]):
        matrix = rotations[i, 0]
        center = centers[i, 0]
        shift = translations[i, 0]
        if not (
            np.isfinite(matrix).all()
            and np.allclose(matrix @ matrix.T, np.eye(3), atol=1e-10, rtol=0)
            and np.isclose(np.linalg.det(matrix), 1.0, atol=1e-10, rtol=0)
        ):
            raise ValueError("The fit backend returned an invalid proper rotation.")
        residual = (fit[i] - center) @ matrix.T + center + shift - ref[0]
        rmsd = float(np.sqrt(np.mean(np.sum(residual**2, axis=1))) * scale)
        report["transforms"].append(
            dict(
                structure_index=index,
                reference_structure_index=report["reference_structure_index"],
                rotation=matrix.tolist(),
                rotation_center=(center * scale).tolist(),
                translation=(shift * scale).tolist(),
                rmsd=rmsd,
                length_unit="nm",
            )
        )


def record_fit(report):
    if not captures_outputs():
        return
    evidence = {
        k: report[k]
        for k in (
            "status",
            "reason",
            "basis",
            "length_unit",
            "convention",
            "reference_structure_index",
        )
    }
    for name, limit in (
        ("moving_atom_indices", 256),
        ("structure_indices", 256),
        ("atom_correspondence", 128),
        ("group_correspondence", 128),
        ("transforms", 16),
    ):
        values = report[name]
        evidence[name] = (
            values
            if len(values) <= limit
            else dict(status="omitted_by_size", count=len(values))
        )
    if report["alignment"] is not None:
        evidence["alignment"] = {
            key: report["alignment"][key]
            for key in (
                "status",
                "stop_reason",
                "examined_alignments",
                "optimal_alignment_count",
                "max_alignments",
                "max_alignment_cells",
                "software",
            )
        }
    record_execution("rigid_fit", **evidence)


def rejected(report, reason):
    report.update(status="rejected", reason=reason, transforms=[])
    record_fit(report)
    return {"molecular_system": None, "report": report}
