"""Read selected ViewerJSON rows without rebuilding the molecular graph."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import FormatError
from molsysmt._private.variables import is_all
from molsysmt.pbc import get_box_from_lengths_and_angles

from .get_topological_attributes import _atom_count, _structures_list

form = "molsysmt.ViewerJSON"


def _box_dict_to_array(box_dict):
    """Convert box dictionary to 3x3 numpy array."""
    if box_dict is None:
        return None
    if not isinstance(box_dict, dict):
        raise FormatError(
            reason="ViewerJSON box must contain three vectors or lengths and angles."
        )
    if all(key in box_dict for key in ("v0", "v1", "v2")):
        return np.array([box_dict["v0"], box_dict["v1"], box_dict["v2"]], dtype=float)
    if all(
        key in box_dict
        for key in (
            "length_v0",
            "length_v1",
            "length_v2",
            "angle_v1_v2",
            "angle_v0_v2",
            "angle_v0_v1",
        )
    ):
        lengths = puw.quantity(
            np.array(
                [box_dict["length_v0"], box_dict["length_v1"], box_dict["length_v2"]],
                dtype=float,
            ),
            "nanometer",
        )
        angles = puw.quantity(
            np.array(
                [
                    box_dict["angle_v1_v2"],
                    box_dict["angle_v0_v2"],
                    box_dict["angle_v0_v1"],
                ],
                dtype=float,
            ),
            "radian",
        )
        box = get_box_from_lengths_and_angles(lengths, angles)
        return np.asarray(puw.get_value(box, to_unit="nanometer"))[0]
    raise FormatError(reason="Incomplete ViewerJSON box specification.")


def _read_field(rows, field, n_atoms):
    if not rows:
        return None
    if not all(isinstance(row, dict) for row in rows):
        raise FormatError(reason="ViewerJSON structures must be dictionaries.")
    values = [row.get(field) for row in rows]
    if field != "coordinates" and all(value is None for value in values):
        return None
    if any(value is None for value in values):
        raise FormatError(
            reason=f"ViewerJSON {field} must cover all selected structures."
        )
    try:
        if field == "box":
            values = [_box_dict_to_array(value) for value in values]
        data = np.asarray(values, dtype=float)
    except (ValueError, TypeError) as error:
        raise FormatError(reason=f"Invalid ViewerJSON {field} data.") from error
    if field == "coordinates" and n_atoms == 0 and data.shape == (len(rows), 0):
        data = data.reshape(len(rows), 0, 3)
    shape = {"coordinates": (n_atoms, 3), "box": (3, 3), "time": ()}[field]
    if data.shape != (len(rows), *shape):
        raise FormatError(
            reason=f"ViewerJSON {field} requires shape {shape} per structure."
        )
    return puw.quantity(data, "picosecond" if field == "time" else "nanometer")


def _collect_coordinates(rows, n_atoms):
    return tuple(
        _read_field(rows, key, n_atoms) for key in ("coordinates", "time", "box")
    )


def _indices(item, structure_indices):
    from molsysmt.basic._index_validation import validate_structure_indices

    count = len(_structures_list(item))
    positions = validate_structure_indices(
        item, structure_indices, form, count_getter=lambda _: count
    )
    return list(range(count)) if is_all(positions) else list(positions)


def _selected(item, structure_indices, field):
    source = _structures_list(item)
    rows = [source[i] for i in _indices(item, structure_indices)]
    count = _atom_count(item)
    if (
        not rows
        and source
        and any(isinstance(row, dict) and row.get(field) is not None for row in source)
    ):
        shape = {"coordinates": (0, count, 3), "box": (0, 3, 3), "time": (0,)}[field]
        return puw.quantity(np.empty(shape), "ps" if field == "time" else "nm")
    return _read_field(rows, field, count)


@arg_digest(form=form)
def get_structure_index_from_system(
    item, structure_indices="all", skip_digestion=False
):
    """Getting the selected zero-based structure positions.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Structure positions in output order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list of int
        Requested positions including repetitions.

    .. versionadded:: 1.0.0
    """
    return _indices(item, structure_indices)


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """Counting selected structures including repeats.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Structure positions in output order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Number of selected structures.

    .. versionadded:: 1.0.0
    """
    return len(_indices(item, structure_indices))


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """Reading stored box vectors in nanometers.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Structure positions in output order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Stored values with a leading structure axis, or None when absent.

    .. versionadded:: 1.0.0
    """
    return _selected(item, structure_indices, "box")


@arg_digest(form=form)
def get_time_from_system(item, structure_indices="all", skip_digestion=False):
    """Reading stored sampling times in picoseconds.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Structure positions in output order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Stored values with a leading structure axis, or None when absent.

    .. versionadded:: 1.0.0
    """
    return _selected(item, structure_indices, "time")


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """Reading coordinates of all atoms in nanometers.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Structure positions in output order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Stored values with a leading structure axis, or None when absent.

    .. versionadded:: 1.0.0
    """
    return _selected(item, structure_indices, "coordinates")


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """Reading coordinates of selected atoms in nanometers.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Zero-based atom positions in output order.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Structure positions in output order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Stored values with a leading structure axis, or None when absent.

    .. versionadded:: 1.0.0
    """
    from molsysmt.basic._index_validation import validate_element_indices

    indices = validate_element_indices(
        item, indices, "atom", "indices", form, count_getter=lambda _: _atom_count(item)
    )
    coordinates = _selected(item, structure_indices, "coordinates")
    if coordinates is None or is_all(indices):
        return coordinates
    return coordinates[:, indices, :]


__all__ = [name for name in globals() if name.startswith("get_") and "_from_" in name]
