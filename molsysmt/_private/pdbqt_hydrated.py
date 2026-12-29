"""Project a resident AutoDock ligand onto its physical ATOM/HETATM rows."""

from hashlib import sha256
from pathlib import Path

import numpy as np

from molsysmt._private.pdbqt import PREFIX, fail, parse
from molsysmt._private.pdbqt_adapter import as_text, selected_payload
from molsysmt._private.pdbqt_document import model_spans
from molsysmt._private.variables import is_all
from molsysmt._recorda import record_execution, record_selection


def _split_model(body):
    from molsysmt import pyunitwizard as puw

    sites = []
    record = parse(body, generated_sites=sites)
    if not sites:
        fail("Each hydrated PDBQT model must contain at least one declared W site.")
    values = np.asarray([site.pop("coordinates_angstrom") for site in sites])
    xyz = puw.get_value(puw.quantity(values, "angstrom"), to_unit="nm")
    for site, coordinates in zip(sites, xyz, strict=True):
        site["coordinates_nm"] = coordinates.tolist()
    omitted = {site.pop("line_index") for site in sites}
    physical = "".join(
        line
        for i, line in enumerate(body.splitlines(keepends=True))
        if i not in omitted
    )
    return physical, [atom["serial"] for atom in record["atoms"]], sites


def _row_map(atom_serials, sites):
    generated = {site["input_row_index"]: site["serial"] for site in sites}
    atoms = iter(atom_serials)
    rows = [
        generated[i] if i in generated else next(atoms)
        for i in range(len(atom_serials) + len(generated))
    ]
    by_serial = {serial: i for i, serial in enumerate(rows)}
    by_atom = {serial: i for i, serial in enumerate(atom_serials)}
    return dict(
        input_row_serials=rows,
        physical_atom_serials=atom_serials,
        physical_atom_index_to_input_row=[by_serial[s] for s in atom_serials],
        input_row_to_physical_atom_index=[by_atom.get(s) for s in rows],
    )


def read_hydrated_poses(item, structures, *, text):
    """Validate each raw model, then reuse ordinary PDBQT validation and selection."""
    try:
        payload = (
            item[len(PREFIX) :] if text else Path(item).read_bytes().decode("utf-8")
        )
        source_hash = sha256(payload.encode("utf-8")).hexdigest()
    except UnicodeError:
        fail("Hydrated PDBQT requires a UTF-8 payload.")

    parts, poses = [], []
    previous = 0
    for index, (label, start, stop, _) in enumerate(model_spans(payload)):
        physical, serials, sites = _split_model(payload[start:stop])
        signature = [
            (
                s["input_row_index"],
                s["serial"],
                s["atom_name"],
                s["fragment_index"],
                s["branch_serials"],
            )
            for s in sites
        ]
        if not poses:
            baseline = signature
            row_map = _row_map(serials, sites)
        elif signature != baseline:
            fail("PDBQT MODEL generated W site identity, row order or branch changed.")
        parts.extend((payload[previous:start], physical))
        previous = stop
        poses.append(dict(input_structure_index=index, model_id=label, sites=sites))
    if not poses:
        fail("Hydrated PDBQT requires at least one ligand.")
    parts.append(payload[previous:])
    # Check every physical model, including those outside the requested axis.
    # Use the existing serialization rules for MODEL labels and nonempty subsets.
    selected = selected_payload(as_text("".join(parts)), "all", structures, text=True)
    order = (
        list(range(len(poses)))
        if structures is None or is_all(structures)
        else np.atleast_1d(structures).tolist()
    )
    chosen = [dict(poses[i], output_structure_index=j) for j, i in enumerate(order)]
    report = dict(
        schema_version="molsysmt.pdbqt_hydrated_poses@1",
        source_sha256=source_hash,
        physical_sha256=sha256(selected.encode("utf-8")).hexdigest(),
        n_input_structures=len(poses),
        coordinate_unit="nm",
        poses=chosen,
        **row_map,
    )
    record_selection("input_structure_indices", indices=order)
    record_execution(
        "hydrated_pdbqt",
        schema_version=report["schema_version"],
        source_sha256=source_hash,
        physical_sha256=report["physical_sha256"],
        input_form="string:pdbqt_text" if text else "file:pdbqt",
        n_input_structures=len(poses),
        n_output_structures=len(order),
        n_physical_atoms=len(serials),
        n_sites_per_structure=len(sites),
        coordinate_unit="nm",
        site_type="W",
        serials_preserved=True,
    )
    return dict(physical_pdbqt_text=as_text(selected), report=report)
