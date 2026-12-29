"""Exercise the frozen-site recipe without private trajectories."""

import numpy as np
import pytest

from devtools.scripts import replay_galectin_hydration_sites as example


def test_reimaging_keeps_offsets_and_swapping_ids_changes_only_occupants():
    xyz = np.array([[[1.04, 0, 0], [0.34, -1, 0], [0, 0.35, 0]]])
    positions, shifts = example._images(xyz, np.eye(3)[None], np.zeros(3))
    np.testing.assert_array_equal(shifts[0], [[-1, 0, 0], [0, 1, 0], [0, 0, 0]])
    centers = np.array([[0, 0, 0], [0.30, 0, 0], [0, 0, 0.34]])
    d = example._distances(centers, positions[0])
    for ids in ([22, 8, 18], [8, 22, 18]):
        result, conflicts, outside = example._assign(d, np.array(ids), 0.12)
        assert result == [*ids[:2], -1]
        assert not conflicts
        np.testing.assert_array_equal(outside, [False, False, True])


def test_radius_includes_boundary_and_retains_each_conflicting_source():
    d = np.array(
        [[0.12, 0.1, 0.4], [0.2, 0.05, 0.3], [0.4, 0.8, np.nextafter(0.12, 1.0)]]
    )
    rows, conflicts, outside = example._assign(d, np.array([91, 27, 8]), 0.12)
    assert rows == [None, None, -1]
    assert conflicts == {0: [91, 27], 1: [27]}
    np.testing.assert_array_equal(outside, [False, False, True])


@pytest.mark.parametrize(
    "d", [None, np.array([[np.nan, 0.3]]), np.empty((1, 0)), np.array([[0.22]])]
)
def test_missing_evidence_never_counts_as_vacancy(d):
    assert example._assign(d, np.array([52, 21]), 0.12) is None


def test_support_requires_distinct_training_structures():
    origin = np.zeros((1, 3))
    oxygen = np.array([[0.25, 0, 0], [0.251, 0, 0]])
    training = np.repeat(oxygen[None], 5, axis=0)
    for n in (4, 5):
        indices = np.array([15, 7, 3, 9, 0])[:n]
        fitted = example._fit(training[:n], origin, indices)
        for centers, support in fitted.values():
            assert len(centers) == (1 if n == 5 else 0)
            assert support == ([sorted(indices)] if n == 5 else [])
            assert not centers.flags.writeable
    training[0, 1, 0] = np.nan
    with pytest.raises(ValueError, match="Incomplete fitting"):
        example._fit(training, origin, indices)
