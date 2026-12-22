"""Compare the selected PDB inventory and XTC samples to independent readers."""

import numpy as np
import pytest

import molsysmt as msm


@pytest.mark.parametrize("order", [[0, 1], [2, 0, 2]])
def test_pdb_xtc_selected_ensemble_survives_native_storage(tmp_path, order):
    md = pytest.importorskip("mdtraj")
    data = msm.systems["rhodopsin"]
    pdb, xtc = data["md_1u19.pdb"], data["md_1u19.xtc"]
    topology = md.load_topology(str(pdb))
    ca = [a for a in topology.atoms if a.name == "CA"]
    atom_indices = [a.index for a in ca]
    with md.open(str(xtc)) as reader:
        xyz, times, steps, boxes = reader.read(n_frames=3)
    result = msm.convert(
        [pdb, xtc], selection='atom_name=="CA"', structure_indices=order
    )
    path = str(tmp_path / "selected.h5msm")
    msm.convert(result, to_form=path)
    composed_path = msm.convert(
        [pdb, xtc],
        to_form=tmp_path / "composed.h5msm",
        selection='atom_name=="CA"',
        structure_indices=order,
    )
    for system in (
        result,
        path,
        msm.convert(path),
        composed_path,
        msm.convert(composed_path),
    ):
        assert len(ca) == 348
        assert msm.get(system, element="atom", atom_id=True) == [
            str(a.serial) for a in ca
        ]
        np.testing.assert_allclose(
            msm.pyunitwizard.get_value(msm.get(system, coordinates=True), to_unit="nm"),
            xyz[order][:, atom_indices, :],
            atol=1e-6,
            rtol=0,
        )
        np.testing.assert_array_equal(
            msm.get(system, structure_id=True), steps[order].astype(str)
        )
        np.testing.assert_allclose(
            msm.pyunitwizard.get_value(msm.get(system, time=True), to_unit="ps"),
            times[order],
        )
        np.testing.assert_allclose(
            msm.pyunitwizard.get_value(msm.get(system, box=True), to_unit="nm"),
            boxes[order],
        )


def test_pdb_xtc_rejects_invalid_selection_with_the_native_syntax_diagnostic():
    pytest.importorskip("mdtraj")
    files = msm.systems["rhodopsin"]
    pdb, xtc = files["md_1u19.pdb"], files["md_1u19.xtc"]
    for item in (pdb, [pdb, xtc]):
        with pytest.raises(msm.ArgumentError, match="selection could not be parsed"):
            msm.convert(item, selection="atom_name ==", structure_indices=[0])


def test_trajectory_read_failure_after_selection_closes_the_owned_reader(monkeypatch):
    from molsysmt.native.xtc_file_handler import XtcFileHandler

    data = msm.systems["rhodopsin"]
    inputs = [data["md_1u19.pdb"], data["md_1u19.xtc"]]
    readers = []
    closed = []
    real_close = XtcFileHandler.close
    real_read = XtcFileHandler.read

    def fail_read(reader, n_frames, atom_indices):
        if isinstance(atom_indices, slice):
            return real_read(reader, n_frames, atom_indices)
        assert len(atom_indices) == 348
        assert n_frames == 1
        readers.append(reader)
        raise OSError("unreadable XTC sample")

    def close(reader):
        closed.append(reader)
        return real_close(reader)

    monkeypatch.setattr(XtcFileHandler, "read", fail_read)
    monkeypatch.setattr(XtcFileHandler, "close", close)
    with pytest.raises(OSError, match="unreadable XTC sample"):
        msm.convert(inputs, selection='atom_name=="CA"', structure_indices=[2, 0, 2])
    assert len(readers) == 1
    assert readers[0] in closed


