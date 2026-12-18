"""Read the declared fields and physical quantities of a live assignment."""

import numpy as np


def parameters(collection, assignment, fields):
    potential = collection.potentials.get(assignment)
    if potential is None or potential.parameters.keys() != fields:
        raise ValueError(f"Missing or unsupported {collection.type} parameters.")
    return potential.parameters


def magnitude(value, unit, shape=()):
    """Check the raw data before a unit conversion can erase type or masking."""
    raw = getattr(value, "m", None)
    if (
        np.ma.isMaskedArray(raw)
        or np.shape(raw) != shape
        or np.asarray(raw).dtype.kind not in "iuf"
        or not np.isfinite(raw).all()
    ):
        raise ValueError(
            f"Require finite numeric quantities convertible to {unit} with shape {shape}."
        )
    return value.m_as(unit)
