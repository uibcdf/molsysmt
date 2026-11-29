"""Typed scalar columns aligned to a native structure axis."""

import json
from dataclasses import dataclass, replace

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._private.variables import is_all

_CALLER = "molsysmt.native.Structures"
_MISSING, _CURRENT, _HISTORICAL = 0, 1, 2


def column_name(name, caller=None):
    if isinstance(name, str) and name.strip() and "\x00" not in name:
        return name
    raise ArgumentError("name", value=name, caller=caller or _CALLER)


def source_record(source, caller=None):
    """Capture JSON-compatible provenance without retaining caller-owned objects."""
    try:
        if source is None or isinstance(source, dict):
            record = json.dumps(source, allow_nan=False, sort_keys=True)
            if json.loads(record) == source:
                return record
    except (TypeError, ValueError):
        pass
    raise ArgumentError(
        "source",
        caller=caller or _CALLER,
        message="Provide a JSON-compatible dictionary.",
    )


def column_dtype(dtype):
    """Accept portable scalar data types, including fixed-width Unicode."""
    return dtype.kind == "U" or dtype.kind in "biuf" and dtype.itemsize <= 8


def column_positions(structure_indices, n_structures):
    if is_all(structure_indices):
        return np.arange(n_structures, dtype=np.int64)
    indices = np.asarray(structure_indices)
    if indices.ndim == 0:
        indices = indices.reshape(1)
    if indices.ndim == 1 and not len(indices):
        return np.empty(0, dtype=np.int64)
    if indices.ndim != 1 or indices.dtype.kind not in "iu":
        raise ArgumentError("structure_indices", caller=_CALLER)
    if np.any(indices < 0) or np.any(indices >= n_structures):
        raise IndexError(
            "structure_indices contains an index outside the structure axis."
        )
    return indices.astype(np.int64)


@dataclass(frozen=True)
class _StructureColumn:
    values: np.ndarray
    status: np.ndarray
    unit: str | None
    source: str
    depends_on_geometry: bool

    def __post_init__(self):
        self.values.setflags(write=False)
        self.status.setflags(write=False)

    def __deepcopy__(self, memo):
        return self

    def take(self, indices):
        return replace(self, values=self.values[indices], status=self.status[indices])

    def historical(self, indices):
        if not self.depends_on_geometry or not np.any(self.status[indices] == _CURRENT):
            return self
        status = self.status.copy()
        status[indices] = np.where(
            status[indices] == _CURRENT, _HISTORICAL, status[indices]
        )
        return replace(self, status=status)

    def report(self, indices, *, rows=None):
        values = self.values.copy() if rows is None else self.values[rows]
        status = self.status if rows is None else self.status[rows]
        return {
            "structure_indices": indices,
            "values": values if self.unit is None else puw.quantity(values, self.unit),
            "covered": status != _MISSING,
            "current": status == _CURRENT,
            "unit": self.unit,
            "source": json.loads(self.source),
            "depends_on_geometry": self.depends_on_geometry,
        }


def new_column(values, indices, n_structures, source, depends_on_geometry):
    unit = None
    if puw.is_quantity(values):
        unit = puw.get_unit(values, to_form="string")
        values = puw.get_value(values)
    try:
        array = np.asarray(values)
    except (TypeError, ValueError) as error:
        raise ArgumentError("values", caller=_CALLER) from error
    if array.ndim == 0:
        array = array.reshape(1)
    if (
        array.ndim != 1
        or not column_dtype(array.dtype)
        or (unit is not None and array.dtype.kind not in "iuf")
        or (array.dtype.kind == "U" and any("\x00" in value for value in array))
    ):
        raise ArgumentError(
            "values", caller=_CALLER, message="Provide a one-dimensional scalar column."
        )
    if len(array) != len(indices):
        raise ArgumentError(
            "values",
            caller=_CALLER,
            message="Provide one value per selected structure.",
        )
    if len(np.unique(indices)) != len(indices):
        raise ArgumentError(
            "structure_indices",
            caller=_CALLER,
            message="Column writes require distinct indices.",
        )
    status = np.zeros(n_structures, dtype=np.uint8)
    status[indices] = _CURRENT
    stored = np.zeros(n_structures, dtype=array.dtype)
    stored[indices] = array
    return _StructureColumn(
        stored, status, unit, source_record(source), bool(depends_on_geometry)
    )


def validate_column_lengths(columns, n_structures):
    for name, column in columns.items():
        if len(column.values) != n_structures:
            raise StructuralInconsistencyError(
                reason=f"Structural column {name!r} must share the structure axis.",
                caller=_CALLER,
            )


def mark_historical(columns, structure_indices="all"):
    indices = slice(None) if is_all(structure_indices) else structure_indices
    return {name: column.historical(indices) for name, column in columns.items()}


def append_columns(left, right, n_left, n_right):
    """Append aligned rows with explicit uncovered values for one-sided columns."""
    validate_column_lengths(left, n_left)
    validate_column_lengths(right, n_right)
    columns = {}
    for name in dict.fromkeys((*left, *right)):
        first, last = left.get(name), right.get(name)
        column = first if first is not None else last
        if (
            first is not None
            and last is not None
            and (
                first.unit != last.unit
                or first.source != last.source
                or first.depends_on_geometry != last.depends_on_geometry
                or (
                    first.values.dtype != last.values.dtype
                    and not first.values.dtype.kind == last.values.dtype.kind == "U"
                )
            )
        ):
            raise StructuralInconsistencyError(
                reason=f"Appending structures requires compatible declarations for column {name!r}.",
                caller=_CALLER,
            )
        values = np.concatenate(
            [
                entry.values
                if entry is not None
                else np.zeros(count, dtype=column.values.dtype)
                for entry, count in ((first, n_left), (last, n_right))
            ]
        )
        status = np.concatenate(
            [
                entry.status if entry is not None else np.zeros(count, dtype=np.uint8)
                for entry, count in ((first, n_left), (last, n_right))
            ]
        )
        columns[name] = replace(column, values=values, status=status)
    return columns