def test_cookbook_verifier_detects_an_exchange_outside_the_first_atom_pair(tmp_path):
    from shutil import copyfile

    pytest.importorskip("mdtraj")
    from devtools.scripts.verify_pdb_xtc_roundtrip import verify, write

    directory = tmp_path / "selected"
    write(directory)
    verify(directory)
    path = directory / "selected.h5msm"
    molsys = msm.convert(path)
    xyz = msm.get(molsys, coordinates=True)
    xyz[:, [2, 3], :] = xyz[:, [3, 2], :]
    msm.set(molsys, coordinates=xyz)
    exchanged = tmp_path / "exchanged"
    exchanged.mkdir()
    copyfile(
        directory / "source_atom_indices.txt", exchanged / "source_atom_indices.txt"
    )
    msm.convert(molsys, to_form=exchanged / "selected.h5msm")
    with pytest.raises(AssertionError, match="Mismatched elements"):
        verify(exchanged)


def test_cookbook_comparison_requires_both_writers_source_hashes(tmp_path):
    import json

    pytest.importorskip("mdtraj")
    from devtools.scripts.verify_pdb_xtc_roundtrip import compare, verify, write

    first, second = tmp_path / "first", tmp_path / "second"
    write(first)
    write(second)
    compare(first, second)
    manifest = second / "source_sha256.json"
    hashes = json.loads(manifest.read_text())
    hashes["md_1u19.xtc"] = "0" * 64
    manifest.write_text(json.dumps(hashes))
    with pytest.raises(ValueError, match="Source SHA-256 mismatch"):
        compare(first, second)
    manifest.unlink()
    verify(second)  # Individual checks also accept the older two-file sample.
    with pytest.raises(FileNotFoundError, match="source_sha256.json"):
        compare(first, second)


def test_cookbook_hashes_the_installed_files_even_if_atom_records_are_unchanged(
    tmp_path,
):
    from pathlib import Path

    pytest.importorskip("mdtraj")
    from devtools.scripts.verify_pdb_xtc_roundtrip import fixture_hashes

    data = dict(msm.systems["rhodopsin"])
    name = "md_1u19.pdb"
    changed = tmp_path / name
    changed.write_bytes(Path(data[name]).read_bytes() + b"\n")
    data[name] = changed
    with pytest.raises(ValueError, match=name):
        fixture_hashes(data)


def test_cookbook_compares_coordinates_between_verified_outputs(tmp_path):
    import h5py

    pytest.importorskip("mdtraj")
    from devtools.scripts.verify_pdb_xtc_roundtrip import compare, verify, write

    first, second = tmp_path / "first", tmp_path / "second"
    for directory, offset_nm in ((first, 0.75e-6), (second, -0.75e-6)):
        write(directory)
        with h5py.File(directory / "selected.h5msm", "r+") as file:
            coordinates = file["structures/coordinates"]
            coordinates[1, 2, 0] += offset_nm
        verify(directory)

    with pytest.raises(AssertionError, match="coordinates_nm"):
        compare(first, second)


@pytest.mark.parametrize("reverse", [False, True])
def test_selected_pdb_reference_uses_xtc_coordinates_in_inventory_order(
    reverse, monkeypatch
):
    from molsysmt.native import PDBFileHandler

    readers = []
    load = PDBFileHandler.load

    def track_load(self):
        readers.append(self)
        return load(self)

    monkeypatch.setattr(PDBFileHandler, "load", track_load)
    md = pytest.importorskip("mdtraj")
    files = msm.systems["rhodopsin"]
    pdb, xtc = files["md_1u19.pdb"], files["md_1u19.xtc"]
    reference = md.load_topology(str(pdb))
    with md.open(str(xtc)) as reader:
        xyz, times, _, boxes = reader.read(n_frames=3)
    order = [2, 0, 2]
    atoms = [0, 91, 457]
    out = msm.convert(
        [xtc, pdb] if reverse else [pdb, xtc],
        to_form="mdtraj.Trajectory",
        selection=atoms[::-1],
        structure_indices=order,
    )
    assert len(readers) == 1
    assert readers[0].file.closed
    assert [a.serial for a in out.topology.atoms] == [
        str(reference.atom(i).serial) for i in atoms
    ]
    np.testing.assert_array_equal(out.xyz, xyz[order][:, atoms])
    np.testing.assert_array_equal(out.time, times[order])
    np.testing.assert_allclose(out.unitcell_vectors, boxes[order], rtol=0, atol=1e-6)
