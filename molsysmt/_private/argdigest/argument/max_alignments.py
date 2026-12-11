"""Validating the enumeration budget for regional sequence correspondence."""

import numpy as np

from molsysmt._private.smonitor import ArgumentError


def digest_max_alignments(max_alignments, caller=None):
    if max_alignments is None and caller == (
        "molsysmt.build.get_missing_residue_coordinates_from_template."
        "get_missing_residue_coordinates_from_template"
    ):
        return None
    if (
        isinstance(max_alignments, (int, np.integer))
        and not isinstance(max_alignments, (bool, np.bool_))
        and max_alignments > 0
    ):
        return int(max_alignments)
    raise ArgumentError("max_alignments", value=max_alignments, caller=caller)
