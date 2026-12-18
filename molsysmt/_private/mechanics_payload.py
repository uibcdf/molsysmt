"""Shared typed snapshots for mechanical dictionaries and H5MSM layers."""

import numbers

import numpy as np
import pandas as pd

from molsysmt._private.mechanics_parameters import (
    ATOM_UNITS as _COLUMNS,
)
from molsysmt._private.mechanics_parameters import (
    SETTINGS as _SETTINGS,
)
from molsysmt._private.mechanics_parameters import (
    validate_setting,
)

_REPORTS = {"partial_charge_assignment", "atom_type_assignment"}
_NULLABLE = {
    f"{kind}{bits}" for kind in ("Int", "UInt") for bits in (8, 16, 32, 64)
} | {"Float32", "Float64"}


def _atom_count(value):
    if (
        isinstance(value, (bool, np.bool_))
        or not isinstance(value, (int, np.integer))
        or value < 0
        or value > np.iinfo(np.int64).max
    ):
        raise ValueError("Mechanics persistence requires a nonnegative atom count.")
    return int(value)


def _validate_settings(settings):
    if not isinstance(settings, dict) or set(settings) != _SETTINGS:
        raise ValueError("Unsupported or incomplete mechanics settings.")
    for name, value in settings.items():
        validate_setting(name, value)


def _dtype_descriptor(dtype):
    if isinstance(dtype, pd.StringDtype):
        if dtype.storage != "python":
            raise ValueError("Mechanics string columns require Python-backed storage.")
        return {"kind": "string", "na": "NA" if dtype.na_value is pd.NA else "nan"}
    if isinstance(dtype, np.dtype):
        if (
            dtype.kind not in "iufO"
            or dtype.kind != "O"
            and dtype.itemsize > 8
            or dtype.kind == "f"
            and dtype.itemsize not in {4, 8}
        ):
            raise ValueError("Unsupported mechanics column dtype.")
        return {"kind": "numpy", "name": dtype.str}
    if str(dtype) in _NULLABLE:
        return {"kind": "nullable", "name": str(dtype)}
    raise ValueError("Unsupported mechanics column dtype.")


def _restore_dtype(descriptor):
    if not isinstance(descriptor, dict):
        raise ValueError("Invalid mechanics dtype declaration.")
    if (
        descriptor.get("kind") == "string"
        and set(descriptor) == {"kind", "na"}
        and type(descriptor["na"]) is str
        and descriptor["na"] in {"NA", "nan"}
    ):
        return pd.StringDtype(
            storage="python", na_value=pd.NA if descriptor["na"] == "NA" else np.nan
        )
    if (
        descriptor.get("kind") == "nullable"
        and set(descriptor) == {"kind", "name"}
        and type(descriptor["name"]) is str
        and descriptor["name"] in _NULLABLE
    ):
        return pd.api.types.pandas_dtype(descriptor["name"])
    if (
        descriptor.get("kind") == "numpy"
        and set(descriptor) == {"kind", "name"}
        and type(descriptor["name"]) is str
    ):
        try:
            dtype = np.dtype(descriptor["name"])
        except (ValueError, TypeError) as error:
            raise ValueError("Invalid mechanics NumPy dtype.") from error
        if _dtype_descriptor(dtype) == descriptor:
            return dtype
    raise ValueError("Unsupported mechanics dtype declaration.")


def _null_codes(series):
    codes = np.zeros(len(series), dtype=np.uint8)
    missing = series.isna().to_numpy()
    if series.dtype == np.dtype("object"):
        for index in np.flatnonzero(missing):
            item = series.iloc[index]
            if item is None:
                codes[index] = 1
            elif item is pd.NA:
                codes[index] = 2
            elif isinstance(item, (float, np.floating)) and np.isnan(item):
                codes[index] = 3
    else:
        codes[missing] = 2 if getattr(series.dtype, "na_value", None) is pd.NA else 3
    return codes


def _check_charge_values(name, values):
    if name != "atom_ff_type" and (
        not np.isfinite(values).all()
        or name == "formal_charge"
        and values.dtype.kind == "f"
        and np.any(values != np.trunc(values))
    ):
        raise ValueError(
            "Mechanical charges must be finite; formal charges must be integral."
        )


