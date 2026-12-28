import types

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

form = "openmm.Topology"


def _box_quantity(item, structure_indices):
    """Select periodic box vectors in the units provided by OpenMM."""
    from molsysmt.basic._index_validation import validate_structure_indices

    if structure_indices is None:
        return None
    rows = validate_structure_indices(
        item, structure_indices, __name__, count_getter=lambda _: 1
    )
    box = item.getPeriodicBoxVectors()
    if box is None:
        return None
    unit = puw.get_unit(box)
    vectors = np.array(puw.get_value(box)).reshape(1, 3, 3)
    if not is_all(rows):
        vectors = vectors[rows]
    return vectors * unit


#######################################################################
#                 To be customized for each form                      #
#######################################################################

## From atom


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Reading the single periodic cell attached to an OpenMM topology.


    Parameters
    ----------
    item : openmm.Topology
        Inventory with optional periodic box vectors.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Read row zero once, repeatedly or with an empty selection.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Ordered vectors of shape (n_records, 3, 3) in nm by default,
        or None when the topology has no cell.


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
