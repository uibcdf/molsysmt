"""Validate the explicit coordinate sample budget."""

from numbers import Integral

from molsysmt._private.smonitor import ArgumentError


def digest_history_max_samples(history_max_samples, caller=None):
    if history_max_samples is None:
        return None
    from molsysmt.molecular_mechanics._openmm_minimization import _HISTORY_LIMIT

    if (
        isinstance(history_max_samples, Integral)
        and not isinstance(history_max_samples, bool)
        and 1 <= history_max_samples <= _HISTORY_LIMIT
    ):
        return int(history_max_samples)
    raise ArgumentError(
        "history_max_samples",
        caller=caller,
        message=f"Supply a sample budget between 1 and {_HISTORY_LIMIT}.",
    )
