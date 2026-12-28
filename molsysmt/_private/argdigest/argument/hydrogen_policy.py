"""Validating the hydrogen representation of a peptide reference."""

from molsysmt._private.smonitor import ArgumentError


def digest_hydrogen_policy(hydrogen_policy, caller=None):
    if isinstance(hydrogen_policy, str) and hydrogen_policy in {
        "stored_counts",
        "explicit_caps",
        "explicit_atoms",
    }:
        return hydrogen_policy
    raise ArgumentError("hydrogen_policy", value=hydrogen_policy, caller=caller)
