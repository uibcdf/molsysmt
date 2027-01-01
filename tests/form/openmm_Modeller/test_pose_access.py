"""One editable Modeller pose and its independent inventory and structure cursors."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, NotWithThisFormError


@pytest.fixture()
def pose(openmm_pdb_ensemble):
    from openmm import unit
    from openmm.app import Modeller

    item = Modeller(openmm_pdb_ensemble.topology, openmm_pdb_ensemble.positions)
    item.positions = unit.Quantity(np.arange(12).reshape(4, 3) + 0.01, unit.angstrom)
    item.topology.setPeriodicBoxVectors(unit.Quantity(np.eye(3) * 2.0, unit.nanometer))
    return item


def test_inventory_chunks_retain_order_and_source_labels(pose):
    atoms = [a.name for a in pose.topology.atoms()]
    cursor = msm.Iterator(
        pose,
        element="atom",
        selection=[3, 0, 1, 3],
        chunk=2,
        atom_name=True,
        atom_index=True,
        output_type="dictionary",
    )
    rows = list(cursor)
    assert [r["atom_name"] for r in rows] == [
        [atoms[3], atoms[0]],
        [atoms[1], atoms[3]],
    ]
    assert [list(r["atom_index"]) for r in rows] == [[3, 0], [1, 3]]
    assert list(msm.Iterator(pose, element="atom", selection=[], atom_name=True)) == []
    assert list(
        msm.Iterator(
            pose,
            element="atom",
            selection=[3, 2, 1, 0],
            start=1,
            step=2,
            atom_name=True,
        )
    ) == [[atoms[2]], [atoms[0]]]


def test_snapshot_survives_later_edits_and_repeated_rows(pose):
    from openmm import unit

    before = pose.positions
    original = np.asarray(before.value_in_unit(unit.angstrom)).copy()
    top = pose.topology
    cursor = msm.Iterator(
        pose,
        selection=[3, 0, 3],
        structure_indices=[0, 0, 0],
        coordinates=True,
        box=True,
        structure_index=True,
        chunk=2,
        output_type="dictionary",
    )
    positions = puw.quantity([[[80.0, 90.0, 100.0], [20.0, 30.0, 40.0]]], "pm")
    msm.set(pose, selection=[3, 0], coordinates=positions)
    assert pose.topology is top
    assert pose.positions.unit == unit.angstrom
    assert pose.positions is not before
    np.testing.assert_array_equal(before.value_in_unit(unit.angstrom), original)
    updated = pose.positions.value_in_unit(unit.angstrom)
    np.testing.assert_array_equal(updated[[1, 2]], original[[1, 2]])
    np.testing.assert_allclose(updated[[3, 0]], [[0.8, 0.9, 1.0], [0.2, 0.3, 0.4]])
    blocks = list(cursor)
    assert [list(row["structure_index"]) for row in blocks] == [[0, 0], [0]]
    xyz = np.concatenate(
        [puw.get_value(b["coordinates"], to_unit="angstrom") for b in blocks]
    )
    np.testing.assert_allclose(xyz, np.repeat(original[None, [3, 0, 3]], 3, axis=0))
    for block in blocks:
        box = puw.get_value(block["box"], to_unit="nm")
        np.testing.assert_allclose(
            box,
            np.repeat((np.eye(3) * 2.0)[None], len(block["structure_index"]), axis=0),
        )
    assert list(msm.Iterator(pose, structure_indices=[], coordinates=True)) == []
    assert (
        len(
            list(
                msm.Iterator(
                    pose, structure_indices=[0, 0, 0], step=2, coordinates=True
                )
            )
        )
        == 2
    )


def test_full_edit_recorda_and_shared_conversion_axes(pose, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    values = puw.quantity(np.arange(12).reshape(1, 4, 3) / 100, "nm")
    _, view = msm.set(pose, element="system", coordinates=values, return_recorda=True)
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    native = msm.convert(pose, to_form="molsysmt.MolSys", selection=[3, 1, 3])
    np.testing.assert_allclose(
        puw.get_value(native.structures.coordinates, to_unit="nm"),
        puw.get_value(values, to_unit="nm")[:, [1, 3]],
    )
    np.testing.assert_allclose(
        puw.get_value(
            msm.get(pose, selection=[3, 1, 3], coordinates=True), to_unit="nm"
        ),
        puw.get_value(values, to_unit="nm")[:, [3, 1, 3]],
    )


@pytest.mark.parametrize(
    "indices,rows,value",
    [
        ([1, 1], [0], np.ones((1, 2, 3))),
        ([1, 3], [0, 0], np.ones((2, 2, 3))),
        ([1, 3], [0], np.full((1, 2, 3), np.nan)),
        ([1, 3], [0], np.ones((1, 1, 3))),
    ],
)
def test_invalid_edits_leave_the_pose_intact(pose, indices, rows, value):
    before = pose.positions
    with pytest.raises(ArgumentError):
        msm.set(
            pose,
            selection=indices,
            structure_indices=rows,
            coordinates=puw.quantity(value, "nm"),
        )
    assert pose.positions is before


def test_incomplete_inventory_is_never_silently_sliced(pose):
    pose.positions = pose.positions[:2]
    before = pose.positions
    with pytest.raises(ArgumentError, match="positions"):
        msm.get(pose, selection=[0], coordinates=True)
    with pytest.raises(ArgumentError, match="positions"):
        msm.convert(pose, to_form="molsysmt.Structures", selection=[0])
    with pytest.raises(ArgumentError, match="positions"):
        msm.set(
            pose, selection=[0], coordinates=puw.quantity([[[0.0, 0.0, 0.0]]], "nm")
        )
    assert pose.positions is before
    with pytest.raises(NotWithThisFormError):
        msm.set(pose, selection=[0], atom_name=["new"])
