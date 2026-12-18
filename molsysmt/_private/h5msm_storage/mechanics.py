"""Store working mechanics and optional state-bound snapshots without rebinding."""

import h5py
import numpy as np

from molsysmt._private.declarative_metadata import prepare_tree
from molsysmt._private.mechanics_parameters import SETTING_UNITS as _UNITS
from molsysmt._private.mechanics_payload import (
    _atom_count,
    contains_particles,
    decode_payload,
    encode_payload,
)

from .metadata import _read_tree, _write_tree


def _quantity_field(path):
    if len(path) == 5 and path[0] == "parameter_sets" and path[2] == "parameters":
        path = path[3:]
    if len(path) != 2 or path[0] != "settings" or path[1] not in _UNITS:
        raise ValueError("A mechanics quantity is outside the declared settings.")
    name = path[1]
    return f"molsysmt.MolecularMechanics/{name}", _UNITS[name]


def _prepare_mechanics(mechanics, n_atoms):
    payload = encode_payload(mechanics, _atom_count(n_atoms))
    version = (
        3 if contains_particles(payload) else 2 if payload["parameter_sets"] else 1
    )
    if version == 1:
        del payload["parameter_sets"]
    return version, prepare_tree(payload, quantity_field=_quantity_field)


def _validate_destination(root):
    if "molecular_mechanics" in root:
        raise ValueError("The molecular_mechanics layer already exists.")
    kind, version = root.attrs.get("type"), root.attrs.get("version")
    kind = kind.decode() if isinstance(kind, bytes) else kind
    version = version.decode() if isinstance(version, bytes) else version
    if kind == "h5msm" and version not in {
        "0.6",
        "1.0",
    }:
        raise ValueError("This H5MSM version has no molecular mechanics layer.")


def _write_prepared_mechanics(root, prepared, *, n_atoms):
    _validate_destination(root)
    n_atoms = _atom_count(n_atoms)
    version, tree = prepared
    if version >= 2 and root.attrs.get("version") in ("0.6", b"0.6"):
        raise ValueError(
            "Saved mechanical parameter sets require H5MSM 1.0. Particle parameters also require 1.0."
        )
    group = root.create_group("molecular_mechanics")
    group.attrs["schema_version"] = version
    group.attrs["n_atoms"] = n_atoms
    _write_tree(group, "snapshot", tree)


def write_mechanics(root, mechanics, *, n_atoms):
    """Write a private layer after validating all stored fields, without engines."""
    _validate_destination(root)
    n_atoms = _atom_count(n_atoms)
    prepared = _prepare_mechanics(mechanics, n_atoms)
    _write_prepared_mechanics(root, prepared, n_atoms=n_atoms)


def read_mechanics(root, *, n_atoms=None):
    """Restore stored evidence without calculation, repair, migration or binding."""
    if "molecular_mechanics" not in root:
        return None
    group = root["molecular_mechanics"]
    if (
        not isinstance(group, h5py.Group)
        or set(group.attrs) != {"schema_version", "n_atoms"}
        or np.asarray(group.attrs["schema_version"]).shape != ()
        or np.asarray(group.attrs["schema_version"]).dtype.kind not in "iu"
        or group.attrs["schema_version"] not in (1, 2, 3)
        or set(group) != {"snapshot"}
    ):
        raise ValueError("Unsupported molecular mechanics layer schema.")
    count = _atom_count(group.attrs["n_atoms"])
    if n_atoms is not None and _atom_count(n_atoms) != count:
        raise ValueError(
            "Mechanical atom count does not match its declared association."
        )
    payload = _read_tree(group["snapshot"], quantity_field=_quantity_field)
    version = group.attrs["schema_version"]
    if version >= 2:
        if root.attrs.get("version") in ("0.6", b"0.6"):
            raise ValueError(
                "Saved mechanical parameter sets require H5MSM 1.0. Particle parameters also require 1.0."
            )
        entries = payload.get("parameter_sets") if isinstance(payload, dict) else None
        if not isinstance(entries, list) or (version == 2 and not entries):
            raise ValueError(f"Missing mechanical parameter sets in schema {version}.")
    elif isinstance(payload, dict) and "parameter_sets" not in payload:
        payload["parameter_sets"] = []
    else:
        raise ValueError("Unsupported mechanics snapshot fields.")
    restored = decode_payload(payload, count)
    if contains_particles(payload) != (version == 3):
        raise ValueError("Particle parameters require mechanical layer schema 3.")
    return restored
