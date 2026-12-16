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


def validate_terms(product, sigma, epsilon, caller):
    if not all(map(isfinite, (product, sigma, epsilon))) or sigma < 0 or epsilon < 0:
        raise StructuralInconsistencyError(
            reason="Invalid nonbonded pair parameters.", caller=caller
        )


def classify_exceptions(rows, caller):
    """Only an explicit exception with both active terms zero excludes a pair."""
    for a, b, product, sigma, epsilon in rows:
        validate_terms(product, sigma, epsilon, caller)
        excluded = product == 0 and epsilon == 0
        yield a, b, excluded, (product, sigma, epsilon)
