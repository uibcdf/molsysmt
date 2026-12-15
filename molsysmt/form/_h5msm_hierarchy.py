"""Follow selected H5MSM inventory links without indexing through missing rows."""

import numpy as np
import pandas as pd

from molsysmt._private.h5msm_storage.indexing import read_rows
from molsysmt._private.variables import is_all
from molsysmt.native._group_hierarchy import TABLES

_TABLES = {"atom": "atoms", **TABLES}
_PARENTS = {
    "atom": ("group", "chain", "molecule", "entity"),
    "group": ("molecule", "entity"),
    "molecule": ("entity",),
}
_VIA = {"group": "atom", "chain": "atom", "molecule": "group", "entity": "molecule"}


def parent_fields(source):
    return {
        f"{level}_{attribute}"
        for level in _PARENTS.get(source, ())
        for attribute in ("index", "id", "name", "type")
    }


def _positions(values, size, name):
    """Validate before conversion so a fractional or unsigned index cannot wrap."""
    known = values.dropna()
    if not known.empty and (
        not pd.api.types.is_numeric_dtype(known)
        or pd.api.types.is_bool_dtype(known)
        or (known < -1).any()
        or (known >= size).any()
        or (known % 1 != 0).any()
    ):
        raise ValueError(f"Invalid H5MSM membership in {name}.")
    return values.to_numpy(dtype=np.int64, na_value=-1)


def read_parents(source, indices, fields, sizes, column, *, atom_molecules=None):
    """Keep every requested source position and reuse common parent links."""
    from molsysmt.basic._index_validation import validate_element_indices

    indices = validate_element_indices(
        None,
        indices,
        source,
        "indices",
        "file:h5msm",
        count_getter=lambda level: sizes[_TABLES[level]],
    )
    positions = {source: np.asarray(indices, dtype=np.int64)}

    def resolve(level):
        if level in positions:
            return positions[level]
        previous = _VIA[level]
        rows = resolve(previous)
        known = rows >= 0
        owners = np.full(len(rows), -1, dtype=np.int64)
        if known.any():
            key = level + "_index"
            values = column(_TABLES[previous], key, rows[known])
            owners[known] = _positions(values, sizes[_TABLES[level]], key)
        if level == "molecule" and source == "atom" and atom_molecules is not None:
            direct = read_rows(atom_molecules, positions["atom"])
            if (
                np.any(direct < -1)
                or np.any(direct >= sizes["molecules"])
                or np.any(direct[known] != -1)
            ):
                raise ValueError("Invalid topology atom/molecule membership.")
            owners[~known] = direct[~known]
        positions[level] = owners
        return owners

    result = {}
    for field in fields:
        level, attribute = field.split("_", 1)
        owners = resolve(level)
        if attribute == "index":
            result[field] = [int(row) if row >= 0 else None for row in owners]
        elif level == "group" and not sizes["groups"]:
            result[field] = None
        else:
            known = owners >= 0
            labels = np.full(len(owners), None, dtype=object)
            if known.any():
                values = column(_TABLES[level], field, owners[known])
                if attribute == "id":
                    values = values.astype("string")
                labels[known] = values.to_numpy(dtype=object, na_value=None)
            result[field] = labels.tolist()
    return result


def read_legacy_parents(handler, source, indices, fields):
    """Use the legacy negative index sentinel only as a missing membership."""
    group = handler.file["topology"]
    sizes = {
        table: len(group[table][level + "_id"]) for level, table in _TABLES.items()
    }
    if (
        source == "atom"
        and not sizes["groups"]
        and sizes["molecules"]
        and any(field.startswith(("molecule_", "entity_")) for field in fields)
    ):
        # Only the resident migration knows whether reference components
        # establish molecule membership in an old group-free inventory.
        from . import molsysmt_Topology
        from .molsysmt_H5MSMFileHandler._read_native import read_native

        topology = read_native(handler, skip_digestion=True).topology
        return {
            field: getattr(molsysmt_Topology, f"get_{field}_from_atom")(
                topology, indices=indices, skip_digestion=True
            )
            for field in fields
        }

    def column(table, name, rows):
        data = group[table][name]
        if data.shape != (sizes[table],):
            raise ValueError(f"Topology column {table}/{name} has the wrong length.")
        values = read_rows(data.asstr() if data.dtype.kind in "OSU" else data, rows)
        return pd.Series(values)

    if is_all(indices):
        indices = np.arange(sizes[_TABLES[source]])
    return read_parents(source, indices, fields, sizes, column)


def legacy_parent(handler, source, indices, field):
    return read_legacy_parents(handler, source, indices, [field])[field]


def legacy_typed_count(handler, source, indices, level, kind):
    """Count distinct known parents, or the full declared table for all."""
    if is_all(indices):
        column = handler.file["topology"][_TABLES[level]][level + "_type"]
        return int(np.count_nonzero(column.asstr()[:] == kind))
    index, label = level + "_index", level + "_type"
    values = read_legacy_parents(handler, source, indices, [index, label])
    if values[label] is None:
        return 0
    return len(
        {
            row
            for row, value in zip(values[index], values[label])
            if row is not None and value == kind
        }
    )
