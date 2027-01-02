from struct import pack

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt.native import MolSys, Structures
from molsysmt.native.trr_file_handler import TrrFileHandler

EDGES = {
    ("file:trr", "file:trr"),
    ("file:trr", "molsysmt.Structures"),
    ("molsysmt.Structures", "file:trr"),
    ("molsysmt.MolSys", "file:trr"),
}


def test_native_trr_matches_mdtraj_and_composes_with_pdb(tmp_path):
    from molsysmt.form.file_trr.to_file_trr import to_file_trr
    from molsysmt.form.file_trr.to_molsysmt_Structures import to_molsysmt_Structures

    mdtraj = pytest.importorskip("mdtraj")
    paths = msm.systems["rhodopsin"]
    path = paths["md_1u19.trr"]
    with mdtraj.formats.TRRTrajectoryFile(str(path)) as oracle:
        xyz, time, steps, box, lambdas = oracle.read()
    indices = [2, 0, 2]
    selected = [5, 1, 4]
    assert msm.get(path, element="atom", selection=[5, 1, 5], n_atoms=True) == 3
    assert msm.get(path, element="atom", selection=[5, 1, 5], atom_index=True) == [
        5,
        1,
        5,
    ]
    assert msm.get(path, structure_indices=indices, structure_index=True) == indices
    data = msm.convert(
        path,
        to_form="molsysmt.Structures",
        atom_indices=selected,
        structure_indices=indices,
    )
    direct = to_molsysmt_Structures(
        path, atom_indices=selected, structure_indices=indices
    )
    np.testing.assert_array_equal(
        puw.get_value(direct.coordinates, to_unit="nm"),
        puw.get_value(data.coordinates, to_unit="nm"),
    )
    direct_copy = tmp_path / "direct-copy.trr"
    public_copy = tmp_path / "public-copy.trr"
    to_file_trr(path, output_filename=direct_copy)
    msm.convert(path, to_form=public_copy)
    assert public_copy.read_bytes() == direct_copy.read_bytes() == path.read_bytes()
    np.testing.assert_array_equal(
        puw.get_value(data.coordinates, to_unit="nm"), xyz[indices][:, selected]
    )
    np.testing.assert_array_equal(puw.get_value(data.box, to_unit="nm"), box[indices])
    np.testing.assert_array_equal(puw.get_value(data.time, to_unit="ps"), time[indices])
    np.testing.assert_array_equal(data.structure_id, steps[indices])
    np.testing.assert_array_equal(
        data.get_column("trr_lambda")["values"], lambdas[indices]
    )
    assert msm.get(path, n_atoms=True, n_structures=True) == [xyz.shape[1], len(time)]
    molsys = msm.convert(
        [paths["md_1u19.pdb"], path],
        to_form="molsysmt.MolSys",
        selection='atom_name == "CA"',
        structure_indices=indices,
    )
    ca = msm.select(paths["md_1u19.pdb"], selection='atom_name == "CA"')
    np.testing.assert_array_equal(
        puw.get_value(molsys.structures.coordinates, to_unit="nm"), xyz[indices][:, ca]
    )
    stored = tmp_path / "roundtrip.trr"
    msm.convert(data, to_form=stored)
    with mdtraj.formats.TRRTrajectoryFile(str(stored)) as oracle:
        written, written_time, written_steps, written_box, written_lambda = (
            oracle.read()
        )
    np.testing.assert_array_equal(written, xyz[indices][:, selected])
    np.testing.assert_array_equal(written_time, time[indices])
    np.testing.assert_array_equal(written_steps, steps[indices])
    np.testing.assert_array_equal(written_box, box[indices])
    np.testing.assert_array_equal(written_lambda, lambdas[indices])


