"""One complete mechanical particle axis with an explicit atom injection."""

from hashlib import sha256

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest.argument._correspondence_axes import flat_axis
from molsysmt._private.smonitor import ArgumentError

from . import _bonded_terms, _particle_geometry
from ._mechanical_vectors import hash_vectors, normalize_vectors, validate_vectors

_SCHEMA = "molsysmt.particle_parameters@1"
_PAIR_SCHEMA = "molsysmt.particle_parameters@2"
_BONDED_SCHEMA = "molsysmt.particle_parameters@3"
_GEOMETRY_SCHEMA = "molsysmt.particle_parameters@4"
_UNITS = {
    "mass": "Da",
    "charge": "elementary_charge",
    "sigma": "nm",
    "epsilon": "kJ/mol",
}
_FIELDS = {"atom_to_particle", *_UNITS}
_PAIR_FIELDS = {"combining_rule", "exceptions"}
_EXCEPTION_UNITS = {
    "charge_product": "elementary_charge**2",
    "sigma": "nm",
    "epsilon": "kJ/mol",
}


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
    validate_vectors(table, _EXCEPTION_UNITS, len(pairs), signed=("charge_product",))


def _layout(value):
    """Select the earliest schema that can carry every declared term."""
    families = _bonded_terms.FAMILIES.keys() & value.keys()
    has_pairs = "combining_rule" in value
    fields = _FIELDS | families
    if has_pairs:
        fields |= _PAIR_FIELDS
    geometry = _particle_geometry.FIELDS & value.keys()
    if geometry:
        return _GEOMETRY_SCHEMA, fields | geometry
    if families:
        return _BONDED_SCHEMA, fields
    return (_PAIR_SCHEMA if has_pairs else _SCHEMA), fields


def validate(block, n_atoms):
    """Check canonical arrays before accepting stored data or computing a digest."""
    if (
        type(block) is not dict
        or type(block.get("schema")) is not str
        or block["schema"]
        not in (_SCHEMA, _PAIR_SCHEMA, _BONDED_SCHEMA, _GEOMETRY_SCHEMA)
    ):
        raise ValueError("Invalid particle parameter schema.")
    schema, fields = _layout(block)
    if block["schema"] != schema or set(block) != fields | {"schema", "units"}:
        raise ValueError("Invalid particle parameter fields.")
    size = validate_vectors(block, _UNITS, signed=("charge",))
    if "combining_rule" in block:
        _validate_exceptions(block, size)
    for name in _bonded_terms.FAMILIES:
        if name in block:
            _bonded_terms.validate(name, block[name], size)
    _particle_geometry.validate(block)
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
        **normalize_vectors(value, _EXCEPTION_UNITS),
    )


def normalize(value, n_atoms, caller):
    """Stage a full replacement without deriving mechanical charges from chemistry."""
    if value is None:
        return None
    try:
        if type(value) is not dict:
            raise ValueError("Supply particle_parameters as a dictionary.")
        schema, fields = _layout(value)
        if set(value) - {"particle_to_atom"} != fields:
            raise ValueError(
                "Supply atom_to_particle and mass, charge, sigma and epsilon quantities. "
                "Declare combining_rule and exceptions together. Optional bonded tables "
                "are harmonic_bonds, harmonic_angles and periodic_torsions. "
                "Supply distance_constraints and virtual_sites independently."
            )
        for key in ("atom_to_particle", "particle_to_atom"):
            if key in value and (
                np.ma.isMaskedArray(value[key]) or np.ndim(value[key]) != 1
            ):
                raise ValueError(f"Supply a one-dimensional integer {key} map.")
        mapping = flat_axis(value["atom_to_particle"], "atom_to_particle", caller)
        block = dict(schema=schema, units=_UNITS.copy(), atom_to_particle=mapping)
        block.update(normalize_vectors(value, _UNITS))
        if "combining_rule" in value:
            block.update(
                combining_rule=value["combining_rule"],
                exceptions=_exceptions(value["exceptions"], caller),
            )
        for name in _bonded_terms.FAMILIES:
            if name in value:
                block[name] = _bonded_terms.normalize(name, value[name], caller)
        _particle_geometry.normalize(value, block, caller)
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
    if "combining_rule" in block:
        table = block["exceptions"]
        values["combining_rule"] = block["combining_rule"]
        values["exceptions"] = dict(
            particle_pairs=table["particle_pairs"].copy(),
            **{
                name: puw.quantity(table[name].copy(), unit)
                for name, unit in _EXCEPTION_UNITS.items()
            },
        )
    for name in _bonded_terms.FAMILIES:
        if name in block:
            values[name] = _bonded_terms.public_values(name, block[name])
    _particle_geometry.public_values(block, values)
    return values


def working_table(model):
    """Borrow the working table and its atom count without decoding saved sets."""
    from .molecular_mechanics_dict import MolecularMechanicsDict, _header
    from .molsys import MolSys

    if isinstance(model, MolecularMechanicsDict):
        count = _header(model)
        block = model.data.get("particle_parameters")
        if block is None and "particle_parameters" in model.data:
            raise ValueError("Invalid null particle table in MolecularMechanicsDict.")
        return count, block
    if isinstance(model, MolSys):
        return model._get_n_atoms(), getattr(
            model.molecular_mechanics, "_particle_parameters", None
        )
    return model._atom_count(), model._particle_parameters


def evidence(block, n_atoms):
    """Bind the rule, canonical little-endian vectors and complete mapping by content."""
    count = validate(block, n_atoms)
    digest = sha256(block["schema"].encode("ascii"))
    hash_vectors(digest, block, ("atom_to_particle", *_UNITS))
    facts = {}
    if "combining_rule" in block:
        exceptions = block["exceptions"]
        rule = block["combining_rule"]
        digest.update(rule.encode("ascii"))
        hash_vectors(digest, exceptions, ("particle_pairs", *_EXCEPTION_UNITS))
        facts.update(
            combining_rule=rule, n_exceptions=len(exceptions["particle_pairs"])
        )
    for name in _bonded_terms.FAMILIES:
        if name in block:
            _bonded_terms.update_evidence(digest, facts, name, block[name])
    _particle_geometry.update_evidence(digest, facts, block)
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
