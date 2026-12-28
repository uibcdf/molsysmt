"""Preserve stored structure labels across composite and native selection paths."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt.native import Structures


@pytest.mark.parametrize("suffix", ["trr", "xtc"])
def test_187l_selected_structure_ids(suffix, tmp_path):
    files = msm.systems["187L GROMACS"]
    system = msm.convert([files["187l.tpr"], files[f"187l.{suffix}"]])
    assert msm.get(system, structure_id=True) == ["0", "10", "20"]
    rows = [2, 0, 2]
    labels = ["20", "0", "20"]
    for pick, expected in [
        (0, ["0"]),
        ([0], ["0"]),
        ([2, 0], ["20", "0"]),
        (rows, labels),
        ([], []),
    ]:
        assert msm.get(system, structure_indices=pick, structure_id=True) == expected
    assert msm.get(system, structure_indices=None, structure_id=True) is None
    grouped = msm.get(
        system,
        structure_indices=rows,
        structure_id=True,
        structure_index=True,
        structure_chemical_state_index=True,
        output_type="dictionary",
    )
    assert grouped == {
        "structure_id": labels,
        "structure_index": rows,
        "structure_chemical_state_index": [0, 0, 0],
    }
    assert msm.get(system, structure_id=True) == ["0", "10", "20"]
    # TRR and XTC store signed integer steps. Public strings are presentation.
    series = system.structures
    assert series.structure_id.dtype.kind in "iu"
    np.testing.assert_array_equal(series.get_structure_id(rows), [20, 0, 20])
    chunks = list(
        msm.Iterator(system, structure_indices=rows, chunk=2, structure_id=True)
    )
    assert [list(block) for block in chunks] == [[20, 0], [20]]
    selected = msm.extract(series, selection=[0, 1], structure_indices=rows)
    assert msm.get(selected, structure_id=True) == labels
    out = tmp_path / "selected.trr"
    msm.convert(selected, to_form=str(out))
    restored = msm.convert(out, to_form="molsysmt.Structures")
    np.testing.assert_array_equal(restored.structure_id, [20, 0, 20])
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(restored.coordinates, to_unit="nm"),
        msm.pyunitwizard.get_value(series.coordinates, to_unit="nm")[rows, :2],
    )
    msm.set(system, structure_indices=[2, 0], structure_id=[17, 21])
    assert msm.get(system, structure_id=True) == ["21", "10", "17"]
    assert msm.get(selected, structure_id=True) == labels


def test_legacy_list_labels_and_non_numeric_edits():
    series = Structures()
    # Simulate list storage in a previously constructed object.
    series.structure_id = ["00", None, "site-B"]
    rows = [2, 0, 2]
    result = msm.get(series, structure_id=True, structure_indices=rows)
    assert result == ["site-B", "00", "site-B"]
    assert series.extract(structure_indices=rows).structure_id.tolist() == result
    msm.set(series, structure_indices=[0], structure_id=["site-alpha"])
    assert msm.get(series, structure_id=True) == ["site-alpha", None, "site-B"]


@pytest.mark.parametrize("ids", [[0, 10, 20], ["0", "10", "20"]])
def test_longer_labels_are_never_truncated_or_coerced_to_steps(ids):
    series = Structures(structure_id=ids)
    msm.set(series, structure_indices=[0, 2], structure_id=["000002", "new-structure"])
    assert msm.get(series, structure_id=True) == ["000002", "10", "new-structure"]
    assert msm.get(series, structure_indices=[2, 0, 2], structure_id=True) == [
        "new-structure",
        "000002",
        "new-structure",
    ]


def test_invalid_label_edits_do_not_leave_a_partial_assignment():
    series = Structures(
        structure_id=[0, 10, 20], time=msm.pyunitwizard.quantity([1, 2, 3], "ps")
    )
    for rows, labels in [([2, 2], ["x", "y"]), ([1, 2], ["x", "y", "z"])]:
        with pytest.raises(msm.ArgumentError):
            msm.set(series, structure_indices=rows, structure_id=labels)
    with pytest.raises(msm.StructuralInconsistencyError):
        msm.set(series, structure_id=[1, 2])
    assert msm.get(series, structure_id=True) == ["0", "10", "20"]
    assert series.structure_id.dtype.kind in "iu"


def test_selected_edits_on_missing_ids_preserve_unknown_positions():
    series = Structures(time=msm.pyunitwizard.quantity([1, 2, 3], "ps"))
    assert series.get_structure_id([1]) is None
    msm.set(series, structure_id=["007"], structure_indices=[1])
    assert msm.get(series, structure_indices=[1, 2, 1], structure_id=True) == [
        "007",
        None,
        "007",
    ]
    assert msm.get(series, structure_id=True) == [None, "007", None]
