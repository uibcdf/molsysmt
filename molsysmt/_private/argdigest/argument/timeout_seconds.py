"""Validating a finite positive wall-clock budget in seconds."""

from math import isfinite
from numbers import Real

from molsysmt._private.smonitor import ArgumentError


def digest_timeout_seconds(timeout_seconds, caller=None):
    if isinstance(timeout_seconds, Real) and not isinstance(timeout_seconds, bool):
        seconds = float(timeout_seconds)
        if isfinite(seconds) and seconds > 0:
            return seconds
    raise ArgumentError("timeout_seconds", value=timeout_seconds, caller=caller)
