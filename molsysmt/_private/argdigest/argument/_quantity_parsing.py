from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError


def charge_magnitude(quantity, *, to_elementary=True):
    """Check the original magnitude before scaling can turn booleans into numbers."""
    from numbers import Real

    import numpy as np

    raw = puw.get_value(quantity)
    values = np.asanyarray(
        raw, dtype=object if isinstance(raw, (list, tuple)) else None
    )
    numeric = values.dtype.kind in "iuf"
    if values.dtype.kind == "O":
        numeric = all(
            isinstance(v, Real) and not isinstance(v, (bool, np.bool_))
            for v in values.flat
        )
    if np.ma.isMaskedArray(values) or not numeric:
        raise ValueError("Supply unmasked numeric charge magnitudes.")
    if not to_elementary:
        return raw
    converted = puw.get_value(quantity, to_unit="elementary_charge")
    if np.ma.isMaskedArray(converted):
        raise ValueError("Supply unmasked numeric charge magnitudes.")
    return converted


def parse_quantity_string(argument, value, caller=None):
    """Parse a string into a quantity, refusing at the boundary when it does not parse.

    Without this, an unparseable string leaves the digester as the unit registry's own
    exception, so the same class of bad input reaches the caller as two different
    exception types depending on whether it was written as a string or as a bare number,
    and the one that escapes names pint rather than the argument.
    """

    try:
        return puw.parse.parse(value)
    except Exception as error:
        raise ArgumentError(
            argument, value=value, caller=caller, cause=error
        ) from error
