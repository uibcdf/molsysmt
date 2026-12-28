"""Check the unique suffix used for live OpenMM restraint controls."""

import re

from molsysmt._private.smonitor import ArgumentError


def digest_scale_parameter(scale_parameter, caller=None):
    if (
        scale_parameter is None
        and caller
        and caller.endswith(".build_dihedral_restraint")
    ):
        return None
    if isinstance(scale_parameter, str) and re.fullmatch(
        r"[A-Za-z][A-Za-z0-9_]*", scale_parameter
    ):
        return scale_parameter
    raise ArgumentError("scale_parameter", value=scale_parameter, caller=caller)
