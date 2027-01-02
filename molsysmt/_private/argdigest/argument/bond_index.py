import numpy as np

from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all


def digest_bond_index(bond_index, caller=None):

    if caller and caller.endswith(
        (
            "molsysmt.basic.get.get",
            "molsysmt.basic.compare.compare",
            "molsysmt.basic.iterator.__init__",
            "iterators.__init__",
        )
    ):
        if isinstance(bond_index, bool):
            return bond_index
    elif caller == "molsysmt.basic.select.select":
        if isinstance(bond_index, (int, np.integer, list, tuple, np.ndarray)):
            return bond_index
        elif is_all(bond_index):
            return bond_index

    raise ArgumentError("bond_index", value=bond_index, caller=caller, message=None)
