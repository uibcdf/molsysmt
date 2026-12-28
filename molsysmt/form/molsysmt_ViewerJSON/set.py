"""Stage edits to resident graphics columns without rewriting other data."""

from copy import copy

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt.form._resident_edits import atom_labels, destinations, finite_values

from .get_structural_attributes import _read_field
from .get_topological_attributes import _atom_count, _structures_list

form = "molsysmt.ViewerJSON"


def edit_payload(item, function, args, kwargs):
    """Publish a whole call only after every replacement column is valid."""
    staged = copy(item)
    staged.data = item.data.copy()
    result = function(staged, *args, **kwargs)
    item.data.update(staged.data)
    return result


def _set_label(item, field, indices, value):
    count = _atom_count(item)
    assignments = atom_labels(indices, count, value, field)
    atoms = dict(item.data.get("atoms") or {})
    column = list(atoms.get(field) or [None] * count)
    for index, label in assignments:
        column[index] = label
    atoms[field] = column
    item.data["atoms"] = atoms


def _set_rows(item, field, structure_indices, value, indices="all"):
    from molsysmt.form.molsysmt_Structures.to_molsysmt_ViewerJSON import _box_vectors

    rows = list(_structures_list(item))
    chosen = destinations(structure_indices, len(rows), "structure_indices")
    n_atoms = _atom_count(item)
    atoms = destinations(indices, n_atoms, "indices")
    if not len(chosen) or (field == "coordinates" and not len(atoms)):
        return
    if field != "coordinates" and len(chosen) != len(rows):
        if any(row.get(field) is None for row in rows) or value is None:
            raise ArgumentError(
                field,
                caller="molsysmt.set",
                message="Create or clear time and box only on the complete structure axis.",
            )
    if field == "coordinates" or value is not None:
        shape = {"coordinates": (len(atoms), 3), "box": (3, 3), "time": ()}[field]
        unit = "ps" if field == "time" else "nm"
        data = finite_values(field, value, unit, (len(chosen), *shape), float)
    for offset, index in enumerate(chosen):
        row = dict(rows[index])
        if field == "coordinates":
            _read_field([row], field, n_atoms)
            coords = list(row["coordinates"])
            for atom, xyz in zip(atoms, data[offset].tolist(), strict=True):
                coords[atom] = xyz
            row[field] = coords
        elif value is None:
            row.pop(field, None)
        else:
            row[field] = (
                _box_vectors(data[offset]) if field == "box" else float(data[offset])
            )
        rows[index] = row
    key = next(
        (name for name in ("structures", "estructures", "frames") if name in item.data),
        "structures",
    )
    item.data[key] = rows


@arg_digest(form=form)
def set_atom_id_to_atom(item, indices="all", value=None, skip_digestion=False):
    """Setting string atom IDs without changing positional identity.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload to edit.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct zero-based atom positions in assignment order.
    value : str, int or list, default=None
        Text labels or integers to store as strings.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    _set_label(item, "atom_id", indices, value)


@arg_digest(form=form)
def set_atom_name_to_atom(item, indices="all", value=None, skip_digestion=False):
    """Setting atom names on distinct selected rows.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload to edit.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct zero-based atom positions in assignment order.
    value : str or list, default=None
        One text label or one per selected atom.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    _set_label(item, "atom_name", indices, value)


@arg_digest(form=form)
def set_coordinates_to_atom(
    item, indices="all", structure_indices="all", value=None, skip_digestion=False
):
    """Setting coordinates on the selected atom and structure axes.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload to edit.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct zero-based atom positions in assignment order.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct zero-based structure positions in assignment order.
    value : quantity, default=None
        Finite positions broadcastable to the selection, stored in nm.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    _set_rows(item, "coordinates", structure_indices, value, indices)


@arg_digest(form=form)
def set_coordinates_to_system(
    item, structure_indices="all", value=None, skip_digestion=False
):
    """Setting all positions in selected structures.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload to edit.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct zero-based structure positions in assignment order.
    value : quantity, default=None
        Finite positions for all atoms, stored in nm.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    _set_rows(item, "coordinates", structure_indices, value)


@arg_digest(form=form)
def set_time_to_system(item, structure_indices="all", value=None, skip_digestion=False):
    """Setting sampling times for selected structures.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload to edit.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct zero-based structure positions in assignment order.
    value : quantity, default=None
        Finite times in time units, stored in ps. None clears the full series.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    _set_rows(item, "time", structure_indices, value)


@arg_digest(form=form)
def set_box_to_system(item, structure_indices="all", value=None, skip_digestion=False):
    """Setting box vectors for selected structures.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload to edit.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct zero-based structure positions in assignment order.
    value : quantity, default=None
        Finite box vectors in length units, stored in nm. None clears all boxes.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    _set_rows(item, "box", structure_indices, value)


__all__ = [name for name in globals() if name.startswith("set_")]
