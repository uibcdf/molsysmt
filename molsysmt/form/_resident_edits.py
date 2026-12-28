"""Validate edits on resident provider axes before assigning any rows."""

from numbers import Integral

from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all


def destinations(indices, count, argument):
    if is_all(indices):
        return range(count)
    if (
        indices is None
        or len(set(indices)) != len(indices)
        or any(i < 0 or i >= count for i in indices)
    ):
        raise ArgumentError(
            argument,
            caller="molsysmt.set",
            message="Select distinct positions on the destination axis.",
        )
    return indices


def atom_labels(indices, count, value, name):
    """Resolve distinct positions and validate every label before updating the source."""
    positions = destinations(indices, count, "indices")
    if isinstance(value, (str, Integral)):
        value = [value]
    if value is None or len(value) not in {1, len(positions)}:
        raise ArgumentError(
            name,
            caller="molsysmt.set",
            message="Supply one label or one per selected atom.",
        )
    labels = []
    for label in value:
        if not isinstance(label, str) and not (
            name == "atom_id"
            and isinstance(label, Integral)
            and not isinstance(label, bool)
        ):
            raise ArgumentError(
                name,
                caller="molsysmt.set",
                message="Supply atom names as text and atom IDs as text or integers.",
            )
        labels.append(str(label))
    if len(labels) == 1:
        labels *= len(positions)
    return zip(positions, labels, strict=True)


def finite_values(name, value, unit, shape, dtype):
    """Convert and broadcast finite assignments before modifying any target."""
    import numpy as np

    from molsysmt import pyunitwizard as puw

    try:
        if value is None:
            raise ValueError
        with np.errstate(over="raise", invalid="raise"):
            data = np.asarray(puw.get_value(value, to_unit=unit), dtype=dtype)
            if not np.isfinite(data).all():
                raise ValueError
            return np.broadcast_to(data, shape)
    except (TypeError, ValueError, FloatingPointError, OverflowError) as error:
        raise ArgumentError(
            name,
            caller="molsysmt.set",
            message=f"Supply finite values convertible to {unit} for shape {shape}.",
        ) from error
