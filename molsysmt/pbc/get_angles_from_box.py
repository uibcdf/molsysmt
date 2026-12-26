from molsysmt import pyunitwizard as puw
from molsysmt._private import rust_backend as _kernels
from molsysmt._private.argdigest import arg_digest


@arg_digest()
def get_angles_from_box(box, skip_digestion=False):
    """
    Extracting box angles from a box matrix.


    Parameters
    ----------
    box : PyUnitWizard quantity
        Periodic box vectors with shape `(n_structures, 3, 3)` in units of length.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Angles (alpha, beta, gamma) in radians.

    Examples
    --------
    >>> import molsysmt as msm
    >>> import numpy as np
    >>> box = msm.pbc.get_box_with_shape(shape="cubic", length="2 nm")
    >>> angles = msm.pbc.get_angles_from_box(box)
    >>> np.allclose(msm.pyunitwizard.get_value(angles, to_unit="rad"), np.pi / 2)
    True

    .. versionadded:: 1.0.0
    """

    box_value, box_unit = puw.get_value_and_unit(box)
    import numpy as np

    angles = _kernels.get_angles_from_box(np.asarray(box_value, dtype=np.float64))
    angles = puw.quantity(angles.round(6), "radians")
    angles = puw.standardize(angles)

    return angles
