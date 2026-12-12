"""Circular statistics for one periodic angular observable."""

from math import atan2, fsum, hypot, pi

import numpy as np
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.circular_statistics import DIGEST_OPTIONS
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

_CALLER = "molsysmt.structure.get_circular_statistics"
_ZERO_TOLERANCE = 1e-12


@signal(tags=["api", "structure"])
@recorded_call(_CALLER, "circular_statistics")
@arg_digest(**DIGEST_OPTIONS)
def get_circular_statistics(
    angles, weights=None, *, skip_digestion=False, return_recorda=False
):
    """Summarizing a periodic angular series by its mean direction and concentration.

    Parameters
    ----------
    angles : quantity
        One observable in degrees or radians. Supply a scalar, a vector or a
        single column of shape (n_structures, 1). NaN marks a missing observation.
    weights : list, tuple, numpy.ndarray or None, default=None
        One finite, non-negative, unit-free weight per supplied observation,
        including missing positions. None assigns each observation weight one.
    skip_digestion : bool, default=False
        Skip validation for internal calls with a pair of a float64 radians
        vector and its source unit name, and validated weights.
    return_recorda : bool, default=False
        Return the result and the Recorda operation view together.

    Returns
    -------
    dict
        The mean direction is an angular quantity in the active PyUnitWizard
        standard, or None when undefined. The dimensionless resultant length
        ranges from zero to one and is None without positive weight. Counts,
        weight sum, tolerance and status accompany both values.

    Raises
    ------
    ArgumentError
        If the angular unit, shape or values are invalid, or if the weights
        are invalid, misaligned or have an unrepresentable effective sum.

    Notes
    -----
    The weighted mean of the unit vectors has length ``resultant_length``
    and signed argument ``mean_direction`` in (-pi, pi] radians or equivalent.
    ``n_samples`` counts every position, ``n_valid`` counts finite angles and
    ``n_used`` counts finite angles with positive weight. Their ``weight_sum``
    is the denominator. The status is ``no_valid_samples`` for an empty or
    all-missing series, ``zero_weight`` for zero total weight on valid angles,
    ``undefined_direction`` for a length at or below 1e-12 and ``evaluated``
    otherwise. A direction with low concentration can be unrepresentative of
    individual conformations.

    See Also
    --------
    molsysmt.structure.get_dihedral_angles

    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt import pyunitwizard as puw
    >>> result = msm.structure.get_circular_statistics(puw.quantity([179, -179], "degrees"))
    >>> round(float(puw.get_value(result["mean_direction"], to_unit="degrees")), 6)
    180.0
    >>> result["n_used"], round(result["resultant_length"], 6)
    (2, 0.999848)

    .. admonition:: User guide

       See :ref:`Tutorial_Get_circular_statistics` for weighted torsion series.

    .. versionadded:: Unreleased
    """
    from molsysmt import pyunitwizard as puw

    radians, source_unit = angles
    if weights is not None and weights.shape != radians.shape:
        raise ArgumentError(
            "weights",
            caller=_CALLER,
            message="Supply one weight per angle before dropping missing values.",
        )
    valid = np.isfinite(radians)
    used = valid if weights is None else valid & (weights > 0)
    n_valid = int(valid.sum())
    n_used = int(used.sum())
    direction = length = None
    denominator = float(n_used)
    status = "zero_weight" if n_valid else "no_valid_samples"
    if n_used:
        values = radians[used]
        x, y = np.cos(values), np.sin(values)
        if weights is not None:
            effective = weights[used]
            try:
                denominator = fsum(effective)
            except OverflowError as error:
                raise ArgumentError(
                    "weights",
                    caller=_CALLER,
                    message="Rescale weights to keep their sum finite.",
                ) from error
            # Normalize before multiplying to preserve very small weight scales.
            normalized = effective / denominator
            x *= normalized
            y *= normalized
        x_mean, y_mean = fsum(x), fsum(y)
        if weights is None:
            x_mean /= denominator
            y_mean /= denominator
        length = min(1.0, hypot(x_mean, y_mean))
        status = "undefined_direction"
        if length > _ZERO_TOLERANCE:
            phase = atan2(y_mean, x_mean)
            direction = puw.standardize(
                puw.quantity(pi if phase == -pi else phase, "radians")
            )
            status = "evaluated"

    report = {
        "status": status,
        "mean_direction": direction,
        "resultant_length": length,
        "n_samples": len(radians),
        "n_valid": n_valid,
        "n_missing": len(radians) - n_valid,
        "n_used": n_used,
        "weight_sum": denominator,
        "weighted": weights is not None,
        "zero_tolerance": _ZERO_TOLERANCE,
    }
    if captures_outputs():
        facts = dict(report)
        if direction is not None:
            facts["mean_direction"] = puw.QuantityRecord.from_quantity(
                direction, field="circular_statistics.mean_direction"
            ).to_dict()
        record_execution(
            "circular_statistics",
            method="mean_unit_vector",
            source_unit=source_unit,
            **facts,
        )
    return report
