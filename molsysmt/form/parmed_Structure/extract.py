import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="parmed.Structure")
@dep_digest("parmed")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Extracting a subset of elements or structures from form parmed.Structure.


    Parameters
    ----------
    item : molecular system
        ParmEd structure to copy or subset without modifying the source.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include. Retained atoms keep source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include. Coordinates and available cells
        follow the supplied order; a shared cell applies to every selected structure.
    copy_if_all : bool, default=True
        Copy complete axes by default. False permits borrowing the original
        object when both selections are 'all'.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    parmed.Structure
        Selected ParmEd structure with aligned topology, coordinates and cells.


    .. versionadded:: 1.0.0
    """

    from .copy import copy

    complete = is_all(atom_indices) and is_all(structure_indices)
    if complete and not copy_if_all:
        return item
    tmp_item = copy(item, skip_digestion=True)
    _select_structures(tmp_item, structure_indices)
    _select_atoms(tmp_item, atom_indices)
    return tmp_item


def _select_atoms(tmp_item, atom_indices):
    """Retain atoms in source order on an already detached structure."""
    if not is_all(atom_indices):
        from molsysmt._private.atom_indices import (
            atom_indices_to_AmberMask,
            complementary_atom_indices,
        )

        removed_atom_indices = complementary_atom_indices(tmp_item, atom_indices)
        mask = atom_indices_to_AmberMask(tmp_item, removed_atom_indices)
        tmp_item.strip(mask)


def _select_structures(tmp_item, structure_indices):
    """Align the coordinates and cells on an already detached structure."""
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.basic._index_validation import validate_structure_indices

    if structure_indices is None:
        raise ArgumentError("structure_indices", caller=extract)
    if not is_all(structure_indices) and len(structure_indices) == 0:
        tmp_item.coordinates = None
        tmp_item.box = None
        return
    coordinates = tmp_item.get_coordinates("all") if tmp_item.atoms else None
    boxes = tmp_item.get_box("all")
    if (
        coordinates is not None
        and boxes is not None
        and len(boxes) not in (1, len(coordinates))
    ):
        raise ArgumentError(
            "structure_indices",
            caller=extract,
            message="ParmEd cells must be shared or have one row per coordinate structure.",
        )
    if is_all(structure_indices):
        return
    n = (
        len(coordinates)
        if coordinates is not None
        else (len(boxes) if boxes is not None else 0)
    )
    rows = validate_structure_indices(
        tmp_item, structure_indices, extract, count_getter=lambda _: n
    )
    if coordinates is not None:
        tmp_item.coordinates = coordinates[rows]
    if boxes is not None:
        if len(boxes) == 1:
            boxes = np.broadcast_to(boxes, (n, 6))
        tmp_item.box = boxes[rows]
