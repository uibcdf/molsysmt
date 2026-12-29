import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest


@arg_digest()
def get_volume_from_lengths_and_angles(box_lengths, box_angles):
    """
    Computing box volume from lengths and angles.


    Parameters
    ----------
    box_lengths : quantity or numpy.ndarray
        Edge lengths of shape (3,) or (n_structures, 3). A plain array
        uses nanometers. A quantity array must have units of length.
    box_angles : PyUnitWizard quantity
        Periodic box angles with shape `(n_structures, 3)` in angular units.

    Returns
    -------
    quantity
        Volume following the active PyUnitWizard length-cubed standard.

    Raises
    ------
    ArgumentError
        If lengths are nonpositive/nonfinite, angles cannot define an
        independent cell, or float64 cannot resolve a finite positive volume.


    Notes
    -----
    The volume is evaluated directly as

    ``abc * sqrt(1 + 2 cos(alpha) cos(beta) cos(gamma)
    - cos(alpha)**2 - cos(beta)**2 - cos(gamma)**2)``.

    This avoids propagating the six-decimal matrix rounding performed by
    :func:`molsysmt.pbc.get_box_from_lengths_and_angles`.
    Both routes require positive finite lengths and compatible angles: each
    angle lies strictly between zero and pi, the strict triangle inequalities
    hold, and their sum is below two pi. This route checks float64 volume
    representability without imposing the matrix factory's nm rounding.


    See Also
    --------
    :func:`molsysmt.pbc.get_volume_from_box`
        Computing the volume from a box matrix.


    Examples
    --------
    Computing the volume of a triclinic box with a 60-degree gamma angle:

    >>> import numpy as np
    >>> import molsysmt as msm
    >>> lengths = [[2.0, 2.0, 3.0]] * msm.pyunitwizard.unit('nm')
    >>> angles = [[90.0, 90.0, 60.0]] * msm.pyunitwizard.unit('degrees')
    >>> volume = msm.pbc.get_volume_from_lengths_and_angles(lengths, angles)
    >>> value = msm.pyunitwizard.get_value(volume, to_unit='nm**3')
    >>> np.testing.assert_allclose(value, [6.0 * np.sqrt(3.0)], atol=1.0e-12)


    .. admonition:: User guide

       See the User Guide tutorial for a worked example:
       :func:`molsysmt.pbc.get_volume_from_lengths_and_angles`.

    .. versionadded:: 1.0.0
    """

    if isinstance(box_lengths, np.ndarray):
        length_unit = puw.unit("nm")
        lengths = np.asarray(box_lengths, dtype=np.float64)
    else:
        lengths, length_unit = puw.get_value_and_unit(box_lengths)
        lengths = np.asarray(lengths, dtype=np.float64)

    angles = puw.get_value(box_angles, to_unit="radians")
    angles = np.asarray(angles, dtype=np.float64)
    from molsysmt._private.smonitor import ArgumentError

    from ._cell_domain import validate_angles, validate_lengths

    caller = "molsysmt.pbc.get_volume_from_lengths_and_angles"
    validate_lengths(lengths, caller=caller)
    validate_angles(angles, caller=caller)

    cosines = np.cos(angles)
    radicand = (
        1.0
        + 2.0 * cosines[..., 0] * cosines[..., 1] * cosines[..., 2]
        - np.sum(cosines**2, axis=-1)
    )
    if np.any(radicand <= 0) or not np.isfinite(radicand).all():
        raise ArgumentError(
            "box_angles",
            caller=caller,
            message="box_angles do not resolve a positive Gram determinant at float64 precision.",
        )
    with np.errstate(over="ignore", invalid="ignore"):
        volume = np.prod(lengths, axis=-1) * np.sqrt(radicand)
    if np.any(volume <= 0) or not np.isfinite(volume).all():
        raise ArgumentError(
            "box_lengths",
            caller=caller,
            message="box_lengths do not resolve a finite positive volume at float64 precision.",
        )

    return puw.standardize(puw.quantity(volume, length_unit**3))
