"""Effective pair terms in elementary charge squared, nm and kJ/mol."""

from math import isfinite

import numpy as np

from molsysmt._private.smonitor import StructuralInconsistencyError


def mix(first, second, rule="lorentz-berthelot"):
    """Combine ordinary terms for a pair or a block of pairs."""
    q1, s1, e1 = first
    q2, s2, e2 = second
    sigma = (s1 + s2) / 2 if rule == "lorentz-berthelot" else np.sqrt(s1) * np.sqrt(s2)
    return q1 * q2, sigma, np.sqrt(e1) * np.sqrt(e2)


def lorentz_berthelot_coefficients(first, second):
    """Return A and B for two (sigma, epsilon) pairs in consistent units."""
    _, sigma, epsilon = mix((0, *first), (0, *second))
    sigma6 = sigma**6
    b = 4 * epsilon * sigma6
    return b * sigma6, b


def lorentz_berthelot_parameters(a, b):
    """Recover type parameters only if mixing reproduces every A/r^12 - B/r^6 pair."""
    aa, bb = np.diag(a), np.diag(b)
    if np.any(aa < 0) or np.any(bb < 0) or np.any((aa > 0) != (bb > 0)):
        raise ValueError("Require positive or jointly zero diagonal 12-6 coefficients.")
    active = aa > 0
    sigma = np.zeros_like(aa, dtype=float)
    epsilon = np.zeros_like(bb, dtype=float)
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        sigma6 = aa[active] / bb[active]
        sigma[active] = sigma6 ** (1 / 6)
        epsilon[active] = 0.25 * bb[active] / sigma6
        mixed_a, mixed_b = lorentz_berthelot_coefficients(
            (sigma[:, None], epsilon[:, None]), (sigma, epsilon)
        )
        # Allow roundoff from the sixth root and re-expansion, never a nonzero
        # term in place of an exact zero. Check cross terms as well as diagonals.
        for actual, expected in ((mixed_b, b), (mixed_a, a)):
            if not np.allclose(actual, expected, rtol=64 * np.finfo(float).eps, atol=0):
                raise ValueError(
                    "The 12-6 table does not follow Lorentz-Berthelot mixing."
                )
    return sigma, epsilon


def validate_terms(product, sigma, epsilon, caller):
    if not all(map(isfinite, (product, sigma, epsilon))) or sigma < 0 or epsilon < 0:
        raise StructuralInconsistencyError(
            reason="Invalid nonbonded pair parameters.", caller=caller
        )


def native_exceptions(table):
    for (a, b), q, s, e in zip(
        table["particle_pairs"],
        table["charge_product"],
        table["sigma"],
        table["epsilon"],
        strict=True,
    ):
        yield int(a), int(b), q, s, e


def classify_exceptions(rows, caller):
    """Only an explicit exception with both active terms zero excludes a pair."""
    for a, b, product, sigma, epsilon in rows:
        validate_terms(product, sigma, epsilon, caller)
        excluded = product == 0 and epsilon == 0
        yield a, b, excluded, (product, sigma, epsilon)
