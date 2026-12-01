"""Oriented geometry for ordered tetrahedral centers."""

import numpy as np


def signed_tetrahedral_volume_times_six(coordinates):
    """Measure the scalar triple product for coordinates ending in (4, 3)."""
    center, first, second, third = np.moveaxis(coordinates, -2, 0)
    return np.sum(np.cross(first - center, second - center) * (third - center), axis=-1)
