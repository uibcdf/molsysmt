"""Check both selection contracts against an independent, complete provider read."""

from contextlib import nullcontext

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw

md = pytest.importorskip("mdtraj")


@pytest.mark.parametrize("handle", [True, False])
@pytest.mark.parametrize("inventory", [True, False])
def test_report_distinguishes_omitted_from_absent_topology(
    mdtraj_hdf5_small_files, handle, inventory, tmp_path, monkeypatch
):
    path = mdtraj_hdf5_small_files["complete"]
    if not inventory:
        path = tmp_path / "coordinates.h5"
        with md.formats.HDF5TrajectoryFile(str(path), "w") as writer:
            writer.write(coordinates=np.zeros((5, 4, 3), dtype=np.float32))
    with md.open(str(path)) if handle else nullcontext(str(path)) as item:
        if handle:
            item.seek(2)
        options = dict(to_form="molsysmt.Structures", structure_indices=[4, 0, 4])
        result, report = msm.convert(item, return_report=True, **options)
        assert result.coordinates.shape == (3, 4, 3)
        assert report.is_lossy is inventory
        assert "topology" in report.audited_scopes
        if inventory:
            assert {issue.attribute for issue in report.issues} == {
                "topology",
                "bonded_atom_pairs",
            }

            def forbid_read(*args, **kwargs):
                pytest.fail("Strict preflight should reject before reading coordinates")

            monkeypatch.setattr(md.formats.HDF5TrajectoryFile, "read", forbid_read)
            with pytest.raises(msm.NotCompatibleConversionError):
                msm.convert(item, strict=True, **options)
            topology, report = msm.convert(
                item, to_form="mdtraj.Topology", return_report=True
            )
            assert topology.n_atoms == 4
            assert {issue.attribute for issue in report.issues} == {
                "coordinates",
                "velocities",
                "time",
                "box",
                "temperature",
                "kinetic_energy",
                "potential_energy",
            }
        else:
            assert not report.issues
            assert msm.convert(item, strict=True, **options).coordinates.shape == (
                3,
                4,
                3,
            )
        if handle:
            assert item.tell() == 2


@pytest.mark.parametrize("handle", [True, False])
@pytest.mark.parametrize(
    "atoms, rows", [([3, 1, 3], [4, 0, 4]), ([], [3, 1]), ([3, 1, 3], [])]
)
def test_independent_query_and_inventory_axes(
    mdtraj_hdf5_small_files, handle, atoms, rows
):
    path = mdtraj_hdf5_small_files["complete"]
    original = path.read_bytes()
    with md.open(str(path)) as reader:
        source = reader.read()
    with md.open(str(path)) if handle else nullcontext(str(path)) as item:
        if handle:
            item.seek(2)
        selection = dict(selection=atoms, structure_indices=rows)
        fields = msm.get(
            item,
            element="atom",
            coordinates=True,
            velocities=True,
            output_type="dictionary",
            **selection,
        )
        query = msm.convert(item, to_form="molsysmt.Structures", **selection)
        joined = msm.convert(item, to_form="molsysmt.MolSys", **selection)
        retained = sorted(set(atoms))
        assert joined.topology.n_atoms == len(retained)
        for name, unit in [("coordinates", "nm"), ("velocities", "nm/ps")]:
            raw = getattr(source, name)[rows]
            np.testing.assert_array_equal(
                puw.get_value(fields[name], to_unit=unit), raw[:, atoms]
            )
            np.testing.assert_array_equal(
                puw.get_value(getattr(query, name), to_unit=unit), raw[:, atoms]
            )
            actual = puw.get_value(getattr(joined.structures, name), to_unit=unit)
            np.testing.assert_array_equal(actual, raw[:, retained])
        for obj in (query, joined.structures):
            for name, stored, unit in [
                ("time", "time", "ps"),
                ("temperature", "temperature", "K"),
                ("kinetic_energy", "kineticEnergy", "kJ/mol"),
                ("potential_energy", "potentialEnergy", "kJ/mol"),
            ]:
                np.testing.assert_array_equal(
                    puw.get_value(getattr(obj, name), to_unit=unit),
                    getattr(source, stored)[rows],
                )
            np.testing.assert_allclose(
                puw.get_value(obj.box, to_unit="nm"),
                source.cell_lengths[rows, :, None] * np.eye(3),
                atol=1e-6,
            )
        if handle:
            assert item.tell() == 2
    assert path.read_bytes() == original


def test_native_projection_reads_selected_runs_once_and_restores_on_failure(
    mdtraj_hdf5_small_files, monkeypatch
):
    with md.open(str(mdtraj_hdf5_small_files["complete"])) as reader:
        read = reader.read
        reader.seek(2)
        calls = []

        def observe(*, n_frames, atom_indices):
            calls.append((reader.tell(), n_frames, list(atom_indices)))
            if len(calls) == 4:
                reader.seek(0)
                raise OSError("interrupted read")
            return read(n_frames=n_frames, atom_indices=atom_indices)

        monkeypatch.setattr(reader, "read", observe)
        kwargs = dict(
            to_form="molsysmt.MolSys",
            selection=[3, 1, 3],
            structure_indices=[4, 0, 1, 4],
        )
        msm.convert(reader, **kwargs)
        assert calls == [(0, 2, [1, 3]), (4, 1, [1, 3])]
        assert reader.tell() == 2
        with pytest.raises(OSError, match="interrupted read"):
            msm.convert(reader, **kwargs)
        assert reader.tell() == 2


def test_recorda_distinguishes_request_from_stored_inventory(
    mdtraj_hdf5_small_files, tmp_path, monkeypatch
):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    result, view = msm.convert(
        str(mdtraj_hdf5_small_files["complete"]),
        to_form="molsysmt.MolSys",
        selection=[3, 1, 3],
        structure_indices=[4, 0, 4],
        return_recorda=True,
    )
    step = view.operations[0]["outputs"]["conversion_path"][0]
    assert step["adapter_indices"] == {
        "atom_indices": [3, 1, 3],
        "structure_indices": [4, 0, 4],
    }
    assert step["mdtraj_inventory"]["source_atom_indices"] == [1, 3]
    assert result.topology.n_atoms == step["mdtraj_inventory"]["n_atoms"] == 2
