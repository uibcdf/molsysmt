"""Validating the sequence scoring profile."""

from molsysmt._private.smonitor import ArgumentError


def digest_scoring_profile(scoring_profile, caller=None):
    if isinstance(scoring_profile, str) and scoring_profile in ("default", "BLOSUM62"):
        return scoring_profile
    raise ArgumentError("scoring_profile", value=scoring_profile, caller=caller)
