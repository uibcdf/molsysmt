"""Regression tests for structural attributes in MDTraj HDF5 files."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import systems

md = pytest.importorskip("mdtraj")


def _values(quantity, unit):
    return msm.pyunitwizard.get_value(quantity, to_unit=unit)


def test_h5_path_iterator_closes_private_readers_and_keeps_source_axes(
    mdtraj_hdf5_small_files, monkeypatch
):
    path = mdtraj_hdf5_small_files["complete"]
    rows, atoms = [2, 0, 2], [3, 1, 3]
    with md.open(str(path)) as reader:
        stored = reader.read()
    assert not msm.has_attribute(path, "structure_id")
    assert msm.get(path, structure_id=True) is None
    opened = []
    original = md.formats.HDF5TrajectoryFile.__init__

    def observe(reader, *args, **kwargs):
        original(reader, *args, **kwargs)
        opened.append(reader)

    monkeypatch.setattr(md.formats.HDF5TrajectoryFile, "__init__", observe)
    cursor = msm.Iterator(
        path,
        selection=atoms,
        structure_indices=rows,
        chunk=2,
        output_type="dictionary",
        velocities=True,
        time=True,
        structure_index=True,
    )
    first = next(cursor)
    assert opened and all(not handle._open for handle in opened)
    second = next(cursor)
    assert all(not handle._open for handle in opened)
    for block, indices in zip((first, second), (rows[:2], rows[2:]), strict=True):
        np.testing.assert_array_equal(block["structure_index"], indices)
        np.testing.assert_array_equal(
            _values(block["time"], "ps"), stored.time[indices]
        )
        np.testing.assert_array_equal(
            _values(block["velocities"], "nm/ps"), stored.velocities[indices][:, atoms]
        )


def test_coordinates_support_atom_and_structure_subsets():
    path = systems["pentalanine"]["traj_pentalanine.h5"]
    atom_indices = [4, 6, 8, 14]
    structure_indices = [0, 1000, 4999]
    expected = md.load(str(path)).xyz[structure_indices][:, atom_indices, :]

    observed = msm.get(
        path,
        element="atom",
        selection=atom_indices,
        structure_indices=structure_indices,
        coordinates=True,
    )

    assert _values(observed, "nm").shape == (3, 4, 3)
    np.testing.assert_allclose(_values(observed, "nm"), expected, rtol=0.0, atol=1.0e-7)


def test_frame_metadata_matches_mdtraj_hdf5_fields():
    path = systems["pentalanine"]["traj_pentalanine.h5"]
    structure_indices = [0, 2500, 4999]
    with md.open(str(path)) as handle:
        frames = handle.read()

    observed = msm.get(
        path,
        element="system",
        structure_indices=structure_indices,
        time=True,
        box=True,
        temperature=True,
        kinetic_energy=True,
        potential_energy=True,
        total_energy=True,
        output_type="dictionary",
    )

    np.testing.assert_allclose(
        _values(observed["time"], "ps"),
        frames.time[structure_indices],
        rtol=0.0,
        atol=1.0e-7,
    )
    np.testing.assert_allclose(
        _values(observed["temperature"], "K"),
        frames.temperature[structure_indices],
        rtol=0.0,
        atol=1.0e-6,
    )
    np.testing.assert_allclose(
        _values(observed["kinetic_energy"], "kJ/mol"),
        frames.kineticEnergy[structure_indices],
        rtol=0.0,
        atol=1.0e-5,
    )
    np.testing.assert_allclose(
        _values(observed["potential_energy"], "kJ/mol"),
        frames.potentialEnergy[structure_indices],
        rtol=0.0,
        atol=1.0e-5,
    )
    np.testing.assert_allclose(
        _values(observed["total_energy"], "kJ/mol"),
        frames.kineticEnergy[structure_indices]
        + frames.potentialEnergy[structure_indices],
        rtol=0.0,
        atol=1.0e-5,
    )
    assert _values(observed["box"], "nm").shape == (3, 3, 3)
