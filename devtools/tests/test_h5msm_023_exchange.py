"""Check the layer-specific exchange example and its scientific assertions."""

import h5py
import pytest

from devtools.scripts.verify_h5msm_023_exchange import read, write


def test_exchange_replay_detects_changed_coordinates_with_the_same_version_headers(
    tmp_path,
):
    directory = tmp_path / "exchange"
    write(directory)
    files = read(directory, published=False)["files"]
    assert files["standard-05.h5msm"]["topology_layer"] == 1
    assert files["ordered-groups-05.h5msm"]["topology_layer"] == 2
    with h5py.File(directory / "standard-05.h5msm", "r+") as stored:
        xyz = stored["structures/coordinates"]
        xyz[1, 2, :] = xyz[1, 1, :]
    with pytest.raises(AssertionError, match="tolerance"):
        read(directory, published=False)
