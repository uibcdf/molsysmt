"""
Fixtures for heavy trajectory tests.

Uses the preserved 0.4 pentalanine trajectory for legacy handler tests.
"""

import pytest

from tests.legacy_h5msm import legacy_h5msm_path

N_ATOMS = 62
N_STRUCTURES = 5000


@pytest.fixture(scope="session")
def pentalanine_h5msm():
    """
    Path to the bundled pentalanine h5msm trajectory (5000 frames, 62 atoms).
    """
    return legacy_h5msm_path("traj_pentalanine.h5msm")
