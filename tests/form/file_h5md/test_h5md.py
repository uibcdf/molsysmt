"""Exercise H5MD structural reads through the public adapters."""

import h5py
import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt.form import _dict_modules, load_converter

EDGES = {("file:h5md", "molsysmt.Structures")}


def _quantity(values, unit):
    return puw.get_value(values, to_unit=unit)


def _element(group, name, values, steps, times, *, unit=None, time_unit=None):
    series = group.create_group(name)
    dataset = series.create_dataset("value", data=values)
    if unit is not None:
        dataset.attrs["unit"] = unit
    series["step"] = steps
    series["time"] = times
    if time_unit is not None:
        series["time"].attrs["unit"] = time_unit
    return series


@pytest.fixture
def trajectory(tmp_path):
    path = tmp_path / "sample.h5md"
    positions = np.arange(36, dtype=np.float64).reshape(3, 4, 3) / 4
    velocities = positions * -2
    boxes = np.array([np.diag([i, i + 1, i + 2]) for i in (3.0, 4.0, 5.0)])
    steps = [100, 120, 140]
    times = [0.05, 0.06, 0.07]
    with h5py.File(path, "w") as file:
        metadata = file.create_group("h5md")
        metadata.attrs["version"] = [1, 0]
        metadata.create_group("creator").attrs["name"] = "example"
        particles = file.create_group("particles/system")
        position = _element(
            particles,
            "position",
            positions * 10,
            steps,
            np.array(times) * 1000,
            unit="angstrom",
            time_unit="fs",
        )
        velocity = particles.create_group("velocity")
        velocity.create_dataset("value", data=velocities).attrs["unit"] = "nm/ps"
        for axis in ("step", "time"):
            velocity[axis] = position[axis]
        _element(
            particles.create_group("box"),
            "edges",
            boxes,
            steps,
            times,
            unit="nm",
            time_unit="ps",
        )
        particles.create_group("force")["value"] = np.zeros_like(positions)
    return path, positions, velocities, boxes, np.array(steps), np.array(times)


def test_reads_ordered_and_repeated_axes_and_persists_h5msm(trajectory, tmp_path):
    path, positions, velocities, boxes, steps, times = trajectory
    rows, atoms = [2, 0, 2], [3, 0, 3]
    assert msm.get_form(path) == "file:h5md"
    adapter = _dict_modules["file:h5md"]
    converter = load_converter(adapter, adapter._convert_to["molsysmt.Structures"])
    direct = converter(path, atom_indices=atoms, structure_indices=rows)
    assert msm.get_form(direct) == "molsysmt.Structures"
    assert msm.get(path, n_atoms=True, n_structures=True) == [4, 3]
    assert msm.get(path, element="atom", selection=atoms, n_atoms=True) == len(atoms)
    assert msm.get(path, element="atom", selection=atoms, atom_index=True) == atoms
    assert msm.get(path, structure_indices=rows, structure_index=True) == rows
    assert msm.get(path, n_structures=True, structure_indices=[2, 0, 2]) == 3
    with puw.context(standard_units=["pm", "fs", "e"]):
        native = msm.convert(
            path, to_form="molsysmt.Structures", selection=atoms, structure_indices=rows
        )
        assert puw.has_unit(native.coordinates, "nm")
        coordinates = msm.get(
            path, coordinates=True, selection=atoms, structure_indices=rows
        )
        assert puw.has_unit(coordinates, "pm")
        np.testing.assert_allclose(
            _quantity(coordinates, "nm"), positions[rows][:, atoms], atol=1e-12
        )
    target = tmp_path / "selected.h5msm"
    msm.convert(native, to_form=target)
    reopened = msm.h5msm.read(target).structures
    for value in (direct, native, reopened):
        np.testing.assert_array_equal(value.structure_id, steps[rows])
        np.testing.assert_allclose(
            _quantity(value.time, "ps"), times[rows], rtol=0, atol=1e-12
        )
        np.testing.assert_allclose(
            _quantity(value.coordinates, "nm"),
            positions[rows][:, atoms],
            rtol=0,
            atol=1e-12,
        )
        np.testing.assert_allclose(
            _quantity(value.velocities, "nm/ps"),
            velocities[rows][:, atoms],
            rtol=0,
            atol=1e-12,
        )
        np.testing.assert_array_equal(_quantity(value.box, "nm"), boxes[rows])
    empty = msm.convert(
        path, to_form="molsysmt.Structures", selection=[], structure_indices=[]
    )
    assert empty.coordinates.shape == (0, 0, 3)


def test_joint_query_reads_only_the_selected_axes_once(trajectory, monkeypatch):
    from molsysmt.native.h5md_file_handler import H5mdFileHandler

    path, positions, velocities, boxes, steps, times = trajectory
    rows, atoms = [2, 0, 2], [3, 0, 3]
    calls = []
    original = H5mdFileHandler.read_structures

    def observe(reader, atom_indices, structure_indices, **kwargs):
        calls.append((atom_indices, structure_indices))
        return original(reader, atom_indices, structure_indices, **kwargs)

    monkeypatch.setattr(H5mdFileHandler, "read_structures", observe)
    with puw.context(standard_units=["pm", "fs", "e"]):
        result = msm.get(
            path,
            element="atom",
            selection=atoms,
            structure_indices=rows,
            output_type="dictionary",
            coordinates=True,
            velocities=True,
            time=True,
            box=True,
            atom_index=True,
            structure_index=True,
            structure_id=True,
            n_atoms=True,
            n_structures=True,
        )
        assert puw.has_unit(result["coordinates"], "pm")
        assert puw.has_unit(result["time"], "fs")
        assert result["atom_index"] == atoms
        assert result["structure_index"] == rows
        assert result["structure_id"] == list(map(str, steps[rows]))
        assert result["n_atoms"] == result["n_structures"] == 3
        np.testing.assert_allclose(
            _quantity(result["coordinates"], "nm"), positions[rows][:, atoms]
        )
        np.testing.assert_allclose(
            _quantity(result["velocities"], "nm/ps"), velocities[rows][:, atoms]
        )
        np.testing.assert_allclose(_quantity(result["box"], "nm"), boxes[rows])
        np.testing.assert_allclose(_quantity(result["time"], "ps"), times[rows])
    assert calls == [(atoms, rows)]
    assert msm.get(
        path, structure_indices=[], n_structures=True, structure_index=True
    ) == [0, []]
    assert calls == [(atoms, rows)]


