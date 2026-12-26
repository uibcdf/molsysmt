"""Analytic angular observables across native and H5MSM coordinate blocks."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private import rust_backend
from molsysmt._private.smonitor import ArgumentError, MemoryBudgetExceededError
from molsysmt.native import MolSys, Structures


@pytest.fixture(params=["resident", "h5msm"])
def source(request, tmp_path):
    # The periodic image of the first atom lies at +0.1 nm on the y axis.
    coords = np.array(
        [[[0, -0.9, 0], [0, 0, 0], [0.2, 0, 0], [0.2, 0.1, z]] for z in (-0.1, 0, 0.1)]
    )
    molsys = MolSys(n_atoms=4)
    molsys.structures = Structures(
        coordinates=puw.quantity(coords, "nm"),
        box=puw.quantity(np.repeat(np.eye(3)[None], 3, axis=0), "nm"),
    )
    if request.param == "resident":
        return molsys
    path = tmp_path / "angles.h5msm"
    msm.convert(molsys, to_form=path)
    return path


@pytest.mark.parametrize("size", [3, 4])
@pytest.mark.parametrize("pbc", [False, True])
def test_angular_blocks_preserve_measurements_order_units_and_undefined_values(
    source, size, pbc, monkeypatch
):
    prefix = "get_mic_" if pbc else "get_"
    kernel_name = prefix + ("angles" if size == 3 else "dihedral_angles")
    kernel = getattr(rust_backend, kernel_name)
    sizes = []

    def measured(coordinates, *args):
        sizes.append(len(coordinates))
        return kernel(coordinates, *args)

    monkeypatch.setattr(rust_backend, kernel_name, measured)
    if size == 3:
        operation = msm.structure.get_angles
        arguments = {"triplets": [[2, 1, 0], [1, 1, 0], [2, 1, 0]]}
        expected = [90, 90, 90]
    else:
        operation = msm.structure.get_dihedral_angles
        arguments = {"dihedral_quartets": [[0, 1, 2, 3], [1, 1, 2, 3], [0, 1, 2, 3]]}
        expected = [45, -45, 45] if pbc else [-135, 135, -135]
    for mode, blocks in (("off", [3]), ("force", [2, 1])):
        sizes.clear()
        with (
            msm.configure.context(heavy_mode=mode, chunk_size=2),
            puw.context(standard_units=["pm", "ps", "degrees"]),
        ):
            answer = operation(
                source, structure_indices=[2, 0, 2], pbc=pbc, use_gpu=False, **arguments
            )
            assert puw.get_unit(answer) == puw.unit("degrees")
            values = puw.get_value(answer)
        np.testing.assert_allclose(values[:, 0], expected)
        np.testing.assert_array_equal(values[:, 0], values[:, 2])
        assert np.isnan(values[:, 1]).all()
        assert sizes == blocks


@pytest.mark.parametrize("size", [3, 4])
def test_output_larger_than_budget_rejected_before_kernel(source, size):
    with (
        msm.configure.context(max_ram_usage=128),
        pytest.raises(MemoryBudgetExceededError),
    ):
        if size == 3:
            msm.structure.get_angles(source, [[0, 1, 2]] * 16, use_gpu=False)
        else:
            msm.structure.get_dihedral_angles(
                source, dihedral_quartets=[[0, 1, 2, 3]] * 16, use_gpu=False
            )


def test_automatic_mode_fits_one_work_block_after_reserving_answer(source, monkeypatch):
    sizes = []
    original = rust_backend.get_angles

    def record(xyz, triplets):
        sizes.append(len(xyz))
        return original(xyz, triplets)

    monkeypatch.setattr(rust_backend, "get_angles", record)
    with msm.configure.context(heavy_mode="auto", chunk_size=9, max_ram_usage=1150):
        values = msm.structure.get_angles(source, [[2, 1, 0]], use_gpu=False)
    np.testing.assert_allclose(puw.get_value(values, to_unit="degrees"), [[90]] * 3)
    assert sizes == [2, 1]


def test_empty_structure_selection_and_invalid_atom_position(source):
    assert msm.structure.get_angles(
        source, [[0, 1, 2]], structure_indices=[]
    ).shape == (0, 1)
    with pytest.raises(ArgumentError):
        msm.structure.get_dihedral_angles(source, dihedral_quartets=[[0, 1, 2, 4]])


@pytest.mark.parametrize("width", [3, 4])
def test_trusted_projection_closes_input_even_on_interrupted_blocks(
    source, width, monkeypatch
):
    import h5py

    if width == 3:
        call = msm.structure.get_angles
        options = dict(triplets=np.array([[2, 1, 0], [2, 1, 0]], dtype=np.int64))
        kernel = "get_angles"
    else:
        call = msm.structure.get_dihedral_angles
        options = dict(
            dihedral_quartets=np.array([[0, 1, 2, 3], [0, 1, 2, 3]], dtype=np.int64)
        )
        kernel = "get_dihedral_angles"
    options.update(
        structure_indices=np.array([2, 0, 2], dtype=np.int64), pbc=False, use_gpu=False
    )
    expected = call(source, **options)
    original = getattr(rust_backend, kernel)
    calls = []

    def abort(coordinates, *args):
        calls.append(len(coordinates))
        if len(calls) == 2:
            raise RuntimeError("interrupted angular block")
        return original(coordinates, *args)

    def open_handles():
        return h5py.h5f.get_obj_count(types=h5py.h5f.OBJ_FILE)

    with msm.configure.context(heavy_mode="force", chunk_size=2):
        before = open_handles()
        with monkeypatch.context() as patch:
            patch.setattr(rust_backend, kernel, abort)
            with pytest.raises(
                RuntimeError, match="interrupted angular block"
            ) as failure:
                call(source, skip_digestion=True, **options)
            # Keep the traceback alive to expose reliance on garbage collection.
            assert failure.traceback and calls == [2, 1] and open_handles() == before
        reopened = call(source, skip_digestion=True, **options)
        assert open_handles() == before
        np.testing.assert_allclose(
            puw.get_value(reopened, to_unit="rad"),
            puw.get_value(expected, to_unit="rad"),
        )