def _prepare_table(table, n_atoms):
    if table is None:
        return None
    if (
        type(table) is not pd.DataFrame
        or table.attrs
        or not table.flags.allows_duplicate_labels
        or type(table.index) is not pd.RangeIndex
        or table.index.start != 0
        or table.index.step != 1
        or table.index.stop != n_atoms
        or not table.index.equals(pd.RangeIndex(n_atoms))
        or table.index.name is not None
        or table.columns.name is not None
        or not table.columns.is_unique
        or any(name not in _COLUMNS for name in table.columns)
    ):
        raise ValueError("Unsupported mechanics table extension, columns or atom axis.")
    columns = []
    for name in table.columns:
        series = table[name]
        descriptor = _dtype_descriptor(series.dtype)
        codes = _null_codes(series)
        present = codes == 0
        selected = series[present]
        if name == "atom_ff_type":
            if any(not isinstance(item, str) for item in selected):
                raise ValueError("Mechanical atom types must be text or missing.")
            if descriptor["kind"] != "string" and series.dtype != np.dtype("object"):
                raise ValueError("Mechanical atom types need an object/string dtype.")
            values = np.asarray(series.to_numpy(dtype=object, na_value=""), dtype=str)
        else:
            if (
                descriptor["kind"] == "string"
                or series.dtype == np.dtype("object")
                and any(
                    not isinstance(item, numbers.Real)
                    or isinstance(item, (bool, np.bool_))
                    for item in selected
                )
            ):
                raise ValueError("Mechanical charges must be numeric or missing.")
            dtype = (
                np.dtype("int64" if name == "formal_charge" else "float64")
                if series.dtype == np.dtype("object")
                else getattr(series.dtype, "numpy_dtype", series.dtype)
            )
            try:
                values = series.to_numpy(dtype=dtype, na_value=0, copy=True)
                values[~present] = 0
            except (TypeError, ValueError, OverflowError) as error:
                raise ValueError(
                    "Mechanical charge values do not fit their declared storage."
                ) from error
            _check_charge_values(name, values)
            if series.dtype == np.dtype("object") and any(
                value != item for value, item in zip(values[present], selected)
            ):
                raise ValueError("Object charge values would lose numerical precision.")
        columns.append(
            {
                "name": name,
                "dtype": descriptor,
                "unit": _COLUMNS[name],
                "values": values,
                "null_codes": codes,
            }
        )
    return {"n_rows": n_atoms, "columns": columns}


def _read_table(payload, n_atoms):
    if payload is None:
        return None
    if (
        not isinstance(payload, dict)
        or set(payload) != {"n_rows", "columns"}
        or type(payload["n_rows"]) is not int
        or payload["n_rows"] != n_atoms
        or not isinstance(payload["columns"], list)
    ):
        raise ValueError("Invalid mechanics table shape.")
    table = pd.DataFrame(index=pd.RangeIndex(n_atoms))
    for column in payload["columns"]:
        if not isinstance(column, dict) or set(column) != {
            "name",
            "dtype",
            "unit",
            "values",
            "null_codes",
        }:
            raise ValueError("Invalid mechanics column declaration.")
        name = column["name"]
        if (
            type(name) is not str
            or name not in _COLUMNS
            or name in table
            or column["unit"] != _COLUMNS[name]
        ):
            raise ValueError("Unsupported/repeated mechanics column or wrong unit.")
        dtype = _restore_dtype(column["dtype"])
        values, codes = column["values"], column["null_codes"]
        if (
            not isinstance(values, np.ndarray)
            or values.shape != (n_atoms,)
            or not isinstance(codes, np.ndarray)
            or codes.shape != (n_atoms,)
            or codes.dtype != np.dtype("uint8")
            or np.any(codes > 3)
        ):
            raise ValueError("Invalid mechanics values or missing-value codes.")
        if dtype == np.dtype("object"):
            expected = (
                "U"
                if name == "atom_ff_type"
                else "i"
                if name == "formal_charge"
                else "f"
            )
            if (
                values.dtype.kind != expected
                or expected != "U"
                and values.dtype.itemsize != 8
            ):
                raise ValueError("Object column has an incompatible value storage.")
            _check_charge_values(name, values)
            data = values.astype(object)
            data[codes == 1], data[codes == 2], data[codes == 3] = None, pd.NA, np.nan
            series = pd.Series(data, dtype=object)
        else:
            expected_null = 2 if getattr(dtype, "na_value", None) is pd.NA else 3
            if np.any((codes != 0) & (codes != expected_null)):
                raise ValueError("Missing-value policy does not match mechanics dtype.")
            if isinstance(dtype, pd.StringDtype):
                if name != "atom_ff_type" or values.dtype.kind != "U":
                    raise ValueError("String mechanics dtype requires text values.")
            elif name == "atom_ff_type" or values.dtype != getattr(
                dtype, "numpy_dtype", dtype
            ):
                raise ValueError("Numeric mechanics storage does not match its dtype.")
            if isinstance(dtype, np.dtype) and dtype.kind in "iu" and np.any(codes):
                raise ValueError(
                    "Nonnullable integer columns cannot contain missing values."
                )
            _check_charge_values(name, values)
            series = pd.Series(values, dtype=dtype)
            if np.any(codes):
                series.loc[codes != 0] = pd.NA if expected_null == 2 else np.nan
        table[name] = series
    return table


