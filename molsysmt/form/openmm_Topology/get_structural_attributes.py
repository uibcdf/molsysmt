import types

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

form = "openmm.Topology"


def _box_quantity(item, structure_indices):
    """Select periodic box vectors in the units provided by OpenMM."""
    if structure_indices is None:
        return None
    box = item.getPeriodicBoxVectors()
    if box is None:
        return None
    unit = puw.get_unit(box)
    vectors = np.array(puw.get_value(box)).reshape(1, 3, 3)
    if not is_all(structure_indices):
        vectors = vectors[structure_indices]
    return vectors * unit


#######################################################################
#                 To be customized for each form                      #
#######################################################################

## From atom


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box from system in form openmm.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    box = _box_quantity(item, structure_indices)
    return None if box is None else puw.standardize(box)


# List of functions to be imported


__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
