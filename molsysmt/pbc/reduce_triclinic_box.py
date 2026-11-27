"""Reduce an axis-aligned triclinic basis by integer row operations."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError

_CALLER = "molsysmt.pbc.reduce_triclinic_box"
_OPENMM_REFERENCE = {
    "id": "software:openmm:ba0aa236ac4d07241382869604c4d2ea58c4f3f5",
    "type": "software",
    "title": "OpenMM",
    "version": "ba0aa236ac4d07241382869604c4d2ea58c4f3f5",
    "url": (
        "https://github.com/openmm/openmm/blob/ba0aa236ac4d07241382869604c4d2ea58c4f3f5"
        "/wrappers/python/openmm/app/internal/unitcell.py#L81"
    ),
    "roles": ["reference_implementation"],
}


def _nearest_shear(components, edges):
    # The product of two such shifts and a third shift fit exactly in float64.
    with np.errstate(over="ignore"):
        shifts = np.rint(components / edges)
    if not np.isfinite(shifts).all() or np.any(np.abs(shifts) > 2**26):
        raise ArgumentError(
            "box",
            caller=_CALLER,
            message="The lattice shear exceeds the exact range supported for the basis and its inverse.",
        )
    return shifts.astype(np.int64)


@arg_digest()
def reduce_triclinic_box(box, *, return_report=False, skip_digestion=False):
    """Reducing an axis-aligned triclinic box by integer changes of basis.

    Parameters
    ----------
    box : quantity or numpy.ndarray
        Row-vector box of shape (3, 3) or (n_structures, 3, 3). A plain
        array is in nanometers. Each cell is lower triangular, with finite
        entries and a positive diagonal.
    return_report : bool, default=False
        Return the new box with the integer basis maps and method attribution.
    skip_digestion : bool, default=False
        Skip validation and normalization of the input arguments. The trusted
        input box is a float64 array in nm of shape (n_structures, 3, 3).

    Returns
    -------
    quantity or dict
        Length quantity of shape (n_structures, 3, 3) in the active
        PyUnitWizard standard. With return_report=True, the dictionary
        contains 'box' and 'report'. The report includes 'basis_transform'
        and 'inverse_basis_transform' as int64 arrays of the same shape.

    Raises
    ------
    ArgumentError
        If an input is absent, invalid, rotated out of the triangular
        convention, numerically singular, or cannot be reduced accurately.

    Notes
    -----
    The diagonal and Cartesian orientation are preserved. The reduced rows
    satisfy a_x >= 2*abs(b_x), a_x >= 2*abs(c_x) and b_y >= 2*abs(c_y).
    Integer shears use nearest-integer rounding with ties to even, in the
    order used by OpenMM's reducePeriodicBoxVectors. The arithmetic is
    carried out by MolSysMT in nanometers.

    With row vectors, B_new = T @ B_old and B_old = T_inverse @ B_new.
    The same Cartesian point or periodic translation is represented by
    f_new = f_old @ T_inverse, for fractional coordinates or integer image
    coefficients f. Use the maps before reusing saved fractions or images.
    A rotated system needs a coordinated rotation of its box and geometry.
    Rank is checked at float64 precision on each reduced box. Each shear
    is limited to 2**26 to keep both integer maps exactly representable.

    Examples
    --------
    >>> import numpy as np
    >>> import molsysmt as msm
    >>> box = np.array([[2., 0., 0.], [1.75, 1., 0.], [0., 0., 3.]])
    >>> result = msm.pbc.reduce_triclinic_box(box, return_report=True)
    >>> msm.pyunitwizard.get_value(result['box'], to_unit='nm')[0, 1].tolist()
    [-0.25, 1.0, 0.0]
    >>> result['report']['basis_transform'][0, 1].tolist()
    [-1, 1, 0]

    .. admonition:: User guide

       See :ref:`Tutorial_Reduce_triclinic_box`.

    .. versionadded:: 1.0.0
    """
    if (
        box is None
        or not np.isfinite(box).all()
        or np.any(np.triu(box, k=1) != 0.0)
        or np.any(np.diagonal(box, axis1=1, axis2=2) <= 0.0)
    ):
        raise ArgumentError(
            "box",
            caller=_CALLER,
            message="Supply finite lower-triangular boxes with positive diagonal entries. Rotate the system and box together if alignment is needed.",
        )

    reduced = box.copy()
    a, b, c = reduced[:, 0], reduced[:, 1], reduced[:, 2]
    cb = _nearest_shear(c[:, 1], b[:, 1])
    with np.errstate(over="ignore", invalid="ignore"):
        c -= cb[:, None] * b
    ca = _nearest_shear(c[:, 0], a[:, 0])
    ba = _nearest_shear(b[:, 0], a[:, 0])
    with np.errstate(over="ignore", invalid="ignore"):
        c -= ca[:, None] * a
        b -= ba[:, None] * a
    if (
        not np.isfinite(reduced).all()
        or np.any(np.abs(b[:, 0]) > a[:, 0] / 2)
        or np.any(np.abs(c[:, 0]) > a[:, 0] / 2)
        or np.any(np.abs(c[:, 1]) > b[:, 1] / 2)
    ):
        raise ArgumentError(
            "box",
            caller=_CALLER,
            message="The reduced tilt is outside the representable bounds.",
        )
    scale = np.max(np.abs(reduced), axis=(1, 2))
    if np.any(np.linalg.matrix_rank(reduced / scale[:, None, None]) < 3):
        raise ArgumentError(
            "box",
            caller=_CALLER,
            message="The reduced cell is singular at float64 precision.",
        )

    from molsysmt import _ackredit
    from molsysmt._private.scientific_attribution import result_attribution

    references = [_OPENMM_REFERENCE]
    context = {"method": "integer_shear"}
    with _ackredit.scope(_CALLER) as provider:
        _ackredit.credit(
            provider, references, _CALLER, contextual=True, context=context
        )

    output = puw.standardize(puw.quantity(reduced, "nm"))
    if not return_report:
        return output

    identity = np.broadcast_to(np.eye(3, dtype=np.int64), reduced.shape)
    transform, inverse = identity.copy(), identity.copy()
    transform[:, 1, 0], transform[:, 2, 0], transform[:, 2, 1] = -ba, -ca, -cb
    inverse[:, 1, 0], inverse[:, 2, 0], inverse[:, 2, 1] = ba, ca + cb * ba, cb
    return {
        "box": output,
        "report": {
            "basis_transform": transform,
            "inverse_basis_transform": inverse,
            "attribution": result_attribution(references, _CALLER, context),
        },
    }
