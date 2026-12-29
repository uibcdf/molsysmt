"""Check the solver recorded for each public CPU fitting route."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import _rust
from molsysmt import pyunitwizard as puw
from molsysmt.native import Structures


@pytest.mark.parametrize("n_structures", [1, 3])
def test_cpu_fit_solver_provenance(n_structures, monkeypatch, tmp_path):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    points = np.array([[0.0, 0.0, 0.0], [1, 0, 0], [0, 2, 0], [0, 0, 3]])
    rotation = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]])
    coords = points @ rotation + np.arange(1, n_structures + 1)[:, None, None]
    query = Structures(coordinates=puw.quantity(coords.copy(), "nm"))
    reference = Structures(coordinates=puw.quantity(points[None], "nm"))

    name = "get_least_rmsd_rotation_and_translation"
    if n_structures > 1:
        name += "_with_single_reference_structure"
    kernel = getattr(_rust, name)
    calls = []

    def observe(source, target, *args):
        result = kernel(source, target, *args)
        calls.append((source.shape, target.shape))
        return result

    monkeypatch.setattr(_rust, name, observe)
    fitted, view = msm.structure.least_rmsd_fit(
        query,
        reference_molecular_system=reference,
        selection_fit="all",
        reference_selection_fit="all",
        use_gpu=False,
        parallel=False,
        num_threads=1,
        return_recorda=True,
    )
    assert calls == [(coords.shape, (1, 4, 3) if n_structures == 1 else (4, 3))]
    np.testing.assert_allclose(
        puw.get_value(fitted.coordinates, to_unit="nm"),
        np.broadcast_to(points, coords.shape),
        rtol=0,
        atol=1e-12,
    )
    np.testing.assert_array_equal(
        puw.get_value(query.coordinates, to_unit="nm"), coords
    )
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    method = reopened.operations[0]["outputs"]["fit_method"]
    assert method["device"] == "cpu"
    assert method["objective"] == "unweighted_rigid_least_squares"
    assert method["solver"] == "horn_kearsley_unit_quaternion"
    public_method = msm.structure.least_rmsd_fit.__doc__
    assert "10.1364/JOSAA.4.000629" in public_method
    assert "10.1107/S0108767388010128" in public_method
