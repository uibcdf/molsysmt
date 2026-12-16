"""Read working values without decoding saved sets and stage validated writes."""

from copy import deepcopy

from molsysmt._private.mechanics_parameters import (
    ATOM_UNITS,
    assign_vector,
    atom_count,
    validate_setting,
)
from molsysmt.native.molecular_mechanics_dict import (
    MolecularMechanicsDict,
    _decode_mechanics,
    _encode_mechanics,
    _header,
)


def size(item):
    return (
        _header(item) if isinstance(item, MolecularMechanicsDict) else atom_count(item)
    )


def read(item, name):
    if not isinstance(item, MolecularMechanicsDict):
        return item.get(name)
    count = _header(item)
    if name == "n_parameter_sets":
        return len(item.data["parameter_sets"])
    if name in {"n_particles", "particle_parameters"}:
        from molsysmt.native._particle_parameters import public_values, validate

        if "particle_parameters" not in item.data:
            return None
        block = item.data["particle_parameters"]
        size = validate(block, count)
        return size if name == "n_particles" else public_values(block)
    if name in ATOM_UNITS:
        from molsysmt._private.mechanics_payload import _read_table

        table = _read_table(item.data["atoms_ff"], count)
        if table is None or name not in table or table[name].isna().all():
            return None
        return table[name].to_numpy(dtype=object, copy=True)
    value = item.data["settings"][name]
    validate_setting(name, value)
    return deepcopy(value)


def assign(item, name, value, indices="all"):
    from molsysmt.native.molecular_mechanics import _normalize_parameter

    typed = isinstance(item, MolecularMechanicsDict)
    staged = _decode_mechanics(item) if typed else item
    if name == "particle_parameters":
        if not typed:
            from molsysmt._private.smonitor import ArgumentError

            raise ArgumentError(
                name,
                caller="molsysmt.set",
                message="Upgrade to format_version='1.0' before attaching particles.",
            )
        staged.particle_parameters = value
    elif name in ATOM_UNITS:
        assign_vector(staged, name, indices, value)
    elif typed:
        setattr(staged, name, _normalize_parameter(name, value, None, "molsysmt.set"))
    else:
        staged[name] = value
    if typed:
        item.data = _encode_mechanics(staged).data
