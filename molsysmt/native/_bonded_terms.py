"""Ordered, additive terms on the mechanical particle axis."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest.argument._correspondence_axes import flat_axis

from ._mechanical_vectors import hash_vectors, normalize_vectors, validate_vectors

FAMILIES = {
    "harmonic_bonds": (2, {"length": "nm", "force_constant": "kJ/mol/nm**2"}),
    "harmonic_angles": (3, {"angle": "radian", "force_constant": "kJ/mol/radian**2"}),
    "periodic_torsions": (4, {"phase": "radian", "amplitude": "kJ/mol"}),
}
_KINDS = ("proper", "improper", "unknown")


def _columns(name):
    if name == "periodic_torsions":
        return ("particle_indices", "pbc", "periodicity", "kind")
    return ("particle_indices", "pbc")


def _indices(value, arity, caller):
    """Check rows before casting so a mixed boolean/integer list cannot pass."""
    if isinstance(value, (tuple, list)):
        rows = []
        for row in value:
            axis = flat_axis(row, "particle_parameters", caller)
            if type(axis) is not np.ndarray or axis.size != arity:
                raise ValueError(f"Each term requires {arity} particle indices.")
            rows.append(axis)
        return np.asarray(rows, dtype=np.int64).reshape(-1, arity)
    if (
        type(value) is not np.ndarray
        or value.ndim != 2
        or value.shape[1] != arity
        or value.dtype.kind not in "iu"
        or np.any(value > np.iinfo(np.int64).max)
    ):
        raise ValueError(f"Supply integer particle_indices with {arity} columns.")
    return value.astype(np.int64)


def _array(value, kind, name):
    if not isinstance(value, (list, tuple)) and type(value) is not np.ndarray:
        raise ValueError(f"Supply a vector for {name}.")
    raw = np.asarray(value)
    if raw.ndim != 1 or raw.dtype.kind != kind:
        raise ValueError(f"Invalid {name} vector.")
    return raw


def normalize(name, value, caller):
    """Stage one declared table, including the case of zero terms."""
    arity, units = FAMILIES[name]
    if type(value) is not dict or (value and set(value) != {*_columns(name), *units}):
        raise ValueError(
            f"Supply {name} as {{}} or all columns {(*_columns(name), *units)}."
        )
    if not value:
        table = dict(
            units=units.copy(),
            particle_indices=np.empty((0, arity), dtype=np.int64),
            pbc=np.empty(0, dtype=bool),
            **{key: np.empty(0) for key in units},
        )
        if name == "periodic_torsions":
            table.update(
                periodicity=np.empty(0, dtype=np.int64), kind=np.empty(0, dtype="U8")
            )
        return table

    indices = _indices(value["particle_indices"], arity, caller)
    pbc = value["pbc"]
    if isinstance(pbc, (bool, np.bool_)):
        pbc = np.full(len(indices), pbc, dtype=bool)
    else:
        pbc = _array(pbc, "b", "pbc").copy()
    table = dict(
        units=units.copy(),
        particle_indices=indices,
        pbc=pbc,
        **normalize_vectors(value, units),
    )
    if name == "periodic_torsions":
        kinds = _array(value["kind"], "U", "kind")
        if not np.isin(kinds, _KINDS).all():
            raise ValueError(f"Declare a torsion kind from {_KINDS} for every row.")
        periods = value["periodicity"]
        if np.ndim(periods) != 1 or np.ma.isMaskedArray(periods):
            raise ValueError("Supply one positive integer periodicity per torsion.")
        table.update(
            kind=kinds.astype("U8"),
            periodicity=flat_axis(periods, "particle_parameters", caller, minimum=1),
        )
    return table


def _check_column(column, size, dtype, name):
    if (
        type(column) is not np.ndarray
        or column.dtype != dtype
        or column.shape != (size,)
    ):
        raise ValueError(f"Invalid bonded {name} vector.")


def validate(name, table, n_particles):
    """Reject repeated endpoints within a row while preserving additive rows."""
    arity, units = FAMILIES[name]
    if type(table) is not dict or set(table) != {"units", *_columns(name), *units}:
        raise ValueError(f"Invalid {name} fields.")
    indices = table["particle_indices"]
    if (
        type(indices) is not np.ndarray
        or indices.dtype != np.int64
        or indices.ndim != 2
        or indices.shape[1] != arity
        or np.any(indices < 0)
        or np.any(indices >= n_particles)
        or np.any(np.diff(np.sort(indices, axis=1), axis=1) == 0)
    ):
        raise ValueError(
            f"Each {name} row needs {arity} distinct in-range particle indices."
        )
    size = len(indices)
    _check_column(table["pbc"], size, np.bool_, "pbc")
    validate_vectors(table, units, size, signed=("phase", "amplitude"))
    if name == "harmonic_angles" and np.any(table["angle"] > np.pi):
        raise ValueError("Equilibrium angles must lie between zero and pi radians.")
    if name == "periodic_torsions":
        _check_column(table["periodicity"], size, np.int64, "periodicity")
        _check_column(table["kind"], size, np.dtype("U8"), "kind")
        if np.any(table["periodicity"] < 1) or not np.isin(table["kind"], _KINDS).all():
            raise ValueError("Invalid periodicity or torsion kind.")


def public_values(name, table):
    """Detach all ordered columns, including the periodic image policy."""
    _, units = FAMILIES[name]
    return {
        **{field: table[field].copy() for field in _columns(name)},
        **{
            field: puw.quantity(table[field].copy(), unit)
            for field, unit in units.items()
        },
    }


def update_evidence(digest, facts, name, table):
    """Bind every term and expose counts without embedding term arrays."""
    _, units = FAMILIES[name]
    digest.update(name.encode("ascii"))
    hash_vectors(digest, table, (*_columns(name), *units))
    facts["n_" + name] = len(table["particle_indices"])
    if name == "periodic_torsions":
        facts["torsion_kind_counts"] = {
            kind: int(np.count_nonzero(table["kind"] == kind)) for kind in _KINDS
        }
