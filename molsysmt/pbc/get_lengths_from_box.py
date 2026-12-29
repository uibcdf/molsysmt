import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private import rust_backend as _kernels
from molsysmt._private.argdigest import arg_digest


@arg_digest()
def get_lengths_from_box(box, skip_digestion=False):
    """
    Extracting box edge lengths from a box matrix.


    Parameters
    ----------
    box : quantity or numpy.ndarray
        Row vectors of shape (3, 3) or (n_structures, 3, 3). A plain array
        uses nanometers. A quantity array must have units of length.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Edge lengths (a, b, c) in the active standard length unit.

    Examples
    --------
    >>> import molsysmt as msm
    >>> box = msm.pbc.get_box_with_shape(shape="cubic", length="2 nm")
    >>> lengths = msm.pbc.get_lengths_from_box(box)
    >>> msm.pyunitwizard.get_value(lengths, to_unit="nm").tolist()
    [[2.0, 2.0, 2.0]]

    .. versionadded:: 1.0.0
    """

    if isinstance(box, np.ndarray):
        box_value = box
        box_unit = puw.unit("nm")
    else:
        box_value, box_unit = puw.get_value_and_unit(box)
    lengths_value = _kernels.get_lengths_from_box(
        np.asarray(box_value, dtype=np.float64)
    )
    lengths = puw.quantity(lengths_value.round(6), box_unit)
    lengths = puw.standardize(lengths)

    return lengths
