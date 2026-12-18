"""Prepare portable metadata for native dictionaries and file storage."""

import json
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class _PreparedTree:
    text: bytes
    arrays: tuple


def array_dtype(value):
    dtype = np.dtype(value)
    if (
        dtype.fields is not None
        or dtype.kind not in "biufU"
        or not dtype.itemsize
        or dtype.kind != "U"
        and dtype.itemsize > 8
    ):
        raise ValueError("Unsupported declarative metadata array dtype.")
    return dtype


def prepare_tree(value, *, quantity_field=None):
    """Check metadata types and encode the manifest separately from its arrays."""
    from molsysmt import pyunitwizard as puw

    arrays, active = [], set()

    def visit(node, path):
        if isinstance(node, (np.ndarray, np.generic)):
            if (
                isinstance(node, np.ndarray)
                and type(node) is not np.ndarray
                or isinstance(node, np.generic)
                and type(node) is not node.dtype.type
            ):
                raise ValueError("Array/scalar subclasses require an explicit schema.")
            array = np.asarray(node)
            array_dtype(array.dtype)
            if array.dtype.kind == "U":
                for item in array.flat:
                    if "\x00" in str(item):
                        raise ValueError("Unicode metadata arrays cannot contain NUL.")
                    try:
                        str(item).encode("utf-8")
                    except UnicodeError as error:
                        raise ValueError("Invalid UTF-8 array label.") from error
            index = len(arrays)
            arrays.append(array)
            return {
                "type": "numpy_scalar" if isinstance(node, np.generic) else "array",
                "index": index,
                "dtype": array.dtype.str,
                "shape": list(array.shape),
            }
        if node is None or type(node) in {str, bool, int, float}:
            if type(node) is float and not np.isfinite(node):
                raise ValueError("Nonfinite metadata requires an explicit array.")
            return {"type": "scalar", "value": node}
        if type(node) in {dict, list, tuple}:
            if id(node) in active:
                raise ValueError("Declarative metadata cannot contain cycles.")
            active.add(id(node))
            try:
                if type(node) is dict:
                    if any(type(key) is not str for key in node):
                        raise ValueError("Metadata mapping keys must be strings.")
                    children = [
                        [key, visit(item, path + [key])] for key, item in node.items()
                    ]
                    return {"type": "mapping", "items": children}
                return {
                    "type": "tuple" if type(node) is tuple else "list",
                    "items": [
                        visit(item, path + [index]) for index, item in enumerate(node)
                    ],
                }
            finally:
                active.remove(id(node))
        # Text that happens to parse as a quantity remains literal text above.
        if quantity_field is not None and puw.is_quantity(node):
            from pyunitwizard.record import QuantityRecord

            field, unit = quantity_field(path)
            record = QuantityRecord.from_quantity(node, field=field)
            record.to_quantity(
                field=field,
                dimensionality=puw.get_dimensionality(puw.quantity(1.0, unit)),
            )
            return {"type": "quantity", "record": record.to_dict()}
        raise ValueError(f"Unsupported declarative metadata at {path!r}.")

    try:
        text = json.dumps(
            visit(value, []), allow_nan=False, separators=(",", ":")
        ).encode("utf-8")
    except RecursionError as error:
        raise ValueError("Declarative metadata nesting is too deep.") from error
    return _PreparedTree(text, tuple(arrays))
