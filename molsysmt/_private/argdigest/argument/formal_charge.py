import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError

functions_where_boolean = (
    "molsysmt.basic.get.get",
    "molsysmt.basic.compare.compare",
    "molsysmt.basic.iterator.__init__",
    ".iterators.__init__",
)


def digest_formal_charge(formal_charge, caller=None):

    # Imported here, not at module level: ArgDigest loads every digester in this
    # package when it initializes, so a top-level import made any digested call pay
    # for a heavy library that most calls never need.
    import pandas as pd

    if caller is not None:
        if caller.endswith(functions_where_boolean):
            if isinstance(formal_charge, bool):
                return formal_charge
            else:
                raise ArgumentError(
                    "formal_charge", value=formal_charge, caller=caller, message=None
                )

    if formal_charge is None or formal_charge is pd.NA:
        return None

    if np.ma.isMaskedArray(formal_charge):
        raise ArgumentError("formal_charge", value=formal_charge, caller=caller)

    if isinstance(formal_charge, (int, np.integer)):
        if (
            not isinstance(formal_charge, (bool, np.bool_))
            and -32768 <= int(formal_charge) <= 32767
        ):
            return int(formal_charge)
        raise ArgumentError("formal_charge", value=formal_charge, caller=caller)

    if isinstance(formal_charge, (list, tuple, np.ndarray)):
        value = np.asarray(formal_charge, dtype=object)
        if value.ndim == 1 and all(
            entry is None
            or entry is pd.NA
            or isinstance(entry, (int, np.integer))
            and not isinstance(entry, bool)
            for entry in value
        ):
            if any(
                entry is not None
                and entry is not pd.NA
                and not -32768 <= int(entry) <= 32767
                for entry in value
            ):
                raise ArgumentError("formal_charge", value=formal_charge, caller=caller)
            if any(entry is None or entry is pd.NA for entry in value):
                return value.tolist()
            return value.astype(np.int16)
        raise ArgumentError(
            "formal_charge", value=formal_charge, caller=caller, message=None
        )

    if not puw.is_quantity(formal_charge):
        raise ArgumentError("formal_charge", value=formal_charge, caller=caller)

    from molsysmt._private.argdigest.argument._quantity_parsing import charge_magnitude

    try:
        value = charge_magnitude(formal_charge, to_elementary=False)
    except (TypeError, ValueError, OverflowError) as error:
        raise ArgumentError(
            "formal_charge", value=formal_charge, caller=caller, cause=error
        ) from error
    unit = puw.get_unit(formal_charge)

    if not puw.check(unit, dimensionality={"[T]": 1, "[A]": 1}):
        raise ArgumentError(
            "formal_charge", value=formal_charge, caller=caller, message=None
        )

    if not isinstance(value, np.ndarray):
        value = np.array(value)

    shape = value.shape

    if len(shape) == 1:
        return puw.standardize(puw.quantity(value, unit))

    raise ArgumentError(
        "formal_charge", value=formal_charge, caller=caller, message=None
    )
