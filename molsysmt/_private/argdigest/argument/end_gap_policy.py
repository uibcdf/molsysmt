"""Validating the treatment of terminal gaps on both sequence axes."""

from molsysmt._private.smonitor import ArgumentError


def digest_end_gap_policy(end_gap_policy, caller=None):
    if end_gap_policy is None or (
        isinstance(end_gap_policy, str) and end_gap_policy in ("free", "penalized")
    ):
        return end_gap_policy
    raise ArgumentError("end_gap_policy", value=end_gap_policy, caller=caller)
