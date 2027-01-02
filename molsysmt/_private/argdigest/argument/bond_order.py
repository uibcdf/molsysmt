import numpy as np
from argdigest.core.caller import caller_matches

from molsysmt._private.smonitor import ArgumentError


def digest_bond_order(bond_order, caller=None):

    # Imported here, not at module level: ArgDigest loads every digester in this
    # package when it initializes, so a top-level import made any digested call pay
    # for a heavy library that most calls never need.
    import pandas as pd

    if caller_matches(caller, "add_bond"):
        if bond_order is None:
            return None
        if isinstance(bond_order, (str, int, float, np.integer, np.floating)):
            return str(bond_order)

    if caller and caller.endswith(
        (
            "molsysmt.basic.get.get",
            "molsysmt.basic.compare.compare",
            "molsysmt.basic.iterator.__init__",
            "iterators.__init__",
        )
    ):
        if isinstance(bond_order, bool):
            return bond_order
    elif caller == "molsysmt.basic.set.set":
        if bond_order is None or bond_order is pd.NA:
            return bond_order
        values = [bond_order] if np.isscalar(bond_order) else list(bond_order)
        if all(
            value is None
            or value is pd.NA
            or (
                isinstance(value, (int, np.integer))
                and not isinstance(value, (bool, np.bool_))
                and 0 <= int(value) <= 255
            )
            for value in values
        ):
            normalized = [
                value if value is None or value is pd.NA else int(value)
                for value in values
            ]
            return normalized[0] if np.isscalar(bond_order) else normalized

    raise ArgumentError("bond_order", value=bond_order, caller=caller, message=None)
