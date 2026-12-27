"""Resolve a shared periodic cell only at the structural dictionary boundary."""

from molsysmt._private.variables import is_all


def dimensions(item, caller):
    from molsysmt.native import Structures

    # Structural dictionaries can describe a constant cell with one matrix.
    # Keep the native alignment check for every other series and for box-only data.
    if getattr(item.get("box"), "shape", None) == (1, 3, 3):
        series = {key: value for key, value in item.items() if key != "box"}
        if any(value is not None for value in series.values()):
            axes = Structures._payload_dimensions(series, caller)
            if axes[0] > 0:
                return axes
    return Structures._payload_dimensions(item, caller)


def selected_box(item, rows):
    import numpy as np

    box = item.get("box")
    if box is None or rows is None:
        return None
    size, _ = dimensions(item, "molsysmt.get")
    if len(box) == 1 and size > 1:
        count = size if is_all(rows) else len(rows)
        return box[np.zeros(count, dtype=int)]
    return box.copy() if is_all(rows) else box[rows]
