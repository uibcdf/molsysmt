"""Measure the requested structure on the original atom axis."""

import operator

import numpy as np
import pytest

import molsysmt as msm


@pytest.fixture
def resident():
    builder = msm.build.editable()
    for _ in range(5):
        builder.add_atom(atom_name="C", atom_type="C")
    builder.add_group(atom_indices=list(range(5)), group_name="LIG")
    xyz = np.zeros((2, 5, 3))
    xyz[:, :, 0] = [[0, 1, 5, 9, 19], [0, 6, 3, 19, 5]]
    builder.set_coordinates(msm.pyunitwizard.quantity(xyz, "angstrom"))
    system = builder.build()
    msm.set(system, box=msm.pyunitwizard.quantity(np.stack([np.eye(3) * 2] * 2), "nm"))
    return system


@pytest.mark.parametrize(
    "op, comparison",
    [
        ("==", operator.eq),
        ("!=", operator.ne),
        ("<", operator.lt),
        ("<=", operator.le),
        (">", operator.gt),
        (">=", operator.ge),
    ],
)
def test_native_atom_bounds(resident, op, comparison):
    for item in (resident, resident.topology):
        for bound in [0, 2, 5, 11]:
            expected = [i for i in range(5) if comparison(i, bound)]
            assert msm.select(item, f"atom_index {op} {bound}") == expected


@pytest.mark.parametrize("trusted", [False, True])
@pytest.mark.parametrize("periodic", [False, True])
def test_spatial_index_bounds_keep_units_inclusive_threshold_and_order(
    resident, trusted, periodic
):
    mode = "with" if periodic else "without"
    xyz = msm.pyunitwizard.get_value(
        resident.structures.coordinates, to_unit="nm"
    ).copy()
    for index in [1, 0, 1]:
        for cutoff in ("5 angstrom", "0.5 nm"):
            expression = f"atom_index > 0 within {cutoff} {mode} pbc of atom_index==0"
            result = msm.select(
                resident,
                selection=expression,
                structure_indices=[index],
                skip_digestion=trusted,
            )
            expected = [[1, 2], [2, 4]][index]
            if periodic:
                expected = sorted([*expected, [4, 3][index]])
            assert result == expected
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(resident.structures.coordinates, to_unit="nm"), xyz
    )


def test_spatial_selection_records_the_resolved_local_axis(
    resident, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("Requires per-call provenance.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    for index, expected in ((1, [2, 4]), (0, [1, 2])):
        result, view = msm.select(
            resident,
            selection="atom_index > 0 within 0.5 nm without pbc of atom_index==0",
            structure_indices=[index],
            skip_digestion=True,
            return_recorda=True,
        )
        assert result == expected
        reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
        assert reopened == view
        operation = reopened.operations[0]
        assert operation["name"] == "molsysmt.select"
        assert operation["outputs"]["selection_evaluation_axis"] == {
            "indices": expected
        }
