"""Read HDF5 rows in caller order while satisfying h5py's index restrictions."""

import numpy as np


def read_rows(dataset, indices):
    """Read selected rows, including empty or repeated positions."""
    if indices is None:
        return dataset[:]
    if len(indices) == 0:
        return np.empty((0, *dataset.shape[1:]), dtype=dataset.dtype)
    unique, inverse = np.unique(indices, return_inverse=True)
    return dataset[unique][inverse]


def read_atom_rows(dataset, structure_indices, atom_indices):
    """Read selected structures and atoms without sorting either output axis."""
    if atom_indices is None:
        return read_rows(dataset, structure_indices)
    rows = (
        np.arange(dataset.shape[0], dtype=np.int64)
        if structure_indices is None
        else structure_indices
    )
    shape = (len(rows), len(atom_indices), *dataset.shape[2:])
    if not len(rows) or not len(atom_indices):
        return np.empty(shape, dtype=dataset.dtype)
    unique_rows, row_inverse = np.unique(rows, return_inverse=True)
    unique_atoms, atom_inverse = np.unique(atom_indices, return_inverse=True)
    selected = np.stack(
        [dataset[int(row), unique_atoms, ...] for row in unique_rows], axis=0
    )
    return selected[row_inverse][:, atom_inverse, ...]
