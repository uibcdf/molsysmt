"""Field names, units and scalar checks shared by native mechanics and H5MSM."""

import numbers

import numpy as np

TEXT_SETTINGS = {
    "forcefield",
    "non_bonded_method",
    "constraints",
    "water_model",
    "implicit_solvent",
}
BOOLEAN_SETTINGS = {"dispersion_correction", "flexible_constraints", "rigid_water"}
NUMBER_SETTINGS = {"ewald_error_tolerance", "solute_dielectric", "solvent_dielectric"}
SETTING_UNITS = {
    "cutoff_distance": "nm",
    "switch_distance": "nm",
    "hydrogen_mass": "Da",
    "salt_concentration": "mole/liter",
    "kappa": "1/nm",
}
SETTINGS = TEXT_SETTINGS | BOOLEAN_SETTINGS | NUMBER_SETTINGS | set(SETTING_UNITS)
ATOM_UNITS = {
    "partial_charge": "elementary_charge",
    "formal_charge": "elementary_charge",
    "atom_ff_type": None,
}


MECHANICS_FORMS = {"molsysmt.MolecularMechanics", "molsysmt.MolecularMechanicsDict"}


def formal_charge_sources(forms):
    """Keep standalone mechanical annotations behind chemical charge providers."""
    from molsysmt.form import _dict_modules

    if len(forms) == 1 or MECHANICS_FORMS.isdisjoint(forms):
        return forms
    chemical = {
        form
        for form in forms
        if form not in MECHANICS_FORMS
        and _dict_modules[form].attributes.get("formal_charge")
    }
    return chemical or set(forms)


def atom_count(parameters):
    """Check that every supplied vector uses the same complete atom axis."""
    from molsysmt._private.smonitor import StructuralInconsistencyError

    sizes = set()
    for name in ATOM_UNITS:
        value = parameters.get(name)
        if value is not None:
            if isinstance(value, (str, bytes, dict)) or np.ndim(value) != 1:
                raise StructuralInconsistencyError(
                    reason=f"Expected one {name} entry per atom."
                )
            sizes.add(len(value))
    if len(sizes) > 1:
        raise StructuralInconsistencyError(
            reason="All mechanics vectors must use the same atom axis."
        )
    return next(iter(sizes), None)


def checked_positions(indices, size):
    """Validate the complete positional selection before indexing an atom vector."""
    from molsysmt._private.argdigest.argument._correspondence_axes import flat_axis
    from molsysmt._private.smonitor import ArgumentError

    caller = "molsysmt.MolecularMechanics"
    positions = flat_axis(indices, "atom_indices", caller)
    if positions is None or np.any(positions >= size):
        raise ArgumentError("atom_indices", value=indices, caller=caller)
    return positions


def assign_atom_data(item, name, indices, value, *, parent_size=None):
    """Apply an axis-bound edit to a mechanical domain or dictionary."""
    from molsysmt.native.molecular_mechanics_dict import (
        MolecularMechanicsDict,
        _decode_mechanics,
        _encode_mechanics,
    )

    typed = isinstance(item, MolecularMechanicsDict)
    staged = _decode_mechanics(item) if typed else item
    if name == "particle_parameters":
        from molsysmt._private.smonitor import ArgumentError
        from molsysmt.native._particle_parameters import normalize

        if isinstance(staged, dict):
            raise ArgumentError(
                name,
                caller="molsysmt.set",
                message="Upgrade to format_version='1.0' before attaching particles.",
            )
        count = staged._atom_count() if parent_size is None else parent_size
        staged._particle_parameters = normalize(value, count, "molsysmt.set")
    else:
        assign_vector(staged, name, indices, value, parent_size=parent_size)
    if typed:
        item.data = _encode_mechanics(staged).data


def assign_vector(item, name, indices, value, *, parent_size=None):
    """Validate a replacement on the existing or supplied parent atom axis."""
    from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
    from molsysmt._private.variables import is_all
    from molsysmt.native.molecular_mechanics import _normalize_parameter

    is_dict = isinstance(item, dict)
    if is_dict:
        size = atom_count(item)
    else:
        size = item._atom_count()
    if parent_size is not None:
        if size is not None and size != parent_size:
            raise StructuralInconsistencyError(
                reason="Mechanical editing requires a consistent MolSys atom axis."
            )
        size = parent_size
    caller = "molsysmt.set"
    if is_all(indices):
        updated = _normalize_parameter(name, value, size, caller)
    else:
        if len(indices) == 0:
            return
        if size is None or value is None:
            raise ArgumentError(
                "atom_indices",
                caller=caller,
                message="A partial edit requires an existing atom axis and supplied values.",
            )
        positions = checked_positions(indices, size)
        incoming = _normalize_parameter(name, value, len(positions), caller)
        previous = item.get(name) if is_dict else getattr(item, name)
        updated = _normalize_parameter(
            name,
            previous if previous is not None else np.full(size, None),
            size,
            caller,
        )
        updated[positions] = incoming
    if is_dict:
        item[name] = (
            None if updated is None else updated.to_numpy(dtype=object, na_value=None)
        )
    else:
        item._store_atom_column(name, updated)


def take_vector(value, positions):
    """Gather positions in caller order without interpreting pandas labels."""
    if isinstance(value, (list, tuple)):
        return type(value)(value[index] for index in positions)
    if hasattr(value, "iloc"):
        return value.iloc[positions].reset_index(drop=True)
    return value[positions]


def validate_setting(name, value):
    """Require an explicit scalar of the declared type and physical dimension."""
    from molsysmt import pyunitwizard as puw

    if value is None:
        return
    if name in TEXT_SETTINGS:
        valid = isinstance(value, str)
    elif name in BOOLEAN_SETTINGS:
        valid = isinstance(value, (bool, np.bool_))
    elif name in NUMBER_SETTINGS:
        valid = isinstance(value, numbers.Real) and not isinstance(
            value, (bool, np.bool_)
        )
        if valid:
            try:
                valid = bool(np.isfinite(value))
            except TypeError:
                valid = False
    else:
        unit = SETTING_UNITS[name]
        valid = not isinstance(
            value, (str, bool, numbers.Number, np.ndarray)
        ) and puw.is_quantity(value)
        if valid:
            valid = puw.get_dimensionality(value) == puw.get_dimensionality(
                puw.quantity(1.0, unit)
            )
        if valid:
            magnitude = np.asarray(puw.get_value(value, to_unit=unit))
            valid = (
                magnitude.shape == ()
                and magnitude.dtype.kind in "iuf"
                and bool(np.isfinite(magnitude))
            )
    if not valid:
        raise ValueError(
            f"Unsupported mechanics setting {name!r}: explicit scalar type and units are required."
        )
