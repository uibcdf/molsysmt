"""Verify the constant-cell convention across access, conversion and traversal."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import StructuralInconsistencyError


def _data():
    return {
        "box": puw.quantity([np.eye(3) * 30.0], "angstrom"),
        "coordinates": puw.quantity(np.arange(24.0).reshape(4, 2, 3), "nm"),
    }


def test_constant_cell_axes_and_independent_writes():
    molsys = _data()
    original = molsys["box"]
    matrix = np.eye(3) * 3.0
    expected = np.repeat(matrix[None], 4, axis=0)
    rows = [3, 1, 3]
    assert msm.get(molsys, n_atoms=True) == 2
    assert msm.get(molsys, n_structures=True) == 4
    for box in (
        msm.get(molsys, structure_indices=rows, box=True),
        msm.convert(molsys, structure_indices=rows, to_form="molsysmt.Structures").box,
    ):
        np.testing.assert_allclose(puw.get_value(box, to_unit="nm"), expected[rows])
    chunks = list(msm.Iterator(molsys, structure_indices=rows, box=True, chunk=2))
    np.testing.assert_allclose(
        np.concatenate([puw.get_value(b, to_unit="nm") for b in chunks]), expected[rows]
    )
    assert molsys["box"] is original
    msm.set(molsys, structure_indices=[2], box=puw.quantity([matrix * 2], "nm"))
    expected[2] *= 2
    np.testing.assert_array_equal(puw.get_value(molsys["box"]), expected * 10)
    np.testing.assert_array_equal(puw.get_value(original), [matrix * 10])


@pytest.mark.parametrize("name", ["box", "time", "coordinates"])
def test_unrelated_axis_mismatches_still_fail(name):
    molsys = _data()
    molsys["time"] = puw.quantity(np.arange(4.0), "ps")
    if name == "box":
        molsys[name] = puw.quantity([np.eye(3)] * 2, "nm")
    else:
        molsys[name] = molsys[name][:1]
    with pytest.raises(StructuralInconsistencyError):
        msm.convert(molsys, to_form="molsysmt.Structures", structure_indices=[0])


def test_box_expansion_record(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    _, view = msm.convert(
        _data(),
        to_form="molsysmt.Structures",
        structure_indices=[3, 1, 3],
        return_recorda=True,
    )
    receipt = recorda.inspect_operation(view.journal_path, view.operation_id)
    (leg,) = receipt.operations[0]["outputs"]["conversion_path"]
    assert leg["periodic_box"] == dict(
        method="broadcast", input_count=1, output_count=3
    )
