"""Select a detached ParmEd inventory before serializing a structural file."""

import numpy as np

from molsysmt._private.resident_inventory import retained_atoms
from molsysmt._private.smonitor import ArgumentError, NotCompatibleConversionError
from molsysmt._private.variables import is_all

from ._chemical_state import _engine_omission
from ._mechanical import assigned_partial_charge


def incompatible(target, field, reason):
    raise NotCompatibleConversionError(
        "parmed.Structure", target, {field}, caller="molsysmt.convert", message=reason
    )


def select_for_file(item, atom_indices, structure_indices, path, target, caller):
    """Use the provider's topology order and the requested coordinate order."""
    from itertools import zip_longest
    from pathlib import Path

    from molsysmt.basic._index_validation import validate_structure_indices

    from .extract import _select_structures, extract
    from .get_structural_attributes import get_n_structures_from_system

    suffix = "." + target.removeprefix("file:")
    if path is None or Path(path).suffix.lower() != suffix:
        raise ArgumentError(
            "output_filename",
            caller=caller,
            message=f"Supply a new {suffix} file path.",
        )
    atoms = retained_atoms(item, atom_indices, caller, provider="parmed")
    if not item.atoms or (not is_all(atoms) and not atoms):
        incompatible(target, "atom_index", "Select at least one atom for file export.")

    if target != "file:psf" and item.coordinates is None:
        incompatible(target, "coordinates", "The selected file requires coordinates.")
    # ParmEd rebuilds atoms from groups during copying. Check the source
    # order before that can change positional selections and bond endpoints.
    grouped = (atom for group in item.residues for atom in group)
    if any(atom is not peer for atom, peer in zip_longest(item.atoms, grouped)):
        incompatible(
            target,
            "group_index",
            "File export requires atoms contiguous in group order.",
        )
    try:
        selected = extract(
            item, atom_indices=atoms, copy_if_all=True, skip_digestion=True
        )
    except IndexError as error:
        raise NotCompatibleConversionError(
            "parmed.Structure",
            target,
            {"particle_parameters"},
            caller=caller,
            message="ParmEd could not copy the indexed graph. Check that each interaction type is registered in its source type list.",
        ) from error
    rows = validate_structure_indices(
        selected,
        structure_indices,
        caller,
        count_getter=lambda _: get_n_structures_from_system(
            selected, skip_digestion=True
        ),
    )
    if target == "file:mol2" and is_all(rows):
        rows = [0]
    if not is_all(rows) and (
        rows is None or not len(rows) or (target == "file:mol2" and len(rows) != 1)
    ):
        raise ArgumentError(
            "structure_indices",
            caller=caller,
            message="Select one structure for MOL2 or a nonempty structure axis.",
        )
    if target != "file:psf":
        _select_structures(selected, rows)
        boxes = selected.get_box("all")
        if not np.isfinite(selected.get_coordinates("all")).all() or (
            boxes is not None and not np.isfinite(boxes).all()
        ):
            incompatible(
                target, "coordinates", "Coordinates and cell values must be finite."
            )
    if target in {"file:psf", "file:mol2"}:
        charges = [assigned_partial_charge(a) for a in selected.atoms]
        if target == "file:psf" or any(q is not None for q in charges):
            if any(q is None or not np.isfinite(q) for q in charges):
                incompatible(
                    target,
                    "partial_charge",
                    "Supply a finite partial charge for every retained atom. Missing charges cannot be filled with zero.",
                )
        if any(_engine_omission(b) for b in selected.bonds):
            incompatible(
                target,
                "bond_type",
                "This writer cannot encode a noncovalent or dative link as a covalent bond.",
            )
    return selected, atoms, rows