@pytest.mark.parametrize("element", ["atom", "system"])
def test_joint_query_preserves_source_steps_and_avoids_full_reads(element, monkeypatch):
    from molsysmt.native.trr_file_handler import TrrFileHandler

    path = msm.systems["rhodopsin"]["md_1u19.trr"]
    rows, atoms = [2, 0, 2], [5, 1, 5]
    with TrrFileHandler(path) as reader:
        source = reader.read()
    calls = []
    original = TrrFileHandler.read_structures

    def observe(reader, atom_indices, structure_indices, **kwargs):
        calls.append((atom_indices, structure_indices))
        return original(reader, atom_indices, structure_indices, **kwargs)

    monkeypatch.setattr(TrrFileHandler, "read_structures", observe)
    fields = msm.get(
        path,
        element=element,
        selection=atoms,
        structure_indices=rows,
        output_type="dictionary",
        coordinates=True,
        time=True,
        box=True,
        atom_index=True,
        structure_index=True,
        structure_id=True,
    )
    assert calls == [(atoms, rows)]
    assert fields["atom_index"] == atoms
    assert fields["structure_index"] == rows
    assert fields["structure_id"] == list(map(str, source["steps"][rows]))
    np.testing.assert_array_equal(
        puw.get_value(fields["coordinates"], to_unit="nm"),
        source["coordinates"][rows][:, atoms],
    )
    np.testing.assert_array_equal(
        puw.get_value(fields["time"], to_unit="ps"), source["time"][rows]
    )
    np.testing.assert_array_equal(
        puw.get_value(fields["box"], to_unit="nm"), source["box"][rows]
    )
    assert (
        msm.get(path, structure_indices=rows, structure_id=True)
        == fields["structure_id"]
    )
    assert calls[-1] == ([], rows)


def _encoded_frame(
    step,
    time,
    coordinates,
    velocities,
    forces,
    *,
    n_atoms=2,
    precision=8,
    box=None,
    virial=None,
    pressure=None,
    lambda_value=0.25,
):
    # An independent fixture for the big-endian header and byte positions.
    real = "d" if precision == 8 else "f"
    payloads = [
        b"" if field is None else pack(f">{len(field)}{real}", *field)
        for field in (
            None,
            None,
            box,
            virial,
            pressure,
            None,
            None,
            coordinates,
            velocities,
            forces,
        )
    ]
    return (
        pack(">3i12s", 1993, 13, 12, b"GMX_trn_file")
        + pack(
            f">13i2{real}",
            *(len(payload) for payload in payloads),
            n_atoms,
            step,
            0,
            time,
            lambda_value,
        )
        + b"".join(payloads)
    )


def test_trr_force_and_velocity_coverage_is_explicit(tmp_path):
    path = tmp_path / "mixed.trr"
    coordinates = [1.125, 2.125, 3.125, 4.125, 5.125, 6.125]
    velocities = [-0.021, -0.022, -0.023, -0.024, -0.025, -0.026]
    forces = [1.01, 2.02, 3.03, 4.04, 5.05, 6.06]
    first = _encoded_frame(-5, 0.125, coordinates, velocities, forces)
    second = _encoded_frame(80, 0.25, coordinates, None, None)
    path.write_bytes(first + second)
    with TrrFileHandler(path) as reader:
        data = reader.read([1, 0, 1], [1, 0, 1])
    np.testing.assert_array_equal(data["coverage"]["velocities"], [False, True, False])
    np.testing.assert_array_equal(data["coverage"]["forces"], [False, True, False])
    np.testing.assert_array_equal(
        data["forces"][1], np.reshape(forces, (2, 3))[[1, 0, 1]]
    )
    assert np.isnan(data["forces"][[0, 2]]).all()
    assert msm.has_attribute(path, "velocities")
    speed = msm.get(path, structure_indices=[0, 0], selection=[1], velocities=True)
    np.testing.assert_array_equal(
        puw.get_value(speed, to_unit="nm/ps"),
        np.reshape(velocities, (2, 3))[[1, 1], None],
    )
    assert msm.get(path, structure_indices=[1], velocities=True) is None
    with pytest.raises(msm.ArgumentError, match="only present in part"):
        msm.get(path, structure_indices=[1, 0], velocities=True)
    with pytest.raises(msm.ArgumentError, match="only present in part"):
        msm.convert(path, to_form="molsysmt.Structures")
    projected = msm.convert(path, to_form="molsysmt.Structures", structure_indices=[0])
    stored = tmp_path / "velocity.trr"
    msm.convert(projected, to_form=stored)
    with TrrFileHandler(stored) as reader:
        saved = reader.read()
    np.testing.assert_array_equal(
        saved["velocities"], np.reshape(velocities, (1, 2, 3))
    )
    np.testing.assert_array_equal(saved["precision_bytes"], [8])
    assert saved["forces"] is None
    path.write_bytes(first + second[:-1])
    with pytest.raises(OSError, match="Truncated"):
        msm.get(path, n_structures=True)


