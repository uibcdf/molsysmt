from pathlib import PurePath

import numpy as np

from molsysmt import pyunitwizard as puw


def is_form(item):
    """
    Checking whether an item is an instance of form XYZ.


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

    # An XYZ item is an array of coordinates carrying a unit. A string never is: '3 nm' is
    # a valid quantity for PyUnitWizard, so `is_quantity` hands it to pint to parse, and
    # `get_form` asks every detector in turn -- which made detecting the form of a file
    # path pay for a failed unit parse. Rule it out before asking.
    if isinstance(item, (str, PurePath)):
        return output

    if puw.is_quantity(item):
        # A device-backed length quantity belongs to the CuPy adapter.
        if type(getattr(item, "magnitude", item)).__module__.split(".")[0] == "cupy":
            return False
        if puw.are_compatible(item, puw.unit("nm")):
            shape = np.shape(item)

            if len(shape) == 3 and shape[-1] == 3:
                output = True
            elif len(shape) == 2 and shape[-1] == 3:
                output = True
            elif len(shape) == 1 and shape[-1] == 3:
                output = True

    return output
