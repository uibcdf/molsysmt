"""Testing trajectory, subset, and cursor contracts for MDAnalysis forms."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw

pytest.importorskip("MDAnalysis")


def test_system_velocities_follow_requested_frames_and_restore_the_cursor(
    rich_universe,
):
    reader = rich_universe.trajectory
    reader[1]
    frames = [2, 0, 2]
    values = msm.get(rich_universe, structure_indices=frames, velocities=True)
    np.testing.assert_allclose(
        puw.get_value(values, to_unit="nm/ps"), reader.velocity_array[frames] / 10
    )
    assert reader.frame == 1
    assert msm.get(rich_universe, structure_indices=[], velocities=True).shape == (
        0,
        4,
        3,
    )
    assert reader.frame == 1


def test_system_observables_distinguish_a_missing_reader_and_a_missing_series(
    rich_universe,
):
    import MDAnalysis as mda

    source = mda.Universe(rich_universe._topology.copy(), to_guess=())
    for item in (source, source.atoms[[2, 1]]):
        assert msm.get(item, n_structures=True) == 0
        assert msm.get(item, coordinates=True) is None
        assert msm.get(item, velocities=True) is None
    source.load_new(np.ones((2, 4, 3), dtype=np.float32), order="fac")
    assert msm.get(source, coordinates=True).shape == (2, 4, 3)
    assert msm.get(source, velocities=True) is None


def test_universe_structural_getters_preserve_frame_and_triclinic_geometry(
    rich_universe,
):
    rich_universe.trajectory[1]
    coordinates, velocities = msm.get(
        rich_universe,
        element="atom",
        selection=[2, 0],
        structure_indices=[2, 0],
        coordinates=True,
        velocities=True,
    )
    time, box, structure_id = msm.get(
        rich_universe,
        element="system",
        structure_indices=[2, 0],
        time=True,
        box=True,
        structure_id=True,
    )

    assert rich_universe.trajectory.frame == 1
    source_coordinates = rich_universe.trajectory.timeseries(order="fac")
    np.testing.assert_allclose(
        puw.get_value(coordinates, to_unit="angstrom"),
        source_coordinates[[2, 0]][:, [2, 0]],
    )
    np.testing.assert_allclose(
        puw.get_value(velocities, to_unit="angstrom/ps"),
        rich_universe.trajectory.velocity_array[[2, 0]][:, [2, 0]],
    )
    np.testing.assert_allclose(puw.get_value(time, to_unit="ps"), [9.0, 5.0])
    np.testing.assert_array_equal(structure_id, ["2", "0"])

    lengths, angles = msm.pbc.get_lengths_and_angles_from_box(box)
    np.testing.assert_allclose(
        puw.get_value(lengths, to_unit="angstrom"),
        [[22.0, 32.0, 42.0], [20.0, 30.0, 40.0]],
        atol=1.0e-5,
    )
    np.testing.assert_allclose(
        puw.get_value(angles, to_unit="degree"),
        [[82.0, 92.0, 102.0], [80.0, 90.0, 100.0]],
        atol=2.0e-5,
    )


def test_universe_to_molsys_keeps_canonical_topology_and_coordinates_aligned(
    rich_universe,
):
    output = msm.convert(
        rich_universe,
        to_form="molsysmt.MolSys",
        selection=[2, 0],
        structure_indices=[2, 0],
    )

    assert output.topology.atoms["atom_id"].tolist() == ["10", "12"]
    np.testing.assert_allclose(
        puw.get_value(output.structures.coordinates, to_unit="angstrom"),
        rich_universe.trajectory.timeseries(order="fac")[[2, 0]][:, [0, 2]],
    )
    np.testing.assert_array_equal(output.structures.structure_id, [2, 0])


def test_universe_self_conversion_materializes_requested_subset(rich_universe):
    output = msm.convert(
        rich_universe,
        to_form="MDAnalysis.Universe",
        selection=[3, 1],
        structure_indices=[2, 0],
    )

    assert output.atoms.ids.tolist() == [13, 11]
    assert len(output.trajectory) == 2
    np.testing.assert_allclose(
        [output.trajectory[index].time for index in range(2)], [9.0, 5.0]
    )
    np.testing.assert_allclose(
        output.trajectory.timeseries(order="fac"),
        rich_universe.trajectory.timeseries(order="fac")[[2, 0]][:, [3, 1]],
    )


def test_universe_iterator_preserves_source_frame(rich_universe):
    rich_universe.trajectory[2]
    iterator = msm.Iterator(
        rich_universe,
        selection=[0, 2],
        structure_indices=[2, 0],
        chunk=1,
        coordinates=True,
        velocities=True,
        time=True,
        structure_id=True,
        box=True,
    )
    output = list(iterator)

    assert rich_universe.trajectory.frame == 2
    assert len(output) == 2
    assert puw.get_value(output[0][0], to_unit="angstrom").shape == (1, 2, 3)
    assert puw.get_value(output[0][1], to_unit="angstrom/ps").shape == (1, 2, 3)
    np.testing.assert_allclose(puw.get_value(output[0][2], to_unit="ps"), [9.0])
    np.testing.assert_array_equal(output[0][3], [2])
    assert puw.get_value(output[0][4], to_unit="angstrom").shape == (1, 3, 3)


@pytest.mark.parametrize("target", ["molsysmt.Structures", "mdtraj.Trajectory"])
def test_requested_fields_share_visits_and_restore_cursor(
    rich_universe, monkeypatch, target
):
    if target == "mdtraj.Trajectory":
        pytest.importorskip("mdtraj")
    reader = rich_universe.trajectory
    reader[1]
    visits = []
    original = reader._read_frame

    def observe(index):
        visits.append(index)
        return original(index)

    monkeypatch.setattr(reader, "_read_frame", observe)
    rows, atoms = [2, 0, 2], [3, 0, 1, 0]
    result = msm.convert(
        rich_universe, to_form=target, selection=atoms, structure_indices=rows
    )
    assert visits == [2, 0, 2, 1]
    assert reader.frame == 1
    if target == "molsysmt.Structures":
        np.testing.assert_allclose(
            puw.get_value(result.coordinates, to_unit="angstrom"),
            reader.coordinate_array[rows][:, atoms],
        )
        np.testing.assert_allclose(
            puw.get_value(result.velocities, to_unit="angstrom/ps"),
            reader.velocity_array[rows][:, atoms],
        )
        np.testing.assert_allclose(
            puw.get_value(result.time, to_unit="ps"), [9.0, 5.0, 9.0]
        )
        lengths, angles = msm.pbc.get_lengths_and_angles_from_box(result.box)
        np.testing.assert_allclose(
            puw.get_value(lengths, to_unit="angstrom"),
            reader.dimensions_array[rows, :3],
            atol=1e-5,
        )
        np.testing.assert_allclose(
            puw.get_value(angles, to_unit="degree"),
            reader.dimensions_array[rows, 3:],
            atol=2e-5,
        )
    else:
        np.testing.assert_allclose(
            result.xyz, reader.coordinate_array[rows][:, [0, 1, 3]] / 10
        )
        np.testing.assert_allclose(result.time, [9.0, 5.0, 9.0])
        np.testing.assert_allclose(
            result.unitcell_lengths, reader.dimensions_array[rows, :3] / 10, atol=1e-6
        )


def test_reader_failure_restores_cursor(rich_universe, monkeypatch):
    reader = rich_universe.trajectory
    reader[1]
    original = reader._read_frame

    def fail_at_zero(index):
        if index == 0:
            raise RuntimeError("broken second read")
        return original(index)

    monkeypatch.setattr(reader, "_read_frame", fail_at_zero)
    with pytest.raises(RuntimeError, match="broken second read"):
        msm.convert(
            rich_universe, to_form="molsysmt.Structures", structure_indices=[2, 0]
        )
    assert reader.frame == 1


def test_incomplete_cell_does_not_discard_other_fields(rich_universe):
    reader = rich_universe.trajectory
    reader.dimensions_array[0] = 0
    output = msm.convert(
        rich_universe, to_form="molsysmt.Structures", structure_indices=[2, 0, 1]
    )
    assert output.box is None
    np.testing.assert_allclose(
        puw.get_value(output.velocities, to_unit="angstrom/ps"),
        reader.velocity_array[[2, 0, 1]],
    )
    np.testing.assert_allclose(
        puw.get_value(output.time, to_unit="ps"), [9.0, 5.0, 7.0]
    )


@pytest.mark.parametrize(
    "target", ["molsysmt.Structures", "molsysmt.MolSys", "mdtraj.Trajectory"]
)
def test_mixed_cells_are_reported_for_the_selected_source_structures(
    rich_universe, target
):
    if target == "mdtraj.Trajectory":
        pytest.importorskip("mdtraj")
    reader = rich_universe.trajectory
    reader.dimensions_array[0] = 0
    reader[1]
    frames = [2, 0, 2]
    output, report = msm.convert(
        rich_universe, to_form=target, structure_indices=frames, return_report=True
    )
    (box_issue,) = (issue for issue in report.issues if issue.attribute == "box")
    assert "1 of 2 selected source structures" in box_issue.reason
    assert "structures" in report.audited_scopes and report.outcome == "lossy"
    if target == "mdtraj.Trajectory":
        assert output.unitcell_vectors is None
        assert {"structure_id", "velocities"} <= {
            issue.attribute for issue in report.issues
        }
        np.testing.assert_array_equal(output.time, [9, 5, 9])
    else:
        series = output.structures if target == "molsysmt.MolSys" else output
        assert series.box is None
        np.testing.assert_array_equal(series.structure_id, frames)
    with pytest.raises(msm.NotCompatibleConversionError, match="box"):
        msm.convert(
            rich_universe, to_form=target, structure_indices=frames, strict=True
        )
    for index in (0, 2):
        _, homogeneous_report = msm.convert(
            rich_universe, to_form=target, structure_indices=[index], return_report=True
        )
        assert "box" not in {issue.attribute for issue in homogeneous_report.issues}
    assert reader.frame == 1


def test_materialized_subset_reports_partial_box_and_renumbered_structures(
    rich_universe,
):
    reader = rich_universe.trajectory
    reader.dimensions_array[0] = 0
    reader[1]
    output, report = msm.convert(
        rich_universe,
        to_form="MDAnalysis.Universe",
        structure_indices=[2, 0],
        return_report=True,
    )
    assert not report.is_exhaustive and report.outcome == "lossy"
    assert {"box", "structure_id"} <= {issue.attribute for issue in report.issues}
    assert output.trajectory[0].dimensions is None
    np.testing.assert_array_equal(
        output.trajectory.timeseries(order="fac"), reader.coordinate_array[[2, 0]]
    )
    np.testing.assert_array_equal([step.time for step in output.trajectory], [9, 5])
    assert reader.frame == 1


def test_dcd_selection_reads_only_requested_visits_and_restore(monkeypatch):
    """Exercise a file-backed reader with no velocities and repeated atom requests."""
    from pathlib import Path

    import MDAnalysis as mda

    path = Path(msm.__file__).parent / "data/dcd/traj_chicken_villin_HP35_solvated.dcd"
    n_atoms = mda.coordinates.DCD.DCDReader.parse_n_atoms(str(path))
    universe = mda.Universe.empty(n_atoms)
    universe.load_new(str(path))
    reader = universe.trajectory
    try:
        rows, atoms = [2, 0, 2], [n_atoms - 1, 3, 0, 3]
        xyz = np.stack([reader[i].positions[atoms].copy() for i in rows])
        times = np.array([reader[i].time for i in rows])
        cells = np.stack([reader[i].triclinic_dimensions.copy() for i in rows])
        reader[1]
        visits = []
        original = reader._read_frame

        def observe(index):
            visits.append(index)
            return original(index)

        monkeypatch.setattr(reader, "_read_frame", observe)
        result = msm.convert(
            universe,
            to_form="molsysmt.Structures",
            selection=atoms,
            structure_indices=rows,
        )
        assert visits == [2, 0, 2, 1]
        assert reader.frame == 1
        assert result.velocities is None
        visits.clear()
        iterator = msm.Iterator(
            universe,
            selection=atoms,
            chunk=2,
            structure_indices=rows * 25,
            coordinates=True,
            time=True,
            box=True,
        )
        assert visits == []
        first_xyz, first_time, first_box = next(iterator)
        assert visits == [2, 0, 1] and reader.frame == 1
        np.testing.assert_allclose(
            puw.get_value(first_xyz, to_unit="angstrom"), xyz[:2], atol=1e-5
        )
        np.testing.assert_allclose(
            puw.get_value(first_time, to_unit="ps"), times[:2], atol=1e-5
        )
        np.testing.assert_allclose(
            puw.get_value(first_box, to_unit="angstrom"), cells[:2], atol=1e-5
        )
        np.testing.assert_allclose(
            puw.get_value(result.coordinates, to_unit="angstrom"), xyz, atol=1e-5
        )
        np.testing.assert_allclose(
            puw.get_value(result.time, to_unit="ps"), times, atol=1e-5
        )
        np.testing.assert_allclose(
            puw.get_value(result.box, to_unit="angstrom"), cells, atol=1e-5
        )
    finally:
        reader.close()


def test_universe_iterator_reads_only_active_chunk_with_order_and_repeated_positions(
    rich_universe, monkeypatch
):
    reader = rich_universe.trajectory
    reader[1]
    original = reader._read_frame
    visits = []

    def observe(index):
        visits.append(index)
        return original(index)

    monkeypatch.setattr(reader, "_read_frame", observe)
    selected = [2, 0, 2, 1, 2, 0, 1]
    atoms = [3, 0, 1, 0]
    iterator = msm.Iterator(
        rich_universe,
        selection=atoms,
        structure_indices=selected,
        start=0,
        stop=6,
        step=2,
        chunk=2,
        coordinates=True,
        velocities=True,
        time=True,
        box=True,
        structure_id=True,
        structure_index=True,
        output_type="dictionary",
    )
    assert visits == []
    first = next(iterator).copy()
    assert visits == [2, 2, 1] and reader.frame == 1
    assert first["structure_index"] == [0, 2]
    np.testing.assert_array_equal(first["structure_id"], [2, 2])
    np.testing.assert_allclose(puw.get_value(first["time"], to_unit="ps"), [9, 9])
    np.testing.assert_allclose(
        puw.get_value(first["velocities"], to_unit="angstrom/ps"),
        reader.velocity_array[[2, 2]][:, atoms],
    )
    assert first["box"].shape == (2, 3, 3)
    reader[0]
    second = next(iterator)
    assert visits == [2, 2, 1, 0, 2, 0] and reader.frame == 0
    assert second["structure_index"] == [4]
    assert second["coordinates"].shape == (1, 4, 3)
    np.testing.assert_allclose(
        puw.get_value(first["coordinates"], to_unit="angstrom"),
        reader.coordinate_array[[2, 2]][:, atoms],
    )
    with pytest.raises(StopIteration):
        next(iterator)
    assert visits == [2, 2, 1, 0, 2, 0]


def test_universe_iterator_skips_reader_for_labels_and_empty_axis(
    rich_universe, monkeypatch
):
    def fail(index):
        pytest.fail(f"unexpected reader visit at {index}")

    monkeypatch.setattr(rich_universe.trajectory, "_read_frame", fail)
    assert (
        list(
            msm.Iterator(rich_universe, structure_indices=[], chunk=2, coordinates=True)
        )
        == []
    )
    chunks = list(
        msm.Iterator(
            rich_universe, structure_indices=[2, 0, 2], chunk=2, structure_id=True
        )
    )
    assert [part.tolist() for part in chunks] == [[2, 0], [2]]


def test_universe_iterator_failure_restores_the_cursor_of_each_read(
    rich_universe, monkeypatch
):
    reader = rich_universe.trajectory
    reader[1]
    original = reader._read_frame

    def fail_at_zero(index):
        if index == 0:
            raise RuntimeError("failed during this chunk")
        return original(index)

    monkeypatch.setattr(reader, "_read_frame", fail_at_zero)
    iterator = msm.Iterator(
        rich_universe, structure_indices=[2, 2, 2, 0], chunk=2, coordinates=True
    )
    first = next(iterator)
    assert reader.frame == 1
    with pytest.raises(RuntimeError, match="failed during this chunk"):
        next(iterator)
    assert reader.frame == 1
    np.testing.assert_allclose(
        puw.get_value(first, to_unit="angstrom"), reader.coordinate_array[[2, 2]]
    )


def test_universe_iterator_optional_cell_coverage_is_local_to_chunk(rich_universe):
    reader = rich_universe.trajectory
    reader[1]
    reader.dimensions_array[0] = 0
    iterator = msm.Iterator(
        rich_universe, structure_indices=[2, 0, 1], chunk=2, coordinates=True, box=True
    )
    coords, box = next(iterator)
    assert coords.shape[0] == 2 and box is None and reader.frame == 1
    coords, box = next(iterator)
    assert coords.shape[0] == 1 and box.shape == (1, 3, 3) and reader.frame == 1
