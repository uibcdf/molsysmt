"""Count structures on real trajectories when the reader's length is unavailable."""

import numpy as np
import pytest

import molsysmt as msm


@pytest.fixture(params=["xtc", "h5"])
def trajectory_file(tmp_path, request):
    md = pytest.importorskip("mdtraj")
    topology = md.Topology()
    group = topology.add_residue("ALA", topology.add_chain())
    for _ in range(5):
        topology.add_atom("C", md.element.carbon, group)
    path = tmp_path / f"three_structures.{request.param}"
    md.Trajectory(np.zeros((3, 5, 3), np.float32), topology).save(str(path))
    return str(path)


@pytest.mark.parametrize("read_error", [False, True])
def test_structure_count_without_length(trajectory_file, monkeypatch, read_error):
    import mdtraj as md

    assert msm.get(trajectory_file, n_structures=True) == 3
    original_open = md.open
    closed = []

    class Reader:
        def __init__(self, path):
            self.handle = original_open(path)

        def __len__(self):
            raise OSError("length unavailable")

        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.handle.close()
            closed.append(True)

        def read(self, n_frames):
            assert n_frames == 1
            if read_error:
                raise OSError("trajectory read failed")
            return self.handle.read(n_frames=n_frames)

    monkeypatch.setattr(md, "open", Reader)
    if read_error:
        with pytest.raises(OSError, match="trajectory read failed") as failure:
            msm.get(trajectory_file, n_structures=True)
        assert str(failure.value.__cause__) == "length unavailable"
    else:
        assert msm.get(trajectory_file, n_structures=True) == 3
    assert closed
