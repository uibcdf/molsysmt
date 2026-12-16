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
_PAIR_SCHEMA = "molsysmt.particle_parameters@2"
_PAIR_FIELDS = {"combining_rule", "exceptions"}
_EXCEPTION_UNITS = {
    "charge_product": "elementary_charge**2",
    "sigma": "nm",
    "epsilon": "kJ/mol",
}


def _validate_vectors(table, units, size=None):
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
            or (field not in ("charge", "charge_product") and np.any(vector < 0))
        ):
            raise ValueError(f"Invalid particle {field} vector.")
        size = vector.size
    return size


def _validate_exceptions(block, n_particles):
    rule = block["combining_rule"]
    if type(rule) is not str or rule not in ("lorentz-berthelot", "geometric"):
        raise ValueError("Use the lorentz-berthelot or geometric combining rule.")
    table = block["exceptions"]
    if type(table) is not dict or set(table) != {
        "particle_pairs",
        "units",
        *_EXCEPTION_UNITS,
    }:
        raise ValueError("Invalid mechanical exception table.")
    pairs = table["particle_pairs"]
    if (
        type(pairs) is not np.ndarray
        or pairs.dtype != np.int64
        or pairs.ndim != 2
        or pairs.shape[1] != 2
        or np.any(pairs < 0)
        or np.any(pairs >= n_particles)
        or np.any(pairs[:, 0] == pairs[:, 1])
        or len(np.unique(np.sort(pairs, axis=1), axis=0)) != len(pairs)
    ):
        raise ValueError(
            "Use distinct in-range particles and only one exception per unordered pair."
        )
    _validate_vectors(table, _EXCEPTION_UNITS, len(pairs))


def validate(block, n_atoms):
    """Check canonical arrays before accepting stored data or computing a digest."""
    if (
        type(block) is not dict
        or type(block.get("schema")) is not str
        or block["schema"] not in (_SCHEMA, _PAIR_SCHEMA)
    ):
        raise ValueError("Invalid particle parameter schema.")
    has_pairs = block["schema"] == _PAIR_SCHEMA
    fields = _FIELDS | {"schema", "units"}
    if set(block) != (fields | _PAIR_FIELDS if has_pairs else fields):
        raise ValueError("Invalid particle parameter fields.")
    size = _validate_vectors(block, _UNITS)
    if has_pairs:
        _validate_exceptions(block, size)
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


def _vectors(value, units):
    vectors = {}
    for name, unit in units.items():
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
        vectors[name] = vector.astype(np.float64)
    return vectors


def _exceptions(value, caller):
    from molsysmt._private.argdigest.non_bonded_pairs import pair_axis

    if type(value) is not dict or (
        value and set(value) != {"particle_pairs", *_EXCEPTION_UNITS}
    ):
        raise ValueError(
            "Supply exceptions as {} or particle_pairs with charge_product, sigma and epsilon quantities."
        )
    if not value:
        return dict(
            units=_EXCEPTION_UNITS.copy(),
            particle_pairs=np.empty((0, 2), dtype=np.int64),
            **{name: np.empty(0) for name in _EXCEPTION_UNITS},
        )
    pairs = pair_axis(value["particle_pairs"], "particle_parameters", caller)
    return dict(
        units=_EXCEPTION_UNITS.copy(),
        particle_pairs=np.asarray(pairs, dtype=np.int64).reshape(-1, 2),
        **_vectors(value, _EXCEPTION_UNITS),
    )


def normalize(value, n_atoms, caller):
    """Stage a full replacement without deriving mechanical charges from chemistry."""
    if value is None:
        return None
    try:
        has_pairs = type(value) is dict and "combining_rule" in value
        fields = _FIELDS | _PAIR_FIELDS if has_pairs else _FIELDS
        if type(value) is not dict or set(value) - {"particle_to_atom"} != fields:
            raise ValueError(
                "Supply atom_to_particle and mass, charge, sigma and epsilon quantities. Declare combining_rule and exceptions together."
            )
        for key in ("atom_to_particle", "particle_to_atom"):
            if key in value and (
                np.ma.isMaskedArray(value[key]) or np.ndim(value[key]) != 1
            ):
                raise ValueError(f"Supply a one-dimensional integer {key} map.")
        mapping = flat_axis(value["atom_to_particle"], "atom_to_particle", caller)
        block = dict(schema=_SCHEMA, units=_UNITS.copy(), atom_to_particle=mapping)
        block.update(_vectors(value, _UNITS))
        if has_pairs:
            block.update(
                schema=_PAIR_SCHEMA,
                combining_rule=value["combining_rule"],
                exceptions=_exceptions(value["exceptions"], caller),
            )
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
    values = {
        "atom_to_particle": block["atom_to_particle"].copy(),
        "particle_to_atom": _inverse(block),
        **{
            name: puw.quantity(block[name].copy(), unit)
            for name, unit in _UNITS.items()
        },
    }
    if block["schema"] == _PAIR_SCHEMA:
        table = block["exceptions"]
        values["combining_rule"] = block["combining_rule"]
        values["exceptions"] = dict(
            particle_pairs=table["particle_pairs"].copy(),
            **{
                name: puw.quantity(table[name].copy(), unit)
                for name, unit in _EXCEPTION_UNITS.items()
            },
        )
    return values


def _hash_vectors(digest, table, names):
    for name in names:
        vector = table[name]
        digest.update(name.encode("ascii"))
        digest.update(vector.size.to_bytes(8, "little"))
        digest.update(
            vector.astype(vector.dtype.newbyteorder("<"), copy=False).tobytes()
        )


def evidence(block, n_atoms):
    """Bind the rule, canonical little-endian vectors and complete mapping by content."""
    count = validate(block, n_atoms)
    digest = sha256(block["schema"].encode("ascii"))
    _hash_vectors(digest, block, ("atom_to_particle", *_UNITS))
    facts = {}
    if block["schema"] == _PAIR_SCHEMA:
        exceptions = block["exceptions"]
        rule = block["combining_rule"]
        digest.update(rule.encode("ascii"))
        _hash_vectors(digest, exceptions, ("particle_pairs", *_EXCEPTION_UNITS))
        facts.update(
            combining_rule=rule, n_exceptions=len(exceptions["particle_pairs"])
        )
    return dict(
        n_particles=count,
        n_extra_particles=count - len(block["atom_to_particle"]),
        particle_parameters_sha256=digest.hexdigest(),
        **facts,
    )


def permute(domain, order):
    """Compose the atom map while retaining all particle rows in their original order."""
    block = domain._particle_parameters
    if block is not None:
        validate(block, len(order))
        block["atom_to_particle"] = block["atom_to_particle"][order].copy()