def _snapshot(mechanics, n_atoms):
    from molsysmt.native.molecular_mechanics import MolecularMechanics

    if type(mechanics) is not MolecularMechanics or set(
        vars(mechanics)
    ) != _SETTINGS | _REPORTS | {"atoms_ff", "_parameter_sets", "_particle_parameters"}:
        raise ValueError("Unsupported MolecularMechanics implementation or extension.")
    settings = {name: getattr(mechanics, name) for name in sorted(_SETTINGS)}
    _validate_settings(settings)
    reports = {name: getattr(mechanics, name) for name in sorted(_REPORTS)}
    if any(value is not None and type(value) is not dict for value in reports.values()):
        raise ValueError("Mechanical assignment reports must be detached mappings.")
    payload = {
        "settings": settings,
        "atoms_ff": _prepare_table(mechanics.atoms_ff, n_atoms),
        **reports,
    }
    if mechanics._particle_parameters is not None:
        from molsysmt.native._particle_parameters import validate

        validate(mechanics._particle_parameters, n_atoms)
        payload["particle_parameters"] = mechanics._particle_parameters
    return payload


def validate_reports(payload):
    """Restrict optional report data to the same declarative types as H5MSM."""
    from molsysmt._private.declarative_metadata import prepare_tree

    for snapshot in (
        payload,
        *(entry["parameters"] for entry in payload["parameter_sets"]),
    ):
        for field in sorted(_REPORTS):
            if snapshot[field] is not None:
                prepare_tree(snapshot[field])


def contains_particles(payload):
    """Identify the particle extension in working or saved parameters."""
    return "particle_parameters" in payload or any(
        "particle_parameters" in entry["parameters"]
        for entry in payload["parameter_sets"]
    )


def encode_payload(mechanics, n_atoms):
    from molsysmt.native._mechanical_parameter_sets import validate_snapshot

    payload = _snapshot(mechanics, n_atoms)
    payload["parameter_sets"] = []
    if mechanics._parameter_sets is not None:
        if (
            type(mechanics._parameter_sets) is not tuple
            or not mechanics._parameter_sets
        ):
            raise ValueError("Expected a nonempty tuple of saved parameter sets.")
        for binding, parameters in mechanics._parameter_sets:
            validate_snapshot(binding, parameters, n_atoms)
            payload["parameter_sets"].append(
                {"binding": binding, "parameters": _snapshot(parameters, n_atoms)}
            )
    return payload


def decode_payload(payload, count):
    """Reconstruct detached input without promoting any saved set to working values."""
    from molsysmt.native._mechanical_parameter_sets import validate_snapshot

    if not isinstance(payload, dict):
        raise ValueError("Unsupported mechanics snapshot fields.")
    payload = dict(payload)
    entries = payload.pop("parameter_sets", None)
    if not isinstance(entries, list) or (entries and count is None):
        raise ValueError("Invalid mechanical parameter set collection.")
    saved = []
    for entry in entries:
        if type(entry) is not dict or set(entry) != {"parameters", "binding"}:
            raise ValueError("Invalid mechanical parameter set.")
        parameters = _restore_snapshot(entry["parameters"], count)
        validate_snapshot(entry["binding"], parameters, count)
        saved.append((entry["binding"], parameters))
    restored = _restore_snapshot(payload, count)
    restored._parameter_sets = tuple(saved) or None
    return restored


def _restore_snapshot(payload, count):
    from molsysmt.native.molecular_mechanics import MolecularMechanics

    if not isinstance(payload, dict) or set(payload) - {"particle_parameters"} != {
        "settings",
        "atoms_ff",
        *_REPORTS,
    }:
        raise ValueError("Unsupported mechanics snapshot fields.")
    _validate_settings(payload["settings"])
    if any(
        payload[name] is not None and type(payload[name]) is not dict
        for name in _REPORTS
    ):
        raise ValueError("Mechanical reports must be mappings.")
    restored = MolecularMechanics()
    for name, value in payload["settings"].items():
        setattr(restored, name, value)
    restored.atoms_ff = _read_table(payload["atoms_ff"], count)
    if "particle_parameters" in payload:
        from molsysmt.native._particle_parameters import validate

        if count is None:
            raise ValueError("Particle parameters require a declared atom axis.")
        validate(payload["particle_parameters"], count)
        restored._particle_parameters = payload["particle_parameters"]
    for name in _REPORTS:
        setattr(restored, name, payload[name])
    return restored
