"""Validating the table size budget for regional sequence correspondence."""

import numpy as np

from molsysmt._private.smonitor import ArgumentError


def digest_max_alignment_cells(max_alignment_cells, caller=None):
    if (
        isinstance(max_alignment_cells, (int, np.integer))
        and not isinstance(max_alignment_cells, (bool, np.bool_))
        and max_alignment_cells > 0
    ):
        return int(max_alignment_cells)
    raise ArgumentError("max_alignment_cells", value=max_alignment_cells, caller=caller)
