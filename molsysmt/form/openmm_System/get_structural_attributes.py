"""Read the default box of a static OpenMM particle model."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

__all__ = ["get_box_from_system"]


@arg_digest(form="openmm.System")
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """Reading default periodic box vectors from an OpenMM System.

    Parameters
    ----------
    item : openmm.System
        Engine particle and force model.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions in the single default box record. Only zero can be repeated.
    skip_digestion : bool, default=False
        Skip validation for an already normalized request.

    Returns
    -------
    quantity or None
        Vectors as rows with shape (n_records, 3, 3), in nm by default.
        These are the defaults for new contexts. They do not indicate
        whether the system uses a periodic force.

    .. versionadded:: 1.0.0
    """
    from molsysmt.basic._index_validation import validate_structure_indices

    if structure_indices is None:
        return None
    rows = validate_structure_indices(
        item, structure_indices, __name__, count_getter=lambda _: 1
    )
    # The System API returns three independently unit-bearing Vec3 rows.
    vectors = np.asarray(
        [
            puw.get_value(vector, to_unit="nm")
            for vector in item.getDefaultPeriodicBoxVectors()
        ],
        dtype=float,
    )[None, :, :]
    if not is_all(rows):
        vectors = vectors[rows]
    return puw.quantity(vectors, "nm", standardized=True)
