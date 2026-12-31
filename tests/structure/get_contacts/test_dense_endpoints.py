"""Check small dense contacts against independent endpoint distances."""

import numpy as np
import pytest

import molsysmt as msm


@pytest.mark.parametrize("periodic", [True, False])
def test_dense_cross_contacts_use_one_read_per_endpoint(monkeypatch, periodic):
    system = msm.convert(msm.systems["particles 4"]["traj_particles_4.xyznpy"])
    box = np.array([[5.0, 0.0, 0.0], [0.5, 4.0, 0.0], [0.25, 0.5, 4.0]])
    msm.set(system, box=msm.pyunitwizard.quantity(np.stack([box] * 3), "nm"))
    left, right = [3, 0, 3], [1, 2, 0]
    xyz = msm.pyunitwizard.get_value(system.structures.coordinates, to_unit="nm")
    delta = xyz[2, left][:, None] - xyz[1, right][None, :]
    if periodic:
        offsets = (np.indices((3, 3, 3)).reshape(3, -1).T - 1) @ box
        distances = np.min(
            np.linalg.norm(delta[:, :, None, :] + offsets, axis=-1), axis=-1
        )
    else:
        distances = np.linalg.norm(delta, axis=-1)
    requests = []
    original = msm.basic.get

    def observed(*args, **kwargs):
        if kwargs.get("coordinates"):
            requests.append(list(kwargs["selection"]))
        return original(*args, **kwargs)

    monkeypatch.setattr(msm.basic, "get", observed)
    actual = msm.structure.get_contacts(
        system,
        selection=left,
        selection_2=right,
        structure_indices=[2],
        structure_indices_2=[1],
        pbc=periodic,
        threshold="2.25 nm",
        cell_list=False,
    )
    np.testing.assert_array_equal(actual, (distances <= 2.25)[None])
    assert requests == [left, right]
