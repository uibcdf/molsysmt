import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt.native.viewer_json import ViewerJSON


def _box_vectors(box):
    """Return box vectors (nm) from a 3x3 matrix."""
    arr = np.asarray(box, dtype=float)
    if arr.ndim == 2:
        arr = arr[None, ...]
    v0, v1, v2 = arr[0]
    return {
        "v0": np.asarray(v0, dtype=float).tolist(),
        "v1": np.asarray(v1, dtype=float).tolist(),
        "v2": np.asarray(v2, dtype=float).tolist(),
    }


@arg_digest(form="molsysmt.Structures")
def to_molsysmt_ViewerJSON(
    item, skip_digestion=False, *, atom_indices="all", structure_indices="all"
):
    """
    Converting from molsysmt.Structures to molsysmt.ViewerJSON.


    Parameters
    ----------
    item : molsysmt.Structures
        Source of the graphics projection.
    atom_indices : int, list, tuple or numpy.ndarray, default='all'
        Zero-based atoms to include.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Structure positions in requested order, including repetitions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.ViewerJSON
        Resulting object in molsysmt.ViewerJSON form.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.variables import is_all
    from molsysmt.basic._index_validation import (
        validate_element_indices,
        validate_structure_indices,
    )
    from molsysmt.form._graphics import require_axes

    from .has_attribute import has_attribute

    require_axes(atom_indices, structure_indices)
    caller = "molsysmt.Structures.to_molsysmt_ViewerJSON"
    atoms = validate_element_indices(
        item,
        atom_indices,
        "atom",
        "atom_indices",
        caller,
        count_getter=lambda _: item.n_atoms,
    )
    rows = validate_structure_indices(
        item, structure_indices, caller, count_getter=lambda _: item.n_structures
    )
    viewer = ViewerJSON()
    data = viewer.data
    positions = range(item.n_atoms or 0) if is_all(atoms) else atoms
    data["atoms"]["atom_id"] = [str(index) for index in positions]
    if not has_attribute(item, "coordinates", skip_digestion=True):
        return viewer
    coords = item.get_coordinates(
        indices=atoms, structure_indices=rows, skip_digestion=True
    )
    times = item.get_time(structure_indices=rows, skip_digestion=True)
    boxes = item.get_box(structure_indices=rows, skip_digestion=True)

    structures = data["structures"]
    coords_values = puw.get_value(coords, to_unit="nm")
    time_values = None if times is None else puw.get_value(times, to_unit="ps")
    box_values = None if boxes is None else puw.get_value(boxes, to_unit="nm")
    for index, positions in enumerate(coords_values):
        structure = {"coordinates": np.asarray(positions, dtype=float).tolist()}
        if time_values is not None:
            structure["time"] = float(time_values[index])
        if box_values is not None:
            structure["box"] = _box_vectors(box_values[index])
        structures.append(structure)
    return viewer
