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
