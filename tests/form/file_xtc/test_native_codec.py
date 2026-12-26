import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt.native import MolSys, Structures
from molsysmt.native.xtc_file_handler import XtcFileHandler

EDGES = {("molsysmt.Structures", "file:xtc"), ("molsysmt.MolSys", "file:xtc")}


@pytest.mark.parametrize("form", ["molsysmt.Structures", "molsysmt.MolSys"])
@pytest.mark.parametrize("n_atoms", [3, 32])
def test_native_xtc_write_readable_by_mdtraj(tmp_path, n_atoms, form):
    from molsysmt.form import _dict_modules, load_converter

    mdtraj = pytest.importorskip("mdtraj")
    rng = np.random.default_rng(81)
    xyz = rng.uniform(-2, 4, size=(3, n_atoms, 3))
    time = np.array([0.125, 5.25, 8.75])
    steps = np.array([-23, 1, 10002])
    box = np.repeat([[[3.0, 0, 0], [0.2, 2, 0], [-0.4, 0.6, 3]]], 3, axis=0)
    structures = Structures(
        coordinates=puw.quantity(xyz, "nm"),
        box=puw.quantity(box, "nm"),
        time=puw.quantity(time, "ps"),
        structure_id=steps,
    )
    scales = np.array([2500.0, 2000.0, 1250.0])
    structures.set_column("xtc_precision", puw.quantity(scales, "1/nm"))
    molsys = structures
    if form == "molsysmt.MolSys":
        molsys = MolSys(n_atoms=n_atoms)
        molsys.structures = structures
    path = tmp_path / "native.xtc"
    positions = [2, 0, 2]
    adapter = _dict_modules[form]
    direct = load_converter(adapter, adapter._convert_to["file:xtc"])
    direct_path = tmp_path / "direct.xtc"
    direct(molsys, output_filename=direct_path, structure_indices=positions)
    assert msm.convert(molsys, to_form=path, structure_indices=positions) == str(path)
    assert path.read_bytes() == direct_path.read_bytes()
    assert msm.get_form(path) == "file:xtc"
    with mdtraj.formats.XTCTrajectoryFile(str(path)) as reader:
        decoded, decoded_time, decoded_steps, decoded_box = reader.read()
    limit = 2e-7 if n_atoms == 3 else (0.5 / scales[positions] + 5e-7)[:, None, None]
    assert np.all(np.abs(decoded - xyz[positions]) <= limit)
    np.testing.assert_array_equal(decoded_time, time[positions])
    np.testing.assert_array_equal(decoded_steps, steps[positions])
    np.testing.assert_array_equal(decoded_box, box[positions].astype(np.float32))

    extracted = msm.convert(
        path,
        to_form="molsysmt.Structures",
        selection=[2, 0],
        structure_indices=[1, 0, 1],
    )
    np.testing.assert_array_equal(
        puw.get_value(extracted.coordinates, to_unit="nm"),
        decoded[[1, 0, 1]][:, [2, 0]],
    )
    if n_atoms == 32:
        inverse_spacing = extracted.get_column("xtc_precision")
        np.testing.assert_array_equal(
            puw.get_value(inverse_spacing["values"], to_unit="1/nm"), scales[[0, 2, 0]]
        )


def test_compressed_xtc_reader_retains_reordered_duplicate_atoms_and_structures():
    mdtraj = pytest.importorskip("mdtraj")
    path = msm.systems["rhodopsin"]["md_1u19.xtc"]
    with mdtraj.formats.XTCTrajectoryFile(str(path)) as oracle:
        xyz, *_ = oracle.read(n_frames=4)
    with XtcFileHandler(path) as handler:
        handler.seek(1)
        found = handler.read(3, atom_indices=[5546, 0, 1, 5546, 27])[0]
    np.testing.assert_array_equal(found, xyz[1:4, [5546, 0, 1, 5546, 27]])


