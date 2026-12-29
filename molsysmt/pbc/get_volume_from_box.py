import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest


@arg_digest()
def get_volume_from_box(box):
    """
    Computing box volume from a box matrix.


    Parameters
    ----------
    box : quantity, numpy.ndarray or None
        Row vectors of shape (3, 3) or (n_structures, 3, 3). A plain array
        uses nanometers. Quantity arrays are converted to nanometers
        before the determinant is computed.

    Returns
    -------
    quantity or None
        Volume in cubic nanometers, or `None` if no box.

    Examples
    --------
    >>> import molsysmt as msm
    >>> box = msm.pbc.get_box_with_shape(shape="cubic", length="2 nm")
    >>> volume = msm.pbc.get_volume_from_box(box)
    >>> msm.pyunitwizard.get_value(volume, to_unit="nm**3").round(6).tolist()
    [8.0]

    .. versionadded:: 1.0.0
    """

    if box is not None:
        if isinstance(box, np.ndarray):
            units = puw.unit("nm")
            value = box
        else:
            units = puw.get_unit(box)
            value = puw.get_value(box)
        volume = np.linalg.det(value) * units**3
    else:
        volume = None

    return volume
