"""Canonical physical vectors shared by native mechanical parameter tables."""

import numpy as np

from molsysmt import pyunitwizard as puw

_EXPLICIT_UNITS = {
    "radian": ("radian", "degree"),
    "kJ/mol/radian**2": (
        "kJ/mol/radian**2",
        "kcal/mol/radian**2",
        "kJ/mol/degree**2",
        "kcal/mol/degree**2",
    ),
}


def validate_vectors(table, units, size=None, *, signed=()):
    """Check canonical column units, dtype, length and physical bounds."""
    declared = table["units"]
    if (
        type(declared) is not dict
        or any(type(unit) is not str for unit in declared.values())
        or declared != units
    ):
        raise ValueError("Invalid mechanical parameter units.")
    for field in units:
        vector = table[field]
        if (
            type(vector) is not np.ndarray
            or vector.dtype != np.float64
            or vector.ndim != 1
            or (size is None and not vector.size)
            or (size is not None and vector.size != size)
            or not np.isfinite(vector).all()
            or (field not in signed and np.any(vector < 0))
        ):
            raise ValueError(f"Invalid particle {field} vector.")
        size = vector.size
    return size


def normalize_vectors(value, units):
    """Convert supplied quantities to detached canonical float64 vectors."""
    vectors = {}
    for name, unit in units.items():
        quantity = value[name]
        # OpenMM defines its dalton as g/mol, while Pint assigns a mass
        # dimension. An exact unit match already establishes the convention.
        if not puw.is_quantity(quantity) or (
            not puw.has_unit(quantity, unit)
            and puw.get_dimensionality(quantity)
            != puw.get_dimensionality(puw.quantity(1.0, unit))
        ):
            raise ValueError(
                f"Particle {name} requires an explicit quantity compatible with {unit}."
            )
        # Angular units can look dimensionless to a unit backend.
        if unit in _EXPLICIT_UNITS and not any(
            puw.has_unit(quantity, option) for option in _EXPLICIT_UNITS[unit]
        ):
            raise ValueError(f"Use one of {_EXPLICIT_UNITS[unit]} for {name}.")
        if name == "amplitude" and not any(
            puw.has_unit(quantity, option)
            for option in ("kJ/mol", "kcal/mol", "J/mol", "cal/mol")
        ):
            raise ValueError("Use energy per mole for the periodic amplitude.")
        # Unit conversion can turn a boolean magnitude into a floating point value.
        raw = puw.get_value(quantity)
        if np.ma.isMaskedArray(raw) or np.asarray(raw).dtype.kind not in "iuf":
            raise ValueError(f"Expected unmasked numerical particle {name} values.")
        magnitude = puw.get_value(quantity, to_unit=unit)
        if np.ma.isMaskedArray(magnitude):
            raise ValueError(f"Masked particle {name} values are unsupported.")
        vector = np.asarray(magnitude)
        if vector.dtype.kind not in "iuf":
            raise ValueError(f"Expected numerical particle {name} values.")
        vectors[name] = vector.astype(np.float64)
    return vectors


def hash_vectors(digest, table, names):
    """Bind named columns in declaration order with little-endian values."""
    for name in names:
        vector = table[name]
        digest.update(name.encode("ascii"))
        digest.update(vector.size.to_bytes(8, "little"))
        digest.update(
            vector.astype(vector.dtype.newbyteorder("<"), copy=False).tobytes()
        )