def test_differential_xtc_compresses_rhodopsin_at_the_stored_resolution(tmp_path):
    mdtraj = pytest.importorskip("mdtraj")
    source = msm.systems["rhodopsin"]["md_1u19.xtc"]
    structures = msm.convert(source, to_form="molsysmt.Structures")
    target = tmp_path / "differential.xtc"
    msm.convert(structures, to_form=target)
    with mdtraj.formats.XTCTrajectoryFile(str(source)) as reader:
        expected = reader.read()
    with mdtraj.formats.XTCTrajectoryFile(str(target)) as reader:
        found = reader.read()
    for observed, reference in zip(found, expected, strict=True):
        np.testing.assert_array_equal(observed, reference)
    # Absolute-only serialization used 1,383,936 bytes for this control.
    # The bound permits changes in the compression strategy, with the
    # scientific result held exact by the independent reader above.
    assert target.stat().st_size < 1_200_000


def test_truncated_xtc_raises_before_returning_a_structure_count(tmp_path):
    path = tmp_path / "truncated.xtc"
    source = msm.systems["187L GROMACS"]["187l.xtc"]
    assert msm.get(source, n_structures=True) == 3
    with open(source, "rb") as stream:
        path.write_bytes(stream.read(200))
    with pytest.raises(OSError, match="Truncated"):
        msm.get(path, n_structures=True)


def test_xtc_steps_and_precision_survive_h5msm_recovery(tmp_path):
    mdtraj = pytest.importorskip("mdtraj")
    path = msm.systems["187L GROMACS"]["187l.xtc"]
    h5msm = msm.convert(
        path, to_form=tmp_path / "selected.h5msm", structure_indices=[2, 0, 2]
    )
    restored = msm.convert(h5msm, to_form="molsysmt.Structures")
    output = msm.convert(restored, to_form=tmp_path / "recovered.xtc")
    with mdtraj.formats.XTCTrajectoryFile(str(path)) as original:
        source_fields = original.read()
    with mdtraj.formats.XTCTrajectoryFile(output) as exported:
        recovered_fields = exported.read()
    for recovered, original in zip(recovered_fields, source_fields, strict=True):
        np.testing.assert_array_equal(recovered, original[[2, 0, 2]])


def test_xtc_report_distinguishes_velocity_loss_and_actual_writer(
    tmp_path, monkeypatch
):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "recorda"))
    xyz = np.zeros((1, 3, 3))
    structures = Structures(
        coordinates=puw.quantity(xyz, "nm"), velocities=puw.quantity(xyz, "nm/ps")
    )
    path = tmp_path / "provenance.xtc"
    (written, report), journal = msm.convert(
        structures, to_form=path, return_report=True, return_recorda=True
    )
    assert written == str(path)
    assert any(issue.attribute == "velocities" for issue in report.issues)
    (leg,) = journal.operations[0]["outputs"]["conversion_path"]
    proof = leg["trajectory_write"]
    assert proof["engine"] == "molsysmt.rust"
    assert proof["format"] == "xtc"
    assert proof["step_defaulted"] and proof["time_defaulted"]
    assert proof["output_atoms"] == 3
    assert (
        proof["raw_structures"],
        proof["absolute_structures"],
        proof["differential_structures"],
    ) == (1, 0, 0)
    assert proof["output_size_bytes"] == path.stat().st_size


def test_xtc_positional_indices_without_coordinate_reads(monkeypatch):
    from molsysmt.native.xtc_file_handler import XtcFileHandler

    def reject_decode(*args, **kwargs):
        pytest.fail("Getting positional indices should require only the XTC index")

    monkeypatch.setattr(XtcFileHandler, "read", reject_decode)
    path = msm.systems["187L GROMACS"]["187l.xtc"]
    assert msm.has_attribute(path, "structure_index")
    assert msm.get(path, structure_index=True) == list(
        range(msm.get(path, n_structures=True))
    )
    for rows in ([], [2, 0, 2]):
        result = msm.get(
            path,
            structure_indices=rows,
            structure_index=True,
            n_structures=True,
            output_type="dictionary",
        )
        assert result == {"structure_index": rows, "n_structures": len(rows)}


def test_xtc_indices_are_distinct_from_stored_steps():
    path = msm.systems["187L GROMACS"]["187l.xtc"]
    values = msm.get(
        path,
        structure_indices=[2, 0, 2],
        structure_index=True,
        structure_id=True,
        coordinates=True,
        output_type="dictionary",
    )
    assert values["structure_index"] == [2, 0, 2]
    assert list(values["structure_id"]) == ["20", "0", "20"]
    assert values["coordinates"].shape == (3, 38280, 3)
