"""Encoding named scalar columns in the H5MSM Structures layer."""

import json

import h5py
import numpy as np

from molsysmt._private.argdigest.structure_columns import column_name
from molsysmt._private.hdf5_validation import numbered_group_count
from molsysmt._private.smonitor import ArgumentError
from molsysmt.native._structure_columns import (
    _HISTORICAL,
    _StructureColumn,
    column_dtype,
    source_record,
)

from .indexing import read_rows


def file_has_columns(filename):
    """Detect the optional extension without reading any payload."""
    with h5py.File(filename, "r") as file:
        return "structures/columns" in file


def write_columns(parent, columns, compression, block_size):
    group = parent.create_group("columns")
    group.attrs["n_columns"] = len(columns)
    options = {} if compression is None else {"compression": compression}
    for index, (name, column) in enumerate(columns.items()):
        entry = group.create_group(str(index))
        dtype = column.values.dtype
        entry.attrs.update(
            name=name,
            dtype=dtype.str,
            source=column.source,
            depends_on_geometry=column.depends_on_geometry,
        )
        if column.unit is not None:
            entry.attrs["unit"] = column.unit
        storage_dtype = (
            h5py.string_dtype("utf-8", length=dtype.itemsize)
            if dtype.kind == "U"
            else dtype
        )
        data = entry.create_dataset(
            "values", shape=column.values.shape, dtype=storage_dtype, **options
        )
        for start in range(0, len(column.values), block_size):
            values = column.values[start : start + block_size]
            if dtype.kind == "U":
                values = np.char.encode(values, "utf-8").astype(storage_dtype)
            data[start : start + len(values)] = values
        entry.create_dataset("status", data=column.status, **options)


def _entries(group, n_structures):
    if not isinstance(group, h5py.Group) or set(group.attrs) != {"n_columns"}:
        raise ValueError("Invalid named structure column group.")
    count = numbered_group_count(group, "n_columns", "structures.columns")
    if not count:
        raise ValueError("A Structures schema 2 layer must contain a named column.")
    entries = {}
    for index in range(count):
        entry = group[str(index)]
        if not isinstance(entry, h5py.Group) or set(entry) != {"values", "status"}:
            raise ValueError(
                "A named structure column requires values and status datasets."
            )
        attrs = entry.attrs
        required = {"name", "dtype", "source", "depends_on_geometry"}
        if not required <= set(attrs) <= required | {"unit"}:
            raise ValueError("Invalid named structure column metadata.")
        name = attrs["name"]
        try:
            column_name(name)
            dtype_spec = attrs["dtype"]
            if not isinstance(dtype_spec, str):
                raise TypeError("Column dtype must be text.")
            dtype = np.dtype(dtype_spec)
        except (TypeError, ValueError, ArgumentError) as error:
            raise ValueError(
                "Invalid name or dtype in named structure column."
            ) from error
        unit = attrs.get("unit")
        if (
            name in entries
            or not column_dtype(dtype)
            or not isinstance(attrs["depends_on_geometry"], (bool, np.bool_))
            or unit is not None
            and (not isinstance(unit, str) or not unit or dtype.kind not in "iuf")
        ):
            raise ValueError("Invalid named structure column declaration.")
        values, status = entry["values"], entry["status"]
        for dataset in (values, status):
            if (
                not isinstance(dataset, h5py.Dataset)
                or dataset.shape != (n_structures,)
                or dataset.attrs
            ):
                raise ValueError(
                    "Named structure column datasets must align to the structure axis."
                )
        expected = (
            h5py.string_dtype("utf-8", length=dtype.itemsize)
            if dtype.kind == "U"
            else dtype
        )
        if values.dtype != expected or status.dtype != np.dtype("uint8"):
            raise ValueError("Invalid named structure column dataset types.")
        if dtype.kind == "U" and h5py.check_string_dtype(
            values.dtype
        ) != h5py.check_string_dtype(expected):
            raise ValueError("Named text columns require fixed-width UTF-8 storage.")
        entries[name] = (entry, dtype)
    return entries


def _read_entry(entry, dtype, indices):
    values = read_rows(entry["values"], indices)
    if dtype.kind == "U":
        values = (
            np.char.decode(values, "utf-8") if len(values) else np.empty(0, dtype=dtype)
        )
        if values.dtype.itemsize > dtype.itemsize:
            raise ValueError("Stored text exceeds the named structure column dtype.")
        values = values.astype(dtype, copy=False)
    status = read_rows(entry["status"], indices)
    depends_on_geometry = bool(entry.attrs["depends_on_geometry"])
    if np.any(status > (_HISTORICAL if depends_on_geometry else 1)):
        raise ValueError("Invalid named structure column status.")
    try:
        source = source_record(json.loads(entry.attrs["source"]))
    except (TypeError, ValueError, ArgumentError) as error:
        raise ValueError("Invalid named structure column provenance.") from error
    return _StructureColumn(
        values, status, entry.attrs.get("unit"), source, depends_on_geometry
    )


def read_columns(group, n_structures, indices):
    return {
        name: _read_entry(entry, dtype, indices)
        for name, (entry, dtype) in _entries(group, n_structures).items()
    }


def read_column(group, n_structures, name, indices):
    entry, dtype = _entries(group, n_structures)[name]
    return _read_entry(entry, dtype, indices)