@pytest.mark.parametrize("form", ["molsysmt.Structures", "molsysmt.MolSys"])
def test_trr_new_native_structures_default_to_double_precision(tmp_path, form):
    from molsysmt.form import _dict_modules, load_converter

    xyz = np.arange(12, dtype=np.float64).reshape(2, 2, 3) / 19
    vel = xyz / 21
    structures = Structures(
        coordinates=puw.quantity(xyz, "nm"), velocities=puw.quantity(vel, "nm/ps")
    )
    molsys = structures
    if form == "molsysmt.MolSys":
        molsys = MolSys(n_atoms=2)
        molsys.structures = structures
    path = tmp_path / "unnumbered.trr"
    direct_path = tmp_path / "direct.trr"
    adapter = _dict_modules[form]
    direct = load_converter(adapter, adapter._convert_to["file:trr"])
    direct(molsys, output_filename=direct_path)
    msm.convert(molsys, to_form=path)
    assert path.read_bytes() == direct_path.read_bytes()
    with TrrFileHandler(path) as reader:
        series = reader.read()
    np.testing.assert_array_equal(series["coordinates"], xyz)
    np.testing.assert_array_equal(series["velocities"], vel)
    np.testing.assert_array_equal(series["time"], [0, 1])
    np.testing.assert_array_equal(series["steps"], [0, 1])
    np.testing.assert_array_equal(series["precision_bytes"], [8, 8])
    stream = msm.Iterator(
        path, selection=[1], structure_indices=[1, 0], velocities=True, chunk=2
    )
    np.testing.assert_array_equal(
        puw.get_value(next(stream), to_unit="nm/ps"), vel[[1, 0], 1:2]
    )


def test_trr_recorda_reports_omitted_forces(tmp_path, monkeypatch):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "recorda"))
    path = tmp_path / "source.trr"
    path.write_bytes(_encoded_frame(4, 1.25, [1.0] * 6, [2.0] * 6, [3.0] * 6))
    output, journal = msm.convert(
        path, to_form="molsysmt.Structures", return_recorda=True
    )
    assert output.n_atoms == 2 and output.n_structures == 1
    (leg,) = journal.operations[0]["outputs"]["conversion_path"]
    assert leg["trajectory_read"]["engine"] == "molsysmt.rust"
    assert leg["trajectory_read"]["omitted_force_structures"] == 1


def _selection_records(atoms=None):
    n_atoms = 12
    xyz = np.arange(3 * n_atoms, dtype=np.float64).reshape(n_atoms, 3) / 8
    xyz[0, 2] = -0.0
    box = [6.0, 0.0, 0.0, 0.25, 5.0, 0.0, -0.5, 0.125, 4.0]
    virial = [k / 16 for k in range(9)]
    pressure = [k / 32 for k in range(9)]
    atoms = list(range(n_atoms)) if atoms is None else atoms
    retains_full_set = set(atoms) == set(range(n_atoms)) and len(atoms) == n_atoms
    first = _encoded_frame(
        -5,
        0.125,
        xyz[atoms].ravel(),
        (-xyz[atoms] / 2).ravel(),
        (xyz[atoms] + 2).ravel(),
        n_atoms=len(atoms),
        precision=4,
        box=box,
        virial=virial if retains_full_set else None,
        pressure=pressure if retains_full_set else None,
        lambda_value=0.125,
    )
    second = _encoded_frame(
        80,
        0.25,
        (xyz[atoms] + 1 / 33).ravel(),
        None,
        None,
        n_atoms=len(atoms),
        precision=8,
        box=box,
        pressure=pressure if retains_full_set else None,
        lambda_value=0.375,
    )
    return first, second


