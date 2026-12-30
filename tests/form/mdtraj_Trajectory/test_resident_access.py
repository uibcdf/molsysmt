"""Compare resident MDTraj edits and iteration against the provider's arrays."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, NotWithThisFormError

md = pytest.importorskip("mdtraj")


@pytest.mark.parametrize("trajectory", [False, True])
def test_serial_edits_preserve_labels_and_inventory_blocks(
    mdtraj_selection_ensemble, trajectory
):
    source = mdtraj_selection_ensemble
    top = source.topology
    item = source if trajectory else top
    msm.set(item, selection=[2, 0, 3, 1], atom_id=["003", 0, "Q7", None])
    assert [a.serial for a in top.atoms] == [0, None, "003", "Q7"]
    assert msm.get(item, element="atom", atom_id=True) == ["0", None, "003", "Q7"]
    blocks = list(
        msm.Iterator(
            item,
            selection=[3, 1, 3, 0, 2],
            chunk=2,
            atom_id=True,
            atom_index=True,
            atom_name=True,
            output_type="dictionary",
        )
    )
    assert [row["atom_index"] for row in blocks] == [[3, 1], [3, 0], [2]]
    assert [row["atom_id"] for row in blocks] == [["Q7", None], ["Q7", "0"], ["003"]]
    assert [a for row in blocks for a in row["atom_name"]] == [
        top.atom(i).name for i in [3, 1, 3, 0, 2]
    ]
    assert list(
        msm.Iterator(
            item,
            element="group",
            selection=[1, 0, 1],
            group_name=True,
            start=1,
            step=1,
            chunk=1,
        )
    ) == [[top.residue(i).name] for i in [0, 1]]
    for positions, values in (([3, 2], [1, 1.5]), ([0, 0], [2, 3]), ([0], [1, 2])):
        with pytest.raises(ArgumentError):
            msm.set(item, selection=positions, atom_id=values)
    assert [a.serial for a in top.atoms] == [0, None, "003", "Q7"]
    msm.set(item, selection=[1], atom_id=71)
    assert top.atom(1).serial == 71
    assert blocks[0]["atom_id"] == ["Q7", None]


def test_inventory_selection_does_not_gather_coordinates(
    mdtraj_selection_ensemble, monkeypatch
):
    from molsysmt.form.mdtraj_Trajectory import get_structural_attributes as provider

    item = mdtraj_selection_ensemble
    gather = provider.select_coordinates

    def check_rows(data, atoms, rows):
        assert len(rows) == 0
        return gather(data, atoms, rows)

    monkeypatch.setattr(provider, "select_coordinates", check_rows)
    assert msm.select(item, "atom_index < 2") == [0, 1]
    assert msm.select(item, "bond_index == 0", element="bond") == [0]


def test_rejected_cell_leaves_other_fields_and_shared_topology_intact(
    mdtraj_selection_ensemble,
):
    item = mdtraj_selection_ensemble
    top = item.topology
    item.center_coordinates()
    xyz = item.xyz
    original = xyz.copy()
    times = item.time.copy()
    traces = item._rmsd_traces
    serials = [atom.serial for atom in top.atoms]
    box = item.unitcell_vectors.copy()
    edits = dict(
        selection=[1],
        structure_indices=[1],
        time=puw.quantity([22.5], "ps"),
        atom_id="Q7",
        coordinates=puw.quantity([0, 1, 2], "nm"),
    )
    with pytest.raises(ArgumentError):
        msm.set(item, **edits, box=puw.quantity(np.eye(3)[::-1], "nm"))
    assert item.topology is top and item.xyz is xyz
    assert item._rmsd_traces is traces
    assert [atom.serial for atom in top.atoms] == serials
    np.testing.assert_array_equal(item.xyz, original)
    np.testing.assert_array_equal(item.time, times)
    np.testing.assert_array_equal(item.unitcell_vectors, box)

    msm.set(item, **edits, box=puw.quantity(np.eye(3) * 3, "nm"))
    assert item.topology is top and item.xyz is xyz
    assert item._rmsd_traces is None
    assert top.atom(1).serial == "Q7"
    assert item.time[1] == 22.5
    np.testing.assert_array_equal(xyz[1, 1], [0, 1, 2])
    np.testing.assert_allclose(item.unitcell_vectors[1], np.eye(3) * 3)


def test_position_edit_is_mapped_in_provider_units_and_recorded(
    mdtraj_selection_ensemble, monkeypatch, tmp_path
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    item = mdtraj_selection_ensemble
    item.center_coordinates()
    assert item._rmsd_traces is not None
    expected = item.xyz.copy()
    rows, atoms = [3, 1], [2, 0]
    changes = np.arange(12).reshape(2, 2, 3)
    expected[np.ix_(rows, atoms)] = changes / 10
    with puw.context(standard_units=["angstrom", "fs", "radians"]):
        result, view = msm.set(
            item,
            selection=atoms,
            structure_indices=rows,
            coordinates=puw.quantity(changes, "angstrom"),
            return_recorda=True,
        )
    assert result is None
    np.testing.assert_array_equal(item.xyz, expected)
    assert item._rmsd_traces is None
    op = recorda.inspect_operation(view.journal_path, view.operation_id)
    assert op.status == "succeeded"
    summary = next(
        row["outputs"] for row in op.operations if row["name"] == "molsysmt.set"
    )
    assert summary["selected_elements"] == {"atom": atoms}
    assert summary["structures"] == {"structure_indices": rows}
    assert summary["assignments"]["fields"]["coordinates"] == {
        "form": "mdtraj.Trajectory",
        "element": "atom",
    }


def test_time_and_cell_edits_preserve_unselected_rows(mdtraj_selection_ensemble):
    item = mdtraj_selection_ensemble
    item.time = np.arange(len(item))
    lengths, angles = item.unitcell_lengths.copy(), item.unitcell_angles.copy()
    before = item.xyz.copy()
    cells = np.array([[[2, 0, 0], [0.25, 3, 0], [-0.1, 0.3, 4]], np.eye(3) * 5])
    msm.set(
        item,
        structure_indices=[4, 1],
        time=puw.quantity([75, 25], "fs"),
        box=puw.quantity(cells * 10, "angstrom"),
    )
    np.testing.assert_allclose(item.time, [0, 0.025, 2, 3, 0.075])
    np.testing.assert_allclose(item.unitcell_vectors[[4, 1]], cells, atol=2e-7)
    np.testing.assert_array_equal(item.unitcell_lengths[[0, 2, 3]], lengths[[0, 2, 3]])
    np.testing.assert_array_equal(item.unitcell_angles[[0, 2, 3]], angles[[0, 2, 3]])
    np.testing.assert_array_equal(item.xyz, before)
    with pytest.raises(ArgumentError):
        msm.set(item, structure_indices=[4], box=None)
    msm.set(item, box=None)
    assert not msm.has_attribute(item, "box")
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(item, box=True)
    with pytest.raises(ArgumentError):
        msm.set(item, structure_indices=[0], box=puw.quantity(cells[0], "nm"))
    assert item.unitcell_vectors is None
    full = np.arange(1, 6)[:, None, None] * np.eye(3)
    msm.set(item, structure_indices=[4, 3, 2, 1, 0], box=puw.quantity(full, "nm"))
    np.testing.assert_allclose(item.unitcell_vectors, full[::-1], atol=2e-7)


@pytest.mark.parametrize(
    "field,value",
    [
        ("coordinates", puw.quantity(np.zeros((2, 3)), "nm")),
        ("coordinates", puw.quantity([np.inf, 4, 2], "nm")),
        ("coordinates", puw.quantity([1.0e48, 4, 2], "nm")),
        ("time", puw.quantity([np.nan], "ps")),
        ("time", puw.quantity([0, 1], "ps")),
        ("box", puw.quantity(np.diag([2.0, -2.0, 3.0]), "nm")),
        ("box", puw.quantity(np.eye(3)[::-1], "nm")),
    ],
)
def test_invalid_edit_leaves_provider_unchanged(
    mdtraj_selection_ensemble, field, value
):
    item = mdtraj_selection_ensemble
    before = item[:]
    with pytest.raises(ArgumentError):
        msm.set(item, structure_indices=[1, 3, 4], **{field: value})
    for attribute in ("xyz", "time", "unitcell_lengths", "unitcell_angles"):
        np.testing.assert_array_equal(
            getattr(item, attribute), getattr(before, attribute)
        )


def test_unique_destinations_broadcast_and_empty_axes(mdtraj_selection_ensemble):
    item = mdtraj_selection_ensemble
    expected = item.xyz.copy()
    value = puw.quantity(np.array([1.0, 2.0, 3.0]), "nm")
    for options in ({"selection": [0, 0]}, {"structure_indices": [1, 1]}):
        with pytest.raises(ArgumentError):
            msm.set(item, coordinates=value, **options)
    msm.set(item, selection=[], coordinates=value)
    msm.set(item, structure_indices=[], coordinates=value)
    np.testing.assert_array_equal(item.xyz, expected)
    msm.set(item, element="system", structure_indices=[3, 2], coordinates=value)
    expected[[3, 2]] = [1.0, 2.0, 3.0]
    np.testing.assert_array_equal(item.xyz, expected)


def test_chunks_share_one_selected_cell_read(mdtraj_selection_ensemble, monkeypatch):
    from mdtraj import utils

    item = mdtraj_selection_ensemble
    cells = item.unitcell_vectors
    calls = []
    original = utils.lengths_and_angles_to_box_vectors

    def tracked(*values):
        calls.append(len(values[0]))
        return original(*values)

    monkeypatch.setattr(utils, "lengths_and_angles_to_box_vectors", tracked)
    atoms, rows = [3, 1, 3], [1, 3, 4, 0, 3, 3, 1]
    cursor = msm.Iterator(
        item,
        selection=atoms,
        structure_indices=rows,
        start=1,
        step=2,
        stop=6,
        chunk=2,
        output_type="dictionary",
        coordinates=True,
        structure_index=True,
        time=True,
        box_lengths=True,
        box_volume=True,
        box_angles=True,
        box=True,
    )
    first, last = list(cursor)
    assert calls == [2, 1]
    for block, positions in ((first, [3, 0]), (last, [3])):
        assert block["structure_index"] == positions
        np.testing.assert_array_equal(
            puw.get_value(block["coordinates"], to_unit="nm"),
            item.xyz[np.ix_(positions, atoms)],
        )
        np.testing.assert_allclose(
            puw.get_value(block["time"], to_unit="ps"), item.time[positions]
        )
        np.testing.assert_allclose(
            puw.get_value(block["box"], to_unit="nm"), cells[positions]
        )
        np.testing.assert_allclose(
            puw.get_value(block["box_volume"], to_unit="nm**3"),
            np.linalg.det(cells[positions]),
        )
        np.testing.assert_allclose(
            puw.get_value(block["box_lengths"], to_unit="nm"),
            item.unitcell_lengths[positions],
        )
        np.testing.assert_allclose(
            puw.get_value(block["box_angles"], to_unit="radian"),
            np.deg2rad(item.unitcell_angles[positions]),
            atol=1e-6,
        )
    assert not np.shares_memory(puw.get_value(first["coordinates"]), item.xyz)
    assert list(msm.Iterator(item, structure_indices=[], coordinates=True)) == []
    assert not msm.has_attribute(item, "structure_id", include_none=True)
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(item, structure_id=True)


@pytest.mark.parametrize(
    "output", ["molsysmt.Structures", "molsysmt.MolSys", "mdtraj.Trajectory"]
)
def test_owned_molecular_blocks_keep_last_partial_axis(
    mdtraj_selection_ensemble, output
):
    item = mdtraj_selection_ensemble
    item.topology.atom(1).serial = "003"
    item.topology.atom(1).formal_charge = -1
    original = item.xyz.copy()
    first, last = msm.Iterator(
        item, selection=[3, 1], structure_indices=[4, 0, 4], chunk=2, output_form=output
    )
    assert first is not last
    for block, rows in ((first, [4, 0]), (last, [4])):
        assert msm.get_form(block) == output
        atoms = [3, 1] if output == "molsysmt.Structures" else [1, 3]
        coordinates, times = msm.get(block, coordinates=True, time=True)
        np.testing.assert_array_equal(
            puw.get_value(coordinates, to_unit="nm"), original[np.ix_(rows, atoms)]
        )
        np.testing.assert_allclose(puw.get_value(times, to_unit="ps"), item.time[rows])
        if output == "mdtraj.Trajectory":
            assert block.topology.atom(0).serial == "003"
            assert block.topology.atom(0).formal_charge == -1
            block.xyz[:] = 0
    np.testing.assert_array_equal(item.xyz, original)


def test_topology_import_and_set_keep_the_same_cell_convention(
    mdtraj_selection_ensemble,
):
    source = mdtraj_selection_ensemble
    xyz = puw.quantity(source.xyz.copy(), "nm")
    rotated = puw.quantity(
        np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]), "nm"
    )
    with pytest.raises(ArgumentError):
        msm.convert(
            source.topology, to_form="mdtraj.Trajectory", coordinates=xyz, box=rotated
        )
    item = msm.convert(source.topology, to_form="mdtraj.Trajectory", coordinates=xyz)
    msm.set(item, selection=[1], coordinates=puw.quantity([9.0, 8.0, 7.0], "nm"))
    np.testing.assert_array_equal(puw.get_value(xyz), source.xyz)


def test_explicit_blocks_follow_display_units(mdtraj_selection_ensemble):
    item = mdtraj_selection_ensemble
    with puw.context(standard_units=["angstrom", "fs", "radians"]):
        coords, time = next(msm.Iterator(item, coordinates=True, time=True))
        assert puw.has_unit(coords, "angstrom")
        assert puw.has_unit(time, "fs")
        np.testing.assert_allclose(puw.get_value(coords), item.xyz[:1] * 10)
        np.testing.assert_allclose(puw.get_value(time), item.time[:1] * 1000)
    with pytest.raises(ArgumentError):
        msm.Iterator(item, coordinates=True, chunk=0)
    assert puw.get_value(msm.get(item, structure_indices=[], box=True)).shape == (
        0,
        3,
        3,
    )