def test_iterates_in_chunks_and_preserves_missing_velocity(trajectory):
    path, positions, velocities, _, _, _ = trajectory
    rows = [2, 0, 2]
    chunks = [
        (_quantity(coords, "nm"), _quantity(speed, "nm/ps"))
        for coords, speed in msm.Iterator(
            path,
            coordinates=True,
            velocities=True,
            selection=[0, 2],
            structure_indices=rows,
            chunk=2,
        )
    ]
    for column, expected in enumerate((positions, velocities)):
        np.testing.assert_allclose(
            np.concatenate([chunk[column] for chunk in chunks]),
            expected[rows][:, [0, 2]],
            rtol=0,
            atol=1e-12,
        )
    with h5py.File(path, "r+") as file:
        group = file["particles/system/velocity"]
        del group["step"]
        group["step"] = [100, 121, 140]
    assert not msm.has_attribute(path, "velocities")
    assert msm.convert(path, to_form="molsysmt.Structures").velocities is None


def test_rejects_unknown_units_and_mapped_box_on_other_steps(trajectory):
    path, *_ = trajectory
    with h5py.File(path, "r+") as file:
        position = file["particles/system/position/value"]
        position.attrs["unit"] = "unknown"
    with pytest.raises(ValueError, match="unsupported H5MD unit"):
        msm.convert(path, to_form="molsysmt.Structures")
    with h5py.File(path, "r+") as file:
        position = file["particles/system/position/value"]
        position.attrs["unit"] = "angstrom"
        edges = file["particles/system/box/edges"]
        edges["step"][1] = 200
    with pytest.raises(ValueError, match="do not align"):
        msm.convert(path, to_form="molsysmt.Structures")


def test_projects_the_same_fixed_cell_on_each_requested_structure(trajectory):
    path, *_ = trajectory
    with h5py.File(path, "r+") as file:
        box = file["particles/system/box"]
        del box["edges"]
        box.create_dataset("edges", data=[31.0, 42.0, 53.0]).attrs["unit"] = "angstrom"
    answer = msm.convert(
        path, to_form="molsysmt.Structures", structure_indices=[2, 0, 2]
    )
    expected = np.repeat(np.diag([3.1, 4.2, 5.3])[None], 3, axis=0)
    np.testing.assert_allclose(
        _quantity(answer.box, "nm"), expected, rtol=0, atol=1e-12
    )


def test_records_projection_with_compiled_tpr_and_gromacs_units(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    demo = msm.systems["187L GROMACS"]
    path = tmp_path / "projection.h5md"
    source = msm.convert(demo["187l.trr"], to_form="molsysmt.Structures")
    with h5py.File(path, "w") as file:
        metadata = file.create_group("h5md")
        metadata.attrs["version"] = [1, 0]
        metadata.create_group("creator").attrs["name"] = "GROMACS"
        group = file.create_group("particles/system")
        steps, times = source.structure_id, _quantity(source.time, "ps")
        _element(group, "position", _quantity(source.coordinates, "nm"), steps, times)
        _element(
            group.create_group("box"),
            "edges",
            _quantity(source.box, "nm"),
            steps,
            times,
        )
        group.create_group("force").create_dataset(
            "value", shape=(1, source.n_atoms, 3), dtype=np.float64
        )
    rows = [2, 0, 2]
    output, receipt = msm.convert(
        [demo["187l.tpr"], path],
        to_form="molsysmt.MolSys",
        structure_indices=rows,
        return_recorda=True,
    )
    assert output.topology.n_atoms == source.n_atoms
    np.testing.assert_array_equal(
        _quantity(output.structures.coordinates, "nm"),
        _quantity(source.coordinates, "nm")[rows],
    )
    view = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    (leg,) = [
        item
        for operation in view.operations
        for item in operation["outputs"].get("conversion_path", ())
        if item.get("trajectory_read", {}).get("format") == "h5md"
    ]
    assert leg["trajectory_read"]["creator"] == "GROMACS"
    assert leg["trajectory_read"]["velocity_coverage"] == "absent"
    assert leg["trajectory_read"]["omitted_force_samples"] == 1
    target = tmp_path / "composed.h5msm"
    msm.convert([demo["187l.tpr"], path], to_form=target, structure_indices=rows)
    reopened = msm.h5msm.read(target)
    np.testing.assert_array_equal(
        reopened.topology.atoms.atom_name, output.topology.atoms.atom_name
    )
    np.testing.assert_array_equal(
        _quantity(reopened.structures.coordinates, "nm"),
        _quantity(source.coordinates, "nm")[rows],
    )
