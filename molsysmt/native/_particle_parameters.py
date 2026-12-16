"""One complete mechanical particle axis with an explicit atom injection."""

from hashlib import sha256

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest.argument._correspondence_axes import flat_axis
from molsysmt._private.smonitor import ArgumentError

_SCHEMA = "molsysmt.particle_parameters@1"
_UNITS = {
    "mass": "Da",
    "charge": "elementary_charge",
    "sigma": "nm",
    "epsilon": "kJ/mol",
}
_FIELDS = {"atom_to_particle", *_UNITS}


def validate(block, n_atoms):
    """Check canonical arrays before accepting stored data or computing a digest."""
    if (
        type(block) is not dict
        or set(block) != _FIELDS | {"schema", "units"}
        or type(block["schema"]) is not str
        or block["schema"] != _SCHEMA
        or type(block["units"]) is not dict
        or any(type(unit) is not str for unit in block["units"].values())
        or block["units"] != _UNITS
    ):
        raise ValueError("Invalid particle parameter schema or units.")
    size = None
    for field in _UNITS:
        vector = block[field]
        if (
            type(vector) is not np.ndarray
            or vector.dtype != np.float64
            or vector.ndim != 1
            or not vector.size
            or (size is not None and vector.size != size)
            or not np.isfinite(vector).all()
            or (field != "charge" and np.any(vector < 0))
        ):
            raise ValueError(f"Invalid particle {field} vector.")
        size = vector.size
    mapping = block["atom_to_particle"]
    if (
        type(mapping) is not np.ndarray
        or mapping.dtype != np.int64
        or mapping.ndim != 1
        or not mapping.size
        or (n_atoms is not None and mapping.size != n_atoms)
        or np.any(mapping < 0)
        or np.any(mapping >= size)
        or mapping.size > size
        or np.any(np.bincount(mapping) > 1)
    ):
        raise ValueError("Map every atom to a distinct particle on the declared axis.")
    return size


def _inverse(block):
    mapping = block["atom_to_particle"]
    inverse = np.full(len(block["mass"]), -1, dtype=np.int64)
    inverse[mapping] = np.arange(mapping.size)
    return inverse


def normalize(value, n_atoms, caller):
    """Stage a full replacement without deriving mechanical charges from chemistry."""
    if value is None:
        return None
    try:
        if type(value) is not dict or set(value) not in (
            _FIELDS,
            _FIELDS | {"particle_to_atom"},
        ):
            raise ValueError(
                "Supply atom_to_particle and mass, charge, sigma and epsilon quantities."
            )
        for key in ("atom_to_particle", "particle_to_atom"):
            if key in value and (
                np.ma.isMaskedArray(value[key]) or np.ndim(value[key]) != 1
            ):
                raise ValueError(f"Supply a one-dimensional integer {key} map.")
        mapping = flat_axis(value["atom_to_particle"], "atom_to_particle", caller)
        block = dict(schema=_SCHEMA, units=_UNITS.copy(), atom_to_particle=mapping)
        for name, unit in _UNITS.items():
            quantity = value[name]
            if not puw.is_quantity(quantity) or puw.get_dimensionality(
                quantity
            ) != puw.get_dimensionality(puw.quantity(1.0, unit)):
                raise ValueError(
                    f"Particle {name} requires an explicit quantity compatible with {unit}."
                )
            magnitude = puw.get_value(quantity, to_unit=unit)
            if np.ma.isMaskedArray(magnitude):
                raise ValueError(f"Masked particle {name} values are unsupported.")
            vector = np.asarray(magnitude)
            if vector.dtype.kind not in "iuf":
                raise ValueError(f"Expected numerical particle {name} values.")
            block[name] = vector.astype(np.float64)
        validate(block, n_atoms)
        if "particle_to_atom" in value:
            reverse = flat_axis(
                value["particle_to_atom"], "particle_to_atom", caller, minimum=-1
            )
            if not np.array_equal(reverse, _inverse(block)):
                raise ValueError(
                    "The particle_to_atom map disagrees with atom_to_particle."
                )
        return block
    except ArgumentError:
        raise
    except (TypeError, ValueError, OverflowError) as error:
        raise ArgumentError(
            "particle_parameters", caller=caller, message=str(error), cause=error
        ) from error


def public_values(block):
    """Detach the complete particle axis, including the derived reverse map."""
    if block is None:
        return None
    return {
        "atom_to_particle": block["atom_to_particle"].copy(),
        "particle_to_atom": _inverse(block),
        **{
            name: puw.quantity(block[name].copy(), unit)
            for name, unit in _UNITS.items()
        },
    }


def evidence(block, n_atoms):
    """Bind canonical little-endian vectors and the complete mapping by content."""
    count = validate(block, n_atoms)
    digest = sha256(_SCHEMA.encode("ascii"))
    for name in ("atom_to_particle", *_UNITS):
        vector = block[name]
        digest.update(name.encode("ascii"))
        digest.update(vector.size.to_bytes(8, "little"))
        digest.update(
            vector.astype(vector.dtype.newbyteorder("<"), copy=False).tobytes()
        )
    return dict(
        n_particles=count,
        n_extra_particles=count - len(block["atom_to_particle"]),
        particle_parameters_sha256=digest.hexdigest(),
    )


def permute(domain, order):
    """Compose the atom map while retaining all particle rows in their original order."""
    block = domain._particle_parameters
    if block is not None:
        validate(block, len(order))
        block["atom_to_particle"] = block["atom_to_particle"][order].copy()
