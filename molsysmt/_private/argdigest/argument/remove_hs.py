"""Validate explicit SMILES hydrogen normalization requests."""

from molsysmt._private.smonitor import ArgumentError


def digest_remove_hs(remove_hs, caller=None):
    if type(remove_hs) is bool:
        return remove_hs
    raise ArgumentError("remove_hs", value=remove_hs, caller=caller)
