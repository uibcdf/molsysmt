"""Compare the selected PDB inventory and XTC samples to independent readers."""

import numpy as np
import pytest

import molsysmt as msm


@pytest.mark.parametrize("order", [[0, 1], [2, 0, 2]])
def test_pdb_xtc_selected_ensemble_survives_native_storage(tmp_path, order):
    md = pytest.importorskip("mdtraj")
    data = msm.systems["nglview"]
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
    for system in (result, msm.convert(path)):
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
    files = msm.systems["nglview"]
    pdb, xtc = files["md_1u19.pdb"], files["md_1u19.xtc"]
    for item in (pdb, [pdb, xtc]):
        with pytest.raises(msm.ArgumentError, match="selection could not be parsed"):
            msm.convert(item, selection="atom_name ==", structure_indices=[0])


def test_trajectory_read_failure_after_selection_closes_the_owned_reader(monkeypatch):
    from importlib import import_module

    module = import_module(
        "molsysmt.form.mdtraj_XTCTrajectoryFile.to_molsysmt_Structures"
    )
    data = msm.systems["nglview"]
    inputs = [data["md_1u19.pdb"], data["md_1u19.xtc"]]
    readers = []
    closed = []
    real_close = msm.form.close

    def fail_read(reader, *, atom_indices, structure_indices, skip_digestion):
        assert len(atom_indices) == 348
        assert list(structure_indices) == [2, 0, 2]
        readers.append(reader)
        raise OSError("unreadable XTC sample")

    def close(reader):
        closed.append(reader)
        return real_close(reader)

    monkeypatch.setattr(module, "to_molsysmt_Structures", fail_read)
    monkeypatch.setattr(msm.form, "close", close)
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
