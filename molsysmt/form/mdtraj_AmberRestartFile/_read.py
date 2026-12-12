"""Project the single restart structure from one MDTraj read."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.variables import is_all
from molsysmt.form._mdtraj_file import selected_structures, shared_cell


def read_fields(item, atom_indices, structure_indices, *, field=None):
    from molsysmt.basic._index_validation import validate_element_indices

    rows, count = selected_structures(structure_indices, 1, read_fields)
    coordinates, time, lengths, angles = item.read()
    result = {}
    if field in (None, "coordinates"):
        atoms = validate_element_indices(
            item,
            atom_indices,
            "atom",
            "atom_indices",
            read_fields,
            count_getter=lambda _: coordinates.shape[1],
        )
        if not is_all(atoms):
            coordinates = coordinates[:, atoms, :]
        result["coordinates"] = puw.quantity(
            coordinates[rows], "angstrom", standardized=True
        )
    if field in (None, "time"):
        result["time"] = (
            None
            if time is None
            else puw.quantity(np.atleast_1d(time)[rows], "ps", standardized=True)
        )
    if field in (None, "box"):
        result["box"] = shared_cell(lengths, angles, count, read_fields)
    return result
