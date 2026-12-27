"""Read RDKit conformers by position, including duplicate or sparse IDs."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.variables import is_all


def conformers(item, positions):
    """Read the provider view without copying unrequested coordinate blocks."""
    records = item.GetConformers()
    if is_all(positions):
        return records
    return [records[int(i)] for i in positions]


def coordinates(records, count, atoms):
    """Restrict each conformer before allocating the next one."""
    complete = is_all(atoms)
    columns = slice(None) if complete else list(atoms)
    width = count if complete else len(columns)
    values = np.empty((len(records), width, 3), dtype=float)
    for i, record in enumerate(records):
        positions = record.GetPositions()
        values[i] = positions[columns]
    return puw.standardize(puw.quantity(values, "angstroms"))
