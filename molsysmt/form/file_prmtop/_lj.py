"""Check whether all stored AMBER 12–6 pairs can use ordinary particle mixing."""

import re

import numpy as np

# Binary64 arithmetic and the second-order terms in the E16.8 error bound.
_ROUNDOFF = 64 * np.finfo(float).eps


def _relative_rounding(values, fmt):
    """Return half a last-place unit relative to each positive coefficient."""
    # LEaP writes one significant digit before the decimal point. Never
    # relax the budget for a coarser or unidentified format.
    parsed = re.fullmatch(r"\d*E\d+\.(\d+)", fmt.strip(), re.IGNORECASE)
    if parsed is None or (digits := int(parsed[1])) < 8:
        return np.zeros_like(values)
    positive = values > 0
    x = values[positive]
    result = np.zeros_like(values)
    result[positive] = 0.5 * 10.0 ** (np.floor(np.log10(x)) - digits) / x
    return result


def _comparison(observed, predicted, limit):
    """Keep only the largest relative error and the most limiting pair."""
    if (
        predicted.shape != observed.shape
        or not np.all(np.isfinite(predicted))
        or (predicted < 0).any()
        or not np.array_equal(predicted > 0, observed > 0)
    ):
        raise ValueError(
            "AMBER mixing lost a nonzero coefficient or introduced a new term."
        )
    if not observed.any():
        return dict(max_relative_error=0.0, max_error_fraction=0.0, amber_type_ids=None)
    errors = np.divide(
        np.abs(predicted - observed),
        observed,
        out=np.zeros_like(observed),
        where=observed > 0,
    )
    fractions = np.where(observed > 0, errors / limit, -1.0)
    worst = np.unravel_index(np.argmax(fractions), fractions.shape)
    return dict(
        max_relative_error=float(errors.max()),
        max_error_fraction=float(fractions[worst]),
        amber_type_ids=[int(i) + 1 for i in worst],
    )


def _check_mixed(observed, predicted, sigma, power, fmt, diagonal_errors):
    """Propagate diagonal and pair rounding into one coefficient comparison."""
    active = np.diag(observed) > 0
    if not np.array_equal(observed > 0, active[:, None] & active):
        raise ValueError(
            "AMBER zero pair coefficients disagree with the inactive types."
        )
    # For C_ij = 4 sqrt(e_i e_j) sigma_ij**power the log derivatives
    # in A_ii, B_ii are p-1/2, 1-p with p = (power/6) sigma_i/(sigma_i+sigma_j).
    sizes = sigma[:, None]
    total = sizes + sizes.T
    p = (power / 6) * np.divide(sizes, total, out=np.zeros_like(total), where=total > 0)
    da, db = (column[:, None] for column in diagonal_errors)
    term = np.abs(p - 0.5) * da + np.abs(1 - p) * db
    limit = term + term.T + _relative_rounding(observed, fmt) + _ROUNDOFF
    # The provider decoded the diagonal itself. Only inversion roundoff applies.
    np.fill_diagonal(limit, _ROUNDOFF)
    return _comparison(observed, predicted, limit)


def _integers(column):
    values = np.asarray(column)
    if values.dtype.kind in "US":
        return values.astype(np.int64)
    if values.dtype.kind not in "iu":
        raise ValueError("Require integer AMBER indices.")
    return values


def _pair_indices(data, n, count, n_hbond):
    """Reserve zero for explicitly empty AMBER 10–12 references."""
    index = _integers(data["NONBONDED_PARM_INDEX"])
    if n <= 0 or index.shape != (n * n,) or np.any(index == 0) or index.max() > count:
        raise ValueError("Require valid one-based AMBER 12–6 pair indices.")
    index = index.reshape(n, n)
    if not np.array_equal(index, index.T):
        raise ValueError("Require symmetric AMBER pair indices.")
    # A negative reference addresses HBOND, never the tail of a 12–6 array.
    if index.min() < 0:
        if int(index.min()) < -n_hbond:
            raise ValueError("Invalid AMBER 10–12 pair index.")
        for key in ("HBOND_ACOEF", "HBOND_BCOEF"):
            if len(data[key]) != n_hbond or np.any(np.asarray(data[key], dtype=float)):
                raise ValueError("Require empty AMBER 10–12 interactions.")
        index = np.maximum(index, 0)
    return index


def _matrix(values, index, count):
    values = np.asarray(values, dtype=float)
    if values.shape != (count,) or not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Require finite nonnegative AMBER 12–6 coefficient arrays.")
    return np.r_[0.0, values][index]


def read_table(data, n, n_atoms, n_hbond):
    """Decode the AMBER one-based type matrix supplied by either provider."""
    count = n * (n + 1) // 2
    index = _pair_indices(data, n, count, n_hbond)
    types = _integers(data["ATOM_TYPE_INDEX"])
    if types.shape != (n_atoms,) or types.min() < 1 or types.max() > n:
        raise ValueError("Invalid AMBER atom type indices.")
    a = _matrix(data["LENNARD_JONES_ACOEF"], index, count)
    b = _matrix(data["LENNARD_JONES_BCOEF"], index, count)
    counts = dict(
        n_types=int(n),
        n_populated_types=len(np.unique(types)),
        n_type_pairs=int(count),
        n_zero_pairs=int(np.count_nonzero(np.triu((a == 0) & (b == 0)))),
        n_inert_1012_pairs=int(np.count_nonzero(np.triu(index == 0))),
    )
    return types - 1, a, b, counts


def check_tabulated(a, b, actual_a, actual_b):
    """Compare a retained table in AMBER units without a mixing allowance."""
    return dict(
        representation="tabulated",
        a=_comparison(a, actual_a, _ROUNDOFF),
        b=_comparison(b, actual_b, _ROUNDOFF),
    )


def check_mixing(a, b, sigma, depths, afmt, bfmt):
    """Compare decoded type parameters in angstrom and kcal/mol to the source."""
    from molsysmt.molecular_mechanics._pair_parameters import (
        lorentz_berthelot_coefficients,
    )

    for values in (sigma, depths):
        if (
            values.shape != (len(a),)
            or not np.isfinite(values).all()
            or (values < 0).any()
        ):
            raise ValueError("Invalid AMBER Lennard-Jones type parameters.")
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        mixed_a, mixed_b = lorentz_berthelot_coefficients(
            (sigma[:, None], depths[:, None]), (sigma, depths)
        )
        diagonal = (
            _relative_rounding(np.diag(a), afmt),
            _relative_rounding(np.diag(b), bfmt),
        )
        return dict(
            representation="lorentz-berthelot",
            a=_check_mixed(a, mixed_a, sigma, 12, afmt, diagonal),
            b=_check_mixed(b, mixed_b, sigma, 6, bfmt, diagonal),
        )


def within_precision(report):
    return all(report[key]["max_error_fraction"] <= 1 for key in ("a", "b"))
