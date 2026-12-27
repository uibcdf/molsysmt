"""Check live MDTraj HDF5 queries against source rows and read intervals."""

from contextlib import nullcontext

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError

md = pytest.importorskip("mdtraj")


def _observe(monkeypatch):
    calls = []
    reader = md.formats.HDF5TrajectoryFile
    read = reader.read

    def observe(self, *args, **kwargs):
        indices = kwargs.get("atom_indices")
        calls.append(
            (
                self.tell(),
                kwargs.get("n_frames"),
                None if indices is None else list(indices),
            )
        )
        return read(self, *args, **kwargs)

    monkeypatch.setattr(reader, "read", observe)
    return calls


@pytest.mark.parametrize("handle", [False, True])
def test_mixed_query_visits_each_source_run_once(
    mdtraj_hdf5_small_files, handle, monkeypatch
):
    path = mdtraj_hdf5_small_files["complete"]
    with md.open(str(path)) as reader:
        data = reader.read()
        atoms = list(reader.topology.atoms)
    original = path.read_bytes()
    with md.open(str(path)) if handle else nullcontext(path) as item:
        if handle:
            item.seek(2)
        calls = _observe(monkeypatch)
        selected = [3, 1, 3]
        rows = [4, 0, 1, 4]
        settings = dict(element="atom", selection=selected, structure_indices=rows)
        labels = msm.get(item, **settings, atom_name=True, group_index=True)
        assert labels == [
            [atoms[i].name for i in selected],
            [atoms[i].residue.index for i in selected],
        ]
        assert calls == []
        fields = msm.get(
            item,
            **settings,
            atom_index=True,
            atom_name=True,
            coordinates=True,
            velocities=True,
            structure_index=True,
            n_atoms=True,
            box=True,
            box_lengths=True,
            temperature=True,
            time=True,
            kinetic_energy=True,
            potential_energy=True,
            total_energy=True,
            output_type="dictionary",
        )
        assert fields["atom_name"] == labels[0]
        assert fields["atom_index"] == selected and fields["n_atoms"] == 3
        assert fields["structure_index"] == rows
        for name, unit in (("coordinates", "nm"), ("velocities", "nm/ps")):
            np.testing.assert_array_equal(
                puw.get_value(fields[name], to_unit=unit),
                getattr(data, name)[rows][:, selected],
            )
        np.testing.assert_allclose(
            puw.get_value(fields["box_lengths"], to_unit="nm"), data.cell_lengths[rows]
        )
        for name, unit, values in (
            ("time", "ps", data.time),
            ("temperature", "K", data.temperature),
            ("kinetic_energy", "kJ/mol", data.kineticEnergy),
            ("potential_energy", "kJ/mol", data.potentialEnergy),
            ("total_energy", "kJ/mol", data.kineticEnergy + data.potentialEnergy),
        ):
            np.testing.assert_array_equal(
                puw.get_value(fields[name], to_unit=unit), values[rows]
            )
        assert calls == [(0, 2, [1, 3]), (4, 1, [1, 3])]
        if handle:
            assert item.tell() == 2
        with pytest.raises(ArgumentError):
            msm.get(item, selection=[4], coordinates=True, atom_name=True)
        with pytest.raises(ArgumentError):
            msm.get(item, structure_indices=[5], time=True, coordinates=True)
        assert len(calls) == 2
        if handle:
            assert item.tell() == 2
    assert path.read_bytes() == original


@pytest.mark.parametrize("handle", [False, True])
def test_absent_fields_and_empty_structure_selection(
    mdtraj_hdf5_small_files, handle, monkeypatch
):
    path = mdtraj_hdf5_small_files["minimal"]
    with md.open(str(path)) if handle else nullcontext(path) as item:
        if handle:
            item.seek(2)
        calls = _observe(monkeypatch)
        optional = {
            "time",
            "temperature",
            "velocities",
            "box",
            "box_volume",
            "box_lengths",
            "box_angles",
            "box_shape",
            "kinetic_energy",
            "potential_energy",
            "total_energy",
        }
        assert optional <= set(msm.get_attributes(item, include_none=True))
        assert not optional.intersection(msm.get_attributes(item))
        assert not msm.has_attribute(item, "velocities")
        assert msm.has_attribute(item, "time", include_none=True)
        values = msm.get(
            item,
            element="atom",
            selection=[2, 2],
            structure_indices=[],
            structure_index=True,
            coordinates=True,
            **dict.fromkeys(optional, True),
            output_type="dictionary",
        )
        assert all(values[key] is None for key in optional)
        assert values["coordinates"].shape == (0, 2, 3)
        assert values["structure_index"] == []
        assert not calls
        if handle:
            assert item.tell() == 2


