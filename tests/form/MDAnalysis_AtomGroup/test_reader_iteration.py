"""Observe provider frame visits during AtomGroup iteration."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw


@pytest.mark.parametrize(
    "selection, atoms", [([3, 1, 3], [2, 1, 2]), ('group_name=="L2"', [3, 3, 2])]
)
def test_reader_visits_and_vector_identity_on_local_axes(
    rich_universe, selection, atoms, monkeypatch
):
    source = rich_universe.atoms[[3, 1, 3, 2]]
    reader = rich_universe.trajectory
    reader[1]
    frames = [2, 1, 0, 0, 2]
    expected = msm.get(
        source,
        element="atom",
        selection=selection,
        structure_indices=[2, 0, 2],
        coordinates=True,
        velocities=True,
        time=True,
        box=True,
        output_type="dictionary",
    )
    read = reader._read_frame
    visits = []

    def observe(index):
        visits.append(index)
        return read(index)

    monkeypatch.setattr(reader, "_read_frame", observe)
    assert msm.get(
        source, structure_indices=frames, structure_id=True, structure_index=True
    ) == [["2", "1", "0", "0", "2"], frames]
    it = msm.Iterator(
        source,
        selection=selection,
        structure_indices=frames,
        step=2,
        chunk=2,
        coordinates=True,
        velocities=True,
        time=True,
        box=True,
        structure_id=True,
        structure_index=True,
        n_structures=True,
        output_type="dictionary",
    )
    assert visits == []
    first = next(it).copy()
    assert visits == [2, 0, 1] and reader.frame == 1
    reader[0]
    last = next(it)
    assert visits == [2, 0, 1, 0, 2, 0] and reader.frame == 0
    with pytest.raises(StopIteration):
        next(it)
    for data, section, labels, positions in (
        (first, slice(0, 2), [2, 0], [0, 2]),
        (last, slice(2, 3), [2], [4]),
    ):
        assert data["structure_index"] == positions
        assert data["n_structures"] == len(labels)
        np.testing.assert_array_equal(data["structure_id"], labels)
        for key in ("coordinates", "velocities", "time", "box"):
            np.testing.assert_allclose(
                puw.get_value(data[key]), puw.get_value(expected[key])[section]
            )
        np.testing.assert_allclose(
            puw.get_value(data["coordinates"], to_unit="angstrom"),
            reader.coordinate_array[labels][:, atoms],
        )
        np.testing.assert_allclose(
            puw.get_value(data["velocities"], to_unit="angstrom/ps"),
            reader.velocity_array[labels][:, atoms],
        )


def test_labels_and_empty_iteration_do_not_touch_reader(rich_universe, monkeypatch):
    source = rich_universe.atoms[[3, 1]]

    def forbid(index):
        pytest.fail(f"unexpected visit to frame {index}")

    monkeypatch.setattr(rich_universe.trajectory, "_read_frame", forbid)
    assert list(msm.Iterator(source, structure_indices=[], coordinates=True)) == []
    ids = list(
        msm.Iterator(source, structure_indices=[2, 0, 2], chunk=2, structure_id=True)
    )
    assert [block.tolist() for block in ids] == [[2, 0], [2]]


def test_failed_read_restores_parent_frame(rich_universe, monkeypatch):
    source = rich_universe.atoms[[3, 1, 2]]
    reader = rich_universe.trajectory
    reader[1]
    read = reader._read_frame
    visits = []

    def fail_on_zero(index):
        visits.append(index)
        if index == 0:
            raise OSError("injected frame failure")
        return read(index)

    monkeypatch.setattr(reader, "_read_frame", fail_on_zero)
    it = msm.Iterator(source, structure_indices=[2, 0], chunk=2, coordinates=True)
    with pytest.raises(OSError, match="injected frame failure"):
        next(it)
    assert visits == [2, 0, 1] and reader.frame == 1
