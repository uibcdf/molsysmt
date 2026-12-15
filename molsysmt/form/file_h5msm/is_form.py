import os
from pathlib import PosixPath

import h5py


def is_form(item):
    """
    Checking whether an item is an instance of form file:h5msm.


    Parameters
    ----------
    item : molecular system
        Argument item.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    output = False

    if isinstance(item, PosixPath):
        item = item.absolute().__str__()

    if isinstance(item, str):
        if item.endswith(".h5msm"):
            if os.path.isfile(item):
                from ._modular_query import current_queries

                readers = current_queries(item)
                if readers:
                    return readers[0].file.attrs.get("type") == "h5msm"
                with h5py.File(item, "r") as file:
                    if "type" in file.attrs:
                        output = file.attrs["type"] == "h5msm"

            else:
                output = True

    return output
