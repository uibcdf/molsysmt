import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest


@arg_digest()
def get_shape_from_angles(box_angles, skip_digestion=False):
    """
    Classifying a box by its mean angles across structures.


    Parameters
    ----------
    box_angles : PyUnitWizard quantity
        Periodic box angles with shape `(n_structures, 3)` in angular units.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    str or None
        One angle-based label for the input, or None for absent angles.

    Notes
    -----
    The mean of each angle is compared with the standard angular signatures.
    Three mean right angles give ``'cubic'``, even for unequal edge lengths
    or when individual structures have different angles. Inspect each
    structure's lengths and angles to identify its geometry.

    Examples
    --------
    >>> import molsysmt as msm
    >>> box = msm.pbc.get_box_with_shape(shape="cubic", length="2 nm")
    >>> angles = msm.pbc.get_angles_from_box(box)
    >>> msm.pbc.get_shape_from_angles(angles)
    'cubic'

    .. versionadded:: 1.0.0
    """

    shape = None

    if box_angles is not None:
        alpha = box_angles[:, 0].mean()
        beta = box_angles[:, 1].mean()
        gamma = box_angles[:, 2].mean()

        alpha = puw.get_value(alpha, to_unit="degrees")
        beta = puw.get_value(beta, to_unit="degrees")
        gamma = puw.get_value(gamma, to_unit="degrees")

        if np.allclose([alpha, beta, gamma], [90.0, 90.0, 90.0]):
            shape = "cubic"
        elif np.allclose([alpha, beta, gamma], [70.52878, 109.471221, 70.52878]):
            shape = "truncated octahedral"
        elif np.allclose([alpha, beta, gamma], [60.0, 60.0, 90.0]):
            shape = "rhombic dodecahedral"
        else:
            shape = "triclinic"

    return shape