@pytest.mark.parametrize("handle", [False, True])
def test_coordinates_without_embedded_inventory(tmp_path, handle, monkeypatch):
    path = tmp_path / "bare.h5"
    xyz = np.arange(45, dtype=np.float32).reshape(3, 5, 3)
    with md.formats.HDF5TrajectoryFile(str(path), "w") as writer:
        writer.write(coordinates=xyz)
    with md.open(str(path)) if handle else nullcontext(path) as item:
        if handle:
            item.seek(1)
        calls = _observe(monkeypatch)
        assert msm.get(item, n_atoms=True, n_structures=True) == [5, 3]
        assert not msm.has_attribute(item, "atom_name")
        assert msm.has_attribute(item, "coordinates")
        assert calls == []
        with puw.context(standard_units=["pm"]):
            selected, xyz_out, time = msm.get(
                item,
                selection=[4, 0, 4],
                structure_indices=[2, 0, 2],
                atom_index=True,
                coordinates=True,
                time=True,
            )
            assert selected == [4, 0, 4] and time is None
            np.testing.assert_allclose(
                puw.get_value(xyz_out), xyz[[2, 0, 2]][:, [4, 0, 4]] * 1000, rtol=1e-6
            )
        assert calls == [(0, 1, [0, 4]), (2, 1, [0, 4])]
        if handle:
            assert item.tell() == 1


@pytest.mark.parametrize("handle", [False, True])
def test_pentalanine_joint_query_has_no_synthetic_labels_and_no_full_reads(
    handle, monkeypatch
):
    path = msm.systems["pentalanine"]["traj_pentalanine.h5"]
    with md.open(str(path)) if handle else nullcontext(path) as item:
        if handle:
            item.seek(17)
        calls = _observe(monkeypatch)
        opened = []
        md_open = md.open

        def tracked(*args, **kwargs):
            reader = md_open(*args, **kwargs)
            opened.append(reader)
            return reader

        monkeypatch.setattr(md, "open", tracked)
        fields = msm.get(
            item,
            selection=[3, 0, 3],
            structure_indices=[4999, 0, 4999],
            atom_id=True,
            atom_name=True,
            chain_id=True,
            coordinates=True,
            box=True,
            time=True,
            output_type="dictionary",
        )
        assert fields["atom_name"] == ["H3", "H1", "H3"]
        assert fields["chain_id"] == fields["atom_id"] == [None] * 3
        assert fields["coordinates"].shape == (3, 3, 3)
        assert calls == [(0, 1, [0, 3]), (4999, 1, [0, 3])]
        if handle:
            assert not opened and item.tell() == 17
        else:
            assert len(opened) == 1 and not opened[0]._handle.isopen


def test_failed_joint_query_restores_borrowed_cursor(
    mdtraj_hdf5_small_files, monkeypatch
):
    with md.open(str(mdtraj_hdf5_small_files["complete"])) as reader:
        reader.seek(3)
        original = reader.read

        def fail(**kwargs):
            original(**kwargs)
            raise OSError("interrupted query")

        monkeypatch.setattr(reader, "read", fail)
        with pytest.raises(OSError, match="interrupted query"):
            msm.get(
                reader,
                selection=[3, 1],
                structure_indices=[0, 2],
                atom_name=True,
                coordinates=True,
                time=True,
            )
        assert reader.tell() == 3


def test_chain_identity_does_not_advertise_a_stored_name(mdtraj_hdf5_small_files):
    path = str(mdtraj_hdf5_small_files["complete"])
    with md.formats.HDF5TrajectoryFile(path, "r") as reader:
        reader.seek(2)
        for source in (path, reader):
            assert "chain_id" in msm.get_attributes(source, include_none=True)
            assert not msm.has_attribute(source, "chain_name", include_none=True)
            assert "chain_name" not in msm.get_attributes(source)
        assert reader.tell() == 2
