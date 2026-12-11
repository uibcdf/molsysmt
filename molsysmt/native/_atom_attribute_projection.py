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


def measurement_coverage(structures):
    """Describe the coverage of measured fields on the structure and atom axes."""
    fields = structures._frame_payload()
    coverage = {}
    for name in PARTIAL_ATOM_ATTRIBUTES:
        values = fields[name]
        if values is None:
            coverage[name] = {"status": "absent", "n_missing_entries": None}
        else:
            missing = int(np.count_nonzero(np.isnan(values)))
            coverage[name] = {
                "status": "partial" if missing else "complete",
                "n_missing_entries": missing,
            }
    return coverage
