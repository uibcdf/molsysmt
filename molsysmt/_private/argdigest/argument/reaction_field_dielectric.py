"""Validate OpenMM's dimensionless reaction-field parameter."""

from math import isfinite
from numbers import Real

from molsysmt._private.smonitor import ArgumentError


def digest_reaction_field_dielectric(reaction_field_dielectric, caller=None):
    value = reaction_field_dielectric
    if value is None:
        return None
    if isinstance(value, Real) and not isinstance(value, bool):
        try:
            number = float(value)
        except OverflowError:
            pass
        else:
            if isfinite(number) and number > 0:
                return number
    raise ArgumentError(
        "reaction_field_dielectric",
        value=value,
        caller=caller,
        message="Supply a finite positive dimensionless real scalar or None.",
    )
