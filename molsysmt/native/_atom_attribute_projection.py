"""Project measured atom attributes onto an axis with unmeasured sites."""

import numpy as np

PARTIAL_ATOM_ATTRIBUTES = ("b_factor", "occupancy")


def project_partial_atom_attribute(
    values, n_output_atoms, output_indices, *, source_indices=slice(None)
):
    """Carry canonical numeric values and fill unmeasured atom positions with NaN."""
    values = np.asarray(values)
    projected = np.full((len(values), n_output_atoms), np.nan, dtype=np.float64)
    projected[:, output_indices] = values[:, source_indices]
    return projected
