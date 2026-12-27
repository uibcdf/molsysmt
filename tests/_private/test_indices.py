"""Require lazy implicit axes and preserve caller-provided selection semantics."""

import tracemalloc

import numpy as np

from molsysmt._private.indices import indices_iterator


def test_implicit_axis_allocates_only_the_first_requested_block():
    owned = not tracemalloc.is_tracing()
    if owned:
        tracemalloc.start()
    try:
        start = tracemalloc.get_traced_memory()[0]
        cursor = indices_iterator(start=2, stop=150_000, step=2, chunk=3)
        assert next(cursor) == [2, 4, 6]
        growth = tracemalloc.get_traced_memory()[0] - start
        assert growth < 500_000
    finally:
        if owned:
            tracemalloc.stop()


def test_ordered_indices_and_partial_last_block():
    assert list(indices_iterator("all", stop=5, chunk=3)) == [[0, 1, 2], [3, 4]]
    rows = [2, 0, 2, 1, 3]
    for positions in (rows, np.array(rows), tuple(rows)):
        blocks = indices_iterator(positions, start=0, stop=9, step=2, chunk=2)
        assert [list(part) for part in blocks] == [[2, 2], [3]]
    assert list(indices_iterator([], chunk=2)) == []
    assert list(indices_iterator(stop=5, step=2, chunk=0)) == [0, 2, 4]