def test_trr_structure_selection_copies_complete_records_in_requested_order(tmp_path):
    first, second = _selection_records()
    source = tmp_path / "source.trr"
    destination = tmp_path / "selected.trr"
    source.write_bytes(first + second)
    msm.convert(source, to_form=destination, structure_indices=[1, 0, 1], strict=True)
    expected = second + first + second
    assert destination.read_bytes() == expected
    extracted = msm.extract(source, structure_indices=[1, 0, 1])
    with open(extracted, "rb") as stream:
        assert stream.read() == expected
    assert source.read_bytes() == first + second


@pytest.mark.parametrize(
    "atoms", [[11, 0], [3, 1, 3], [2, 3], list(reversed(range(12)))]
)
def test_trr_atom_selection_projects_original_precision_and_field_presence(
    tmp_path, atoms
):
    source = tmp_path / "source.trr"
    output = tmp_path / "selected.trr"
    source.write_bytes(b"".join(_selection_records()))
    first, second = _selection_records(atoms)
    msm.convert(source, to_form=output, atom_indices=atoms, structure_indices=[1, 0, 1])
    assert output.read_bytes() == second + first + second

    with TrrFileHandler(output) as reader:
        result = reader.read()
        assert reader.n_atoms == len(atoms)
    np.testing.assert_array_equal(result["steps"], [80, -5, 80])
    np.testing.assert_array_equal(result["precision_bytes"], [8, 4, 8])
    np.testing.assert_array_equal(result["coverage"]["forces"], [False, True, False])
    np.testing.assert_array_equal(
        result["coverage"]["velocities"], [False, True, False]
    )


def test_trr_projection_reports_global_fields_and_strict_failure_is_atomic(
    tmp_path, monkeypatch
):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "recorda"))
    source = tmp_path / "source.trr"
    output = tmp_path / "selected.trr"
    source.write_bytes(b"".join(_selection_records()))
    output.write_bytes(b"existing output")
    options = {"to_form": output, "selection": [11, 0], "structure_indices": [1, 0, 1]}
    with pytest.raises(msm.NotCompatibleConversionError, match="virial"):
        msm.convert(source, strict=True, **options)
    assert output.read_bytes() == b"existing output"
    (written, report), journal = msm.convert(
        source,
        return_report=True,
        return_recorda=True,
        **options,
    )
    assert written == str(output)
    assert {issue.attribute for issue in report.issues} == {"virial", "pressure"}
    execution = journal.operations[0]["outputs"]
    selection = execution["trr_selection"]
    assert execution["trr_output_to_source"] == {
        "atom_indices": [11, 0],
        "structure_indices": [1, 0, 1],
    }
    assert selection["omitted_field_coverage"]["virial"] == 1
    assert selection["omitted_field_coverage"]["pressure"] == 3
    assert selection["output_field_coverage"]["forces"] == 1
    assert selection["output_size_bytes"] == output.stat().st_size


def test_trr_projection_rejects_empty_selection_and_source_alias(tmp_path):
    source = tmp_path / "source.trr"
    source_bytes = b"".join(_selection_records())
    source.write_bytes(source_bytes)
    destination = tmp_path / "selected.trr"
    for axes in ({"structure_indices": []}, {"atom_indices": []}):
        with pytest.raises(msm.ArgumentError, match="at least one"):
            msm.convert(source, to_form=destination, **axes)
        assert not destination.exists()
    alias = tmp_path / "alias.trr"
    alias.hardlink_to(source)
    with pytest.raises(msm.ArgumentError, match="different file"):
        msm.convert(source, to_form=alias, structure_indices=[0])
    assert source.read_bytes() == alias.read_bytes() == source_bytes


def test_trr_global_only_record_rejects_an_atom_subset_without_overwriting(tmp_path):
    source = tmp_path / "global-only.trr"
    output = tmp_path / "selected.trr"
    source.write_bytes(
        _encoded_frame(
            0,
            0.0,
            None,
            None,
            None,
            virial=list(range(9)),
        )
    )
    output.write_bytes(b"existing output")
    with pytest.raises(OSError, match="no blocks"):
        msm.convert(source, to_form=output, atom_indices=[0])
    assert output.read_bytes() == b"existing output"
