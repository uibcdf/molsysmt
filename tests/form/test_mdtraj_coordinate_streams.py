"""Check provider coordinate streams against a small known ensemble."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw


@pytest.mark.parametrize("suffix", ["dcd", "xtc"])
def test_atom_counts_use_the_selected_axis(tmp_path, mdtraj_selection_ensemble, suffix):
    md = pytest.importorskip("mdtraj")
    path = tmp_path / ("ensemble." + suffix)
    source = mdtraj_selection_ensemble
    source.save(str(path))
    structures = msm.convert(path, to_form="molsysmt.Structures")
    with md.open(str(path)) as reader:
        reader.seek(2)
        for item in (
            path,
            reader,
            structures,
            msm.convert(structures, to_form="molsysmt.StructuresDict"),
        ):
            assert msm.get(item, element="atom", n_atoms=True) == source.n_atoms
            assert msm.get(item, element="atom", selection=[], n_atoms=True) == 0
            assert msm.get(item, element="atom", selection=[2, 0, 2], n_atoms=True) == 3
            assert msm.get(item, element="atom", atom_index=True) == list(
                range(source.n_atoms)
            )
            assert msm.get(
                item, element="atom", selection=[2, 0, 2], atom_index=True
            ) == [2, 0, 2]
            assert msm.get(item, structure_indices=[3, 0, 3], structure_index=True) == [
                3,
                0,
                3,
            ]
            assert list(
                msm.Iterator(
                    item, element="atom", selection=[2, 0, 2], atom_index=True, chunk=2
                )
            ) == [[2, 0], [2]]
            count, xyz = msm.get(
                item,
                selection=[2, 0, 2],
                structure_indices=[3, 0],
                n_atoms=True,
                coordinates=True,
            )
            assert count == 3 and xyz.shape == (2, 3, 3)
            with pytest.raises(msm.ArgumentError):
                msm.get(item, element="atom", selection=[source.n_atoms], n_atoms=True)
        assert reader.tell() == 2


@pytest.mark.parametrize("suffix", ["dcd", "xtc"])
@pytest.mark.parametrize("length,time", [("nm", "ps"), ("pm", "fs")])
def test_coordinate_stream_preserves_selected_geometry(
    tmp_path, mdtraj_selection_ensemble, suffix, length, time
):
    import mdtraj as md

    path = tmp_path / ("ensemble." + suffix)
    getattr(mdtraj_selection_ensemble, "save_" + suffix)(str(path))
    units = [
        length if u == "nm" else time if u == "ps" else u
        for u in puw.configure.get_standard_units()
    ]
    with md.open(str(path), mode="r") as reader, puw.context(standard_units=units):
        blocks = [
            dict(block)
            for block in msm.Iterator(
                reader,
                selection=[1, 3],
                structure_indices=[4, 0, 4],
                chunk=2,
                output_type="dictionary",
                coordinates=True,
                box=True,
            )
        ]
        assert [b["coordinates"].shape for b in blocks] == [(2, 2, 3), (1, 2, 3)]
        xyz = np.concatenate(
            [puw.get_value(b["coordinates"], to_unit="nm") for b in blocks]
        )
        box = np.concatenate([puw.get_value(b["box"], to_unit="nm") for b in blocks])
        np.testing.assert_allclose(
            xyz, mdtraj_selection_ensemble.xyz[[4, 0, 4]][:, [1, 3]], rtol=0, atol=1e-5
        )
        np.testing.assert_allclose(
            box,
            mdtraj_selection_ensemble.unitcell_vectors[[4, 0, 4]],
            rtol=0,
            atol=1e-5,
        )
        assert str(puw.get_unit(blocks[0]["coordinates"])) == str(puw.unit(length))


@pytest.mark.parametrize("suffix", ["dcd", "xtc"])
@pytest.mark.parametrize("coordinates", [False, True])
def test_projected_system_query_reads_only_distinct_runs(
    tmp_path, mdtraj_selection_ensemble, suffix, coordinates
):
    from unittest.mock import MagicMock

    md = pytest.importorskip("mdtraj")
    source = mdtraj_selection_ensemble
    path = tmp_path / ("ensemble." + suffix)
    source.save(str(path))
    rows = [4, 0, 1, 4]
    calls = []
    with md.open(str(path)) as handle:

        def read(*args, **kwargs):
            start = handle.tell()
            block = handle.read(*args, **kwargs)
            calls.append((start, block[0].shape))
            return block

        reader = MagicMock(spec=type(handle), wraps=handle)
        reader.__len__.return_value = len(handle)
        reader.read.side_effect = read
        handle.seek(3)
        fields = dict(
            time=True,
            box=True,
            structure_id=True,
            n_structures=True,
            structure_index=True,
            box_lengths=True,
            coordinates=coordinates,
        )
        result = msm.get(
            reader, structure_indices=rows, output_type="dictionary", **fields
        )
        width = source.n_atoms if coordinates else 0
        assert calls == [(0, (2, width, 3)), (4, (1, width, 3))]
        assert handle.tell() == 3
        assert list(result) == [key for key, enabled in fields.items() if enabled]
        assert result["n_structures"] == len(rows)
        np.testing.assert_allclose(
            puw.get_value(result["box"], to_unit="nm"),
            source.unitcell_vectors[rows],
            atol=1e-6,
        )
        if coordinates:
            np.testing.assert_allclose(
                puw.get_value(result["coordinates"], to_unit="nm"),
                source.xyz[rows],
                atol=1e-6,
            )
        if suffix == "xtc":
            np.testing.assert_allclose(
                puw.get_value(result["time"], to_unit="ps"), source.time[rows]
            )
            assert result["structure_id"] == [str(i) for i in rows]
            assert result["structure_index"] == rows
            assert result["box_lengths"] is None
        else:
            np.testing.assert_allclose(
                puw.get_value(result["box_lengths"], to_unit="nm"),
                source.unitcell_lengths[rows],
            )
            assert result["structure_index"] == rows
            assert result["time"] is result["structure_id"] is None

        calls.clear()
        box, n = msm.get(reader, box=True, n_structures=True)
        assert n == len(source)
        assert calls == [(0, (len(source), 0, 3))]
        np.testing.assert_allclose(
            puw.get_value(box, to_unit="nm"), source.unitcell_vectors, atol=1e-6
        )
        assert handle.tell() == 3


@pytest.mark.parametrize("suffix", ["dcd", "xtc"])
@pytest.mark.parametrize("periodic", [False, True])
def test_metadata_empty_axis_missing_cell_and_eof(
    tmp_path, mdtraj_selection_ensemble, suffix, periodic
):
    md = pytest.importorskip("mdtraj")
    source = mdtraj_selection_ensemble
    if not periodic:
        source.unitcell_vectors = None
    path = tmp_path / ("ensemble." + suffix)
    source.save(str(path))
    with md.open(str(path)) as reader:
        reader.read()
        for item in (reader, path):
            for rows in ([], [3, 0, 3]):
                count, box = msm.get(
                    item, structure_indices=rows, n_structures=True, box=True
                )
                assert count == len(rows)
                if periodic:
                    assert box.shape == (len(rows), 3, 3)
                    np.testing.assert_allclose(
                        puw.get_value(box, to_unit="nm"),
                        source.unitcell_vectors[rows],
                        atol=1e-6,
                    )
                else:
                    assert box is None
                assert reader.tell() == len(source)
        selected = msm.convert(
            reader, to_form="molsysmt.Structures", structure_indices=[0]
        )
        assert selected.coordinates.shape == (1, source.n_atoms, 3)
        assert reader.tell() == len(source)


@pytest.mark.parametrize("suffix", ["dcd", "xtc"])
def test_projected_query_restores_cursor_on_read_error(
    tmp_path, mdtraj_selection_ensemble, suffix
):
    from unittest.mock import MagicMock

    md = pytest.importorskip("mdtraj")
    path = tmp_path / ("ensemble." + suffix)
    mdtraj_selection_ensemble.save(str(path))
    with md.open(str(path)) as handle:

        def read(*args, **kwargs):
            result = handle.read(*args, **kwargs)
            if handle.tell() == 5:
                raise OSError("Unreadable last structure")
            return result

        reader = MagicMock(spec=type(handle), wraps=handle)
        reader.__len__.return_value = len(handle)
        reader.read.side_effect = read
        handle.seek(2)
        with pytest.raises(OSError, match="Unreadable last structure"):
            msm.get(reader, box=True, n_structures=True, structure_indices=[4, 0, 4])
        assert handle.tell() == 2
        np.testing.assert_allclose(
            puw.get_value(
                msm.get(reader, box=True, structure_indices=[1]), to_unit="nm"
            ),
            mdtraj_selection_ensemble.unitcell_vectors[[1]],
            atol=1e-6,
        )
        assert handle.tell() == 2


@pytest.mark.parametrize("suffix", ["dcd", "xtc"])
def test_streamed_metadata_projects_runs_per_chunk_and_restores_reader(
    tmp_path, mdtraj_selection_ensemble, suffix
):
    from unittest.mock import MagicMock

    md = pytest.importorskip("mdtraj")
    source = mdtraj_selection_ensemble
    path = tmp_path / ("chunks." + suffix)
    source.save(str(path))
    with md.open(str(path)) as handle:
        reader = MagicMock(spec=type(handle), wraps=handle)
        reader.__len__.return_value = len(handle)
        handle.seek(3)
        stream = msm.Iterator(
            reader, box=True, chunk=3, structure_indices=[2, 4, 0, 4, 1, 2], start=1
        )
        reader.read.reset_mock()
        for rows in ([4, 0, 4], [1, 2]):
            block = next(stream)
            np.testing.assert_allclose(
                puw.get_value(block, to_unit="nm"),
                source.unitcell_vectors[rows],
                atol=1e-6,
            )
            assert handle.tell() == 3
        with pytest.raises(StopIteration):
            next(stream)
        assert [call.kwargs["n_frames"] for call in reader.read.call_args_list] == [
            1,
            1,
            2,
        ]
        assert all(
            call.kwargs["atom_indices"] == slice(0, 0)
            for call in reader.read.call_args_list
        )
        reader.close.assert_not_called()


@pytest.mark.parametrize("suffix", ["dcd", "xtc"])
def test_stream_context_owns_only_readers_created_from_paths(
    tmp_path, mdtraj_selection_ensemble, suffix, monkeypatch
):
    from importlib import import_module
    from unittest.mock import MagicMock

    md = pytest.importorskip("mdtraj")
    path = tmp_path / ("chunks." + suffix)
    mdtraj_selection_ensemble.save(str(path))
    module = import_module("molsysmt.form.file_" + suffix + ".iterators")
    factory = "XtcFileHandler" if suffix == "xtc" else "to_mdtraj_DCDTrajectoryFile"
    real_factory = getattr(module, factory)
    opened = []

    def open_reader(path):
        handle = real_factory(path)
        reader = MagicMock(spec=type(handle), wraps=handle)
        reader.__len__.return_value = len(handle)
        opened.append(reader)
        return reader

    monkeypatch.setattr(module, factory, open_reader)
    with module.StructuresIterator(path, box=True, chunk=2) as stream:
        assert next(stream).shape == (2, 3, 3)
    opened[-1].close.assert_called_once()
    blocks = list(module.StructuresIterator(path, box=True, chunk=3))
    assert [len(block) for block in blocks] == [3, 2]
    opened[-1].close.assert_called_once()

    reader_module = import_module(
        "molsysmt.form.mdtraj_" + suffix.upper() + "TrajectoryFile.iterators"
    )
    with md.open(str(path)) as handle:
        handle.seek(3)
        with reader_module.StructuresIterator(handle, coordinates=True) as stream:
            next(stream)
        assert handle.tell() == 3
        assert len(handle.read(n_frames=1)[0]) == 1


@pytest.mark.parametrize("suffix", ["dcd", "xtc"])
def test_path_metadata_closes_private_reader_after_short_read(
    tmp_path, mdtraj_selection_ensemble, suffix, monkeypatch
):
    from importlib import import_module
    from unittest.mock import MagicMock

    md = pytest.importorskip("mdtraj")
    path = tmp_path / ("short." + suffix)
    mdtraj_selection_ensemble.save(str(path))
    if suffix == "xtc":
        factory = "XtcFileHandler"
        module = import_module("molsysmt.native.xtc_file_handler")
        handle = module.XtcFileHandler(path)
    else:
        factory = "to_mdtraj_DCDTrajectoryFile"
        module = import_module(f"molsysmt.form.file_dcd.{factory}")
        handle = md.open(str(path))
    with handle:
        reader = MagicMock(spec=type(handle), wraps=handle)
        reader.__enter__.return_value = reader
        reader.__exit__.side_effect = lambda *exc: reader.close()
        reader.__len__.return_value = len(handle)
        reader.read.side_effect = lambda **kwargs: handle.read(
            n_frames=1, atom_indices=kwargs["atom_indices"]
        )
        monkeypatch.setattr(module, factory, lambda *a, **kw: reader)
        with pytest.raises(OSError, match="Short trajectory read"):
            msm.get(path, box=True, n_structures=True)
        reader.close.assert_called_once()


@pytest.mark.parametrize("suffix", ["dcd", "xtc"])
@pytest.mark.parametrize("capture", [False, True])
def test_missing_box_is_independent_of_provider_run_boundaries(
    tmp_path, monkeypatch, suffix, capture
):
    md = pytest.importorskip("mdtraj")
    if capture:
        pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    path = tmp_path / ("mixed." + suffix)
    xyz = np.zeros((4, 5, 3), dtype=np.float32)
    sides = np.array([[3, 2, 4], [0, 0, 0], [5, 6, 4], [4, 3, 2]], dtype=np.float32)
    with md.open(str(path), "w") as writer:
        if suffix == "xtc":
            writer.write(xyz, box=np.array([np.diag(row) for row in sides]))
        else:
            writer.write(
                xyz, cell_lengths=sides * 10, cell_angles=np.full_like(sides, 90)
            )
    for rows in ([1, 0, 1], [1, 3, 1]):
        assert msm.get(path, box=True, structure_indices=rows) is None
        result = msm.convert(
            path,
            to_form="molsysmt.Structures",
            structure_indices=rows,
            return_recorda=capture,
        )
        if capture:
            result, view = result
            (leg,) = view.operations[0]["outputs"]["conversion_path"]
            assert leg["trajectory_read"]["distinct_structures_without_box"] == 1
        assert result.box is None
        assert result.coordinates.shape == (3, 5, 3)
        assert (
            next(msm.Iterator(path, structure_indices=rows, chunk=3, box=True)) is None
        )
    box = msm.get(path, box=True, structure_indices=[2, 0, 2])
    np.testing.assert_allclose(puw.get_value(box, to_unit="nm")[:, 0, 0], [5, 3, 5])
