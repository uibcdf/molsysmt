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
