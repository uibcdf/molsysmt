"""Check selected MDTraj HDF5 conversions against the provider input."""

from contextlib import nullcontext
from pathlib import Path

import h5py
import numpy as np
import pytest

import molsysmt as msm
from devtools.scripts.audit_conversion_execution import (
    declared_edges,
    planned_edges,
    read_plan,
)
from tests.conversion_truth.test_declared_native_edges import (
    MDTRAJ_HDF5_FORMS,
    _execute_direct,
)

NATIVE_TARGETS = {
    "molsysmt.Topology",
    "molsysmt.Structures",
    "molsysmt.MolSys",
    "file:h5msm",
}
EXTERNAL_TARGETS = {"mdtraj.Topology", "mdtraj.Trajectory", "openmm.Topology"}
FILE_AND_READER_TARGETS = {"file:h5", "file:pdb", "mdtraj.HDF5TrajectoryFile"}
EDGES = sorted(
    (source, target)
    for source, target in planned_edges(declared_edges(), read_plan())
    if source in MDTRAJ_HDF5_FORMS
    and target in NATIVE_TARGETS | EXTERNAL_TARGETS | FILE_AND_READER_TARGETS
    and (source, target) != ("mdtraj.HDF5TrajectoryFile", "openmm.Topology")
)
NATIVE_EDGES = [edge for edge in EDGES if edge[1] in NATIVE_TARGETS]
EXTERNAL_EDGES = [edge for edge in EDGES if edge[1] in EXTERNAL_TARGETS]
FILE_AND_READER_EDGES = [edge for edge in EDGES if edge[1] in FILE_AND_READER_TARGETS]


@pytest.fixture
def hdf5_source(tmp_path):
    mdtraj = pytest.importorskip("mdtraj")
    path = tmp_path / "source.h5"
    topology = mdtraj.Topology()
    chain = topology.add_chain(chain_id="A")
    first = topology.add_residue("ALA", chain, resSeq=17)
    second = topology.add_residue("GLY", chain, resSeq=42)
    for name, element, group in (
        ("N", mdtraj.element.nitrogen, first),
        ("CA", mdtraj.element.carbon, first),
        ("N", mdtraj.element.nitrogen, second),
        ("C", mdtraj.element.carbon, second),
    ):
        topology.add_atom(name, element, group)
    topology.add_bond(topology.atom(0), topology.atom(1))
    topology.add_bond(topology.atom(1), topology.atom(3))
    xyz = np.arange(36, dtype=np.float32).reshape(3, 4, 3) / 17
    time = np.array([0.25, 3.5, 9.75], dtype=np.float32)
    lengths = np.array([[3, 4, 5], [4, 5, 6], [5, 6, 7]], dtype=np.float32)
    box = lengths[:, :, None] * np.eye(3)
    with mdtraj.formats.HDF5TrajectoryFile(str(path), "w") as writer:
        writer.topology = topology
        writer.write(
            xyz,
            time=time,
            cell_lengths=lengths,
            cell_angles=np.full((3, 3), 90.0),
            velocities=xyz * 2,
            kineticEnergy=np.array([10, 20, 30]),
            temperature=np.array([295, 296, 297]),
        )
    return path, xyz, time, box


@pytest.mark.parametrize(
    "source_form,target", NATIVE_EDGES, ids=[f"{s}->{t}" for s, t in NATIVE_EDGES]
)
@pytest.mark.parametrize("route", ["direct", "public"])
def test_selected_mdtraj_hdf5_edge(source_form, target, route, hdf5_source, tmp_path):
    mdtraj = pytest.importorskip("mdtraj")
    path, xyz, time, box = hdf5_source
    original = path.read_bytes()
    atoms, structures = [1, 3], [2, 0, 2]
    file_output = target == "file:h5msm"
    destination = tmp_path / "selected.h5msm"
    kwargs = {"output_filename": str(destination)} if file_output else {}
    from_file = source_form == "file:h5"
    puw = msm.pyunitwizard
    units = [
        "angstrom" if unit == "nm" else unit
        for unit in puw.configure.get_standard_units()
    ]

    with (
        nullcontext(str(path)) if from_file else mdtraj.open(str(path)) as source,
        puw.context(standard_units=units),
    ):
        assert msm.get_form(source) == source_form
        if not from_file:
            source.seek(1)
        if route == "direct":
            if target != "molsysmt.Topology":
                kwargs["structure_indices"] = structures
            result = _execute_direct(
                source_form, target, source, atom_indices=atoms, **kwargs
            )
        else:
            result = msm.convert(
                source,
                to_form=target,
                selection=atoms,
                structure_indices=structures,
                **kwargs,
            )
        assert msm.get_form(result) == target
        if not from_file:
            assert source.tell() == 1
        if file_output:
            assert Path(result) == destination
            with h5py.File(result) as stored:
                assert stored.attrs["version"] == (
                    "1.0" if route == "public" else "0.4"
                )
            result = msm.convert(result, to_form="molsysmt.MolSys")
    assert path.read_bytes() == original

    if target != "molsysmt.Structures":
        topology = result if target == "molsysmt.Topology" else result.topology
        assert topology.atoms["atom_name"].tolist() == ["CA", "C"]
        assert topology.atoms["group_index"].tolist() == [0, 1]
        assert topology.groups["group_name"].tolist() == ["ALA", "GLY"]
        assert topology.groups["group_id"].tolist() == ["17", "42"]
    if target == "molsysmt.Topology":
        return
    if target != "molsysmt.Structures":
        bonds = result.chemical_states.get_bonds()
        assert bonds[["atom1_index", "atom2_index"]].to_numpy().tolist() == [[0, 1]]
    output = result if target == "molsysmt.Structures" else result.structures
    np.testing.assert_allclose(
        puw.get_value(output.coordinates, to_unit="nm"), xyz[structures][:, atoms]
    )
    np.testing.assert_allclose(
        puw.get_value(output.time, to_unit="ps"), time[structures]
    )
    np.testing.assert_allclose(
        puw.get_value(output.box, to_unit="nm"), box[structures], atol=1e-6
    )


@pytest.mark.parametrize(
    "source_form,target", EXTERNAL_EDGES, ids=[f"{s}->{t}" for s, t in EXTERNAL_EDGES]
)
@pytest.mark.parametrize("route", ["direct", "public"])
def test_mdtraj_hdf5_exports_keep_selected_atom_identity_and_structure_order(
    source_form, target, route, hdf5_source
):
    mdtraj = pytest.importorskip("mdtraj")
    if target == "openmm.Topology":
        pytest.importorskip("openmm")
    path, xyz, time, box = hdf5_source
    original = path.read_bytes()
    expressed_atoms, stored_atoms, structures = [3, 1], [1, 3], [2, 0, 2]
    from_file = source_form == "file:h5"
    with nullcontext(path) if from_file else mdtraj.open(str(path)) as source:
        if not from_file:
            source.seek(1)
        if route == "direct":
            kwargs = (
                {"structure_indices": structures}
                if target == "mdtraj.Trajectory"
                else {}
            )
            result = _execute_direct(
                source_form,
                target,
                source,
                atom_indices=expressed_atoms,
                **kwargs,
            )
        else:
            result = msm.convert(
                source,
                to_form=target,
                selection=expressed_atoms,
                structure_indices=structures,
            )
        if not from_file:
            assert source.tell() == 1
    assert path.read_bytes() == original
    assert msm.get_form(result) == target

    topology = result.topology if target == "mdtraj.Trajectory" else result
    if target == "openmm.Topology":
        atoms = list(topology.atoms())
        bonds = [tuple(atom.index for atom in bond) for bond in topology.bonds()]
        group_ids = [int(atom.residue.id) for atom in atoms]
    else:
        atoms = list(topology.atoms)
        bonds = [tuple(atom.index for atom in bond) for bond in topology.bonds]
        group_ids = [atom.residue.resSeq for atom in atoms]
    assert [(atom.name, atom.residue.name) for atom in atoms] == [
        ("CA", "ALA"),
        ("C", "GLY"),
    ]
    assert group_ids == [17, 42]
    assert bonds == [(0, 1)]
    if target == "mdtraj.Trajectory":
        np.testing.assert_allclose(result.xyz, xyz[structures][:, stored_atoms])
        np.testing.assert_array_equal(result.time, time[structures])
        np.testing.assert_allclose(result.unitcell_vectors, box[structures], atol=1e-6)


@pytest.mark.parametrize("requested", [[3, 1, 3], []])
def test_trajectory_and_reopened_h5msm_against_the_same_source(
    hdf5_source, tmp_path, requested
):
    path, xyz, time, box = hdf5_source
    structures, atoms = [2, 0, 2], sorted(set(requested))
    kwargs = dict(selection=requested, structure_indices=structures)
    native = msm.convert(path, to_form="molsysmt.MolSys", **kwargs)
    direct = msm.convert(path, to_form="mdtraj.Trajectory", **kwargs)
    through_native = msm.convert(native, to_form="mdtraj.Trajectory")
    expected = xyz[structures][:, atoms]
    for traj in (direct, through_native):
        assert [
            (a.name, int(a.residue.resSeq), a.residue.chain.chain_id)
            for a in traj.topology.atoms
        ] == ([("CA", 17, "A"), ("C", 42, "A")] if atoms else [])
        assert [(a.index, b.index) for a, b in traj.topology.bonds] == (
            [(0, 1)] if atoms else []
        )
        np.testing.assert_array_equal(traj.xyz, expected)
        np.testing.assert_array_equal(traj.time, time[structures])
        np.testing.assert_allclose(traj.unitcell_vectors, box[structures], atol=1e-6)
    output = msm.convert(path, to_form=str(tmp_path / "reopen.h5msm"), **kwargs)
    reopened = msm.convert(output, to_form="molsysmt.MolSys")
    assert reopened.topology.n_atoms == len(atoms)
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(reopened.structures.coordinates, to_unit="nm"),
        expected,
    )
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(reopened.structures.velocities, to_unit="nm/ps"),
        expected * 2,
    )


@pytest.mark.parametrize("structures", ["all", 1, [], [2, 0, 2]])
def test_file_hdf5_trajectory_accepts_each_structure_selection(hdf5_source, structures):
    path, xyz, time, _ = hdf5_source
    result = msm.convert(
        path, to_form="mdtraj.Trajectory", structure_indices=structures
    )
    expected = (
        slice(None) if structures == "all" else np.atleast_1d(structures).astype(int)
    )
    np.testing.assert_allclose(result.xyz, xyz[expected])
    np.testing.assert_array_equal(result.time, time[expected])


@pytest.mark.parametrize(
    "source_form,target",
    FILE_AND_READER_EDGES,
    ids=[f"{source}->{target}" for source, target in FILE_AND_READER_EDGES],
)
@pytest.mark.parametrize("route", ["direct", "public"])
def test_mdtraj_hdf5_file_and_reader_routes(
    source_form, target, route, hdf5_source, tmp_path
):
    mdtraj = pytest.importorskip("mdtraj")
    path, xyz, time, box = hdf5_source
    original = path.read_bytes()
    opened = source_form == "mdtraj.HDF5TrajectoryFile"
    with mdtraj.open(str(path)) if opened else nullcontext(path) as source:
        if opened:
            source.seek(1)

        def convert(**kwargs):
            if route == "direct":
                return _execute_direct(source_form, target, source, **kwargs)
            if "atom_indices" in kwargs:
                kwargs["selection"] = kwargs.pop("atom_indices")
            return msm.convert(source, to_form=target, **kwargs)

        if target == "mdtraj.HDF5TrajectoryFile":
            result = convert()
            assert msm.get_form(result) == target
            if opened:
                assert result is source
                assert source.tell() == 1
            else:
                with result:
                    assert result.tell() == 0
                    np.testing.assert_array_equal(result.read().coordinates, xyz)
            with pytest.raises(msm.NotImplementedMethodError, match="complete"):
                convert(atom_indices=[3, 1], structure_indices=[2, 0, 2])
            if opened:
                assert source.tell() == 1
        else:
            indices, atoms = [2, 0, 2], [1, 3]
            destination = tmp_path / (
                "subset.h5" if target == "file:h5" else "subset.pdb"
            )
            result = convert(
                atom_indices=[3, 1],
                structure_indices=indices,
                output_filename=destination,
            )
            assert Path(result) == destination
            if target == "file:h5":
                duplicate = tmp_path / "full.h5"
                assert Path(convert(output_filename=duplicate)) == duplicate
                assert duplicate.read_bytes() == original
                with mdtraj.open(str(result)) as reopened:
                    fields = reopened.read()
                    topology = reopened.topology
                np.testing.assert_array_equal(
                    fields.coordinates, xyz[indices][:, atoms]
                )
                np.testing.assert_array_equal(fields.time, time[indices])
                np.testing.assert_array_equal(
                    fields.velocities, xyz[indices][:, atoms] * 2
                )
                np.testing.assert_array_equal(fields.kineticEnergy, [30, 10, 30])
                np.testing.assert_array_equal(fields.temperature, [297, 295, 297])
                np.testing.assert_array_equal(
                    fields.cell_lengths, np.diagonal(box[indices], axis1=1, axis2=2)
                )
                assert [
                    tuple(atom.index for atom in bond) for bond in topology.bonds
                ] == [(0, 1)]
                with pytest.raises(msm.ArgumentError, match="structure_indices"):
                    convert(structure_indices=[], output_filename=tmp_path / "empty.h5")
                assert not (tmp_path / "empty.h5").exists()
            else:
                reopened = mdtraj.load_pdb(str(result))
                topology = reopened.topology
                np.testing.assert_allclose(
                    reopened.xyz, xyz[indices][:, atoms], atol=5.1e-5, rtol=0
                )
                written = destination.read_bytes()
                with pytest.raises(msm.NotImplementedMethodError, match="at least one"):
                    convert(structure_indices=[], output_filename=destination)
                assert destination.read_bytes() == written
            assert [(atom.name, atom.residue.resSeq) for atom in topology.atoms] == [
                ("CA", 17),
                ("C", 42),
            ]
    assert path.read_bytes() == original


def test_hdf5_subset_write_failure_leaves_source_cursor_and_destination(
    hdf5_source, tmp_path, monkeypatch
):
    mdtraj = pytest.importorskip("mdtraj")
    from molsysmt.form.mdtraj_HDF5TrajectoryFile.extract import extract

    path, *_ = hdf5_source
    destination = tmp_path / "incomplete.h5"
    with mdtraj.open(str(path)) as source:
        source.seek(1)
        read = source.read

        def fail_at_second_structure(*args, **kwargs):
            if source.tell() == 2:
                raise OSError("Failed to read the second requested structure")
            return read(*args, **kwargs)

        monkeypatch.setattr(source, "read", fail_at_second_structure)
        with pytest.raises(OSError, match="Failed to read"):
            extract(source, structure_indices=[0, 2], output_filename=destination)
        assert source.tell() == 1
    assert not destination.exists()
    assert sorted(tmp_path.iterdir()) == [path]


def test_file_hdf5_subset_with_coordinates_without_embedded_topology(
    hdf5_source, tmp_path
):
    mdtraj = pytest.importorskip("mdtraj")
    _, xyz, time, _ = hdf5_source
    path = tmp_path / "coordinates.h5"
    with mdtraj.formats.HDF5TrajectoryFile(str(path), "w") as writer:
        writer.write(xyz, time=time)
    trajectory = msm.convert(path, to_form="mdtraj.Trajectory")
    assert trajectory.topology is None
    np.testing.assert_array_equal(trajectory.xyz, xyz)
    np.testing.assert_array_equal(trajectory.time, time)
    selected = msm.convert(
        path,
        to_form="mdtraj.Trajectory",
        selection=[3, 1, 3],
        structure_indices=[2, 0, 2],
    )
    assert selected.topology is None
    np.testing.assert_array_equal(selected.xyz, xyz[[2, 0, 2]][:, [1, 3]])
    np.testing.assert_array_equal(selected.time, time[[2, 0, 2]])
    with mdtraj.open(str(path)) as reader:
        reader.seek(1)
        empty = msm.convert(
            reader, to_form="mdtraj.Trajectory", selection=[3, 1], structure_indices=[]
        )
        assert empty.topology is None and empty.xyz.shape == (0, 2, 3)
        assert reader.tell() == 1
    result = msm.convert(
        path,
        to_form="file:h5",
        selection=[3, 1],
        structure_indices=[2, 0, 2],
        output_filename=tmp_path / "selected.h5",
    )
    with mdtraj.open(str(result)) as reopened:
        assert reopened.topology is None
        fields = reopened.read()
    np.testing.assert_array_equal(fields.coordinates, xyz[[2, 0, 2]][:, [1, 3]])
    np.testing.assert_array_equal(fields.time, time[[2, 0, 2]])


def test_open_mdtraj_hdf5_selection_reads_only_requested_rows_and_restores_position(
    hdf5_source, tmp_path, monkeypatch
):
    mdtraj = pytest.importorskip("mdtraj")
    from molsysmt.form.mdtraj_HDF5TrajectoryFile.to_mdtraj_Trajectory import (
        to_mdtraj_Trajectory,
    )

    source_file, xyz, *_ = hdf5_source
    with mdtraj.open(str(source_file)) as source:
        topology = source.topology
    path = tmp_path / "no-time.h5"
    with mdtraj.formats.HDF5TrajectoryFile(str(path), "w") as writer:
        writer.topology = topology
        writer.write(xyz)

    with mdtraj.open(str(path)) as source:
        original_read = source.read_as_traj
        reads = []

        def read_frames(*, n_frames, atom_indices):
            reads.append((source.tell(), n_frames))
            return original_read(n_frames=n_frames, atom_indices=atom_indices)

        monkeypatch.setattr(source, "read_as_traj", read_frames)
        source.seek(1)
        result = to_mdtraj_Trajectory(
            source, atom_indices=[3, 1, 3], structure_indices=[2, 0, 2]
        )
        assert reads == [(0, 1), (2, 1)]
        np.testing.assert_allclose(result.xyz, xyz[[2, 0, 2]][:, [1, 3]])
        np.testing.assert_array_equal(result.time, [2, 0, 2])
        assert result.unitcell_vectors is None
        assert source.tell() == 1
        reads.clear()
        result = to_mdtraj_Trajectory(source, structure_indices=[1, 2])
        assert reads == [(1, 2)]
        np.testing.assert_allclose(result.xyz, xyz[1:])
        np.testing.assert_array_equal(result.time, [1, 2])
        assert source.tell() == 1
        assert to_mdtraj_Trajectory(source, structure_indices=[]).xyz.shape == (0, 4, 3)
        with pytest.raises(msm.ArgumentError, match="structure_indices"):
            to_mdtraj_Trajectory(source, structure_indices=[3])
        assert source.tell() == 1


def test_system_vectors_follow_selected_storage_rows(hdf5_source):
    path, xyz, _, _ = hdf5_source
    rows = [2, 0, 2]
    indices, coords, velocities = msm.get(
        str(path),
        structure_indices=rows,
        structure_index=True,
        coordinates=True,
        velocities=True,
    )
    assert indices == rows
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(coords, to_unit="nm"), xyz[rows]
    )
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(velocities, to_unit="nm/ps"), xyz[rows] * 2
    )


@pytest.mark.parametrize("borrow", [False, True])
def test_hdf5_to_trajectory_reports_only_stored_fields_it_cannot_carry(
    hdf5_source, borrow, tmp_path, monkeypatch
):
    mdtraj = pytest.importorskip("mdtraj")
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "records"))
    path, xyz, time, box = hdf5_source
    original = path.read_bytes()
    kwargs = dict(
        to_form="mdtraj.Trajectory", selection=[3, 1, 3], structure_indices=[2, 0, 2]
    )
    with mdtraj.open(str(path)) if borrow else nullcontext(path) as source:
        if borrow:
            source.seek(1)
        (trajectory, report), view = msm.convert(
            source, return_report=True, return_recorda=True, **kwargs
        )
        assert report.outcome == "lossy"
        assert "structures" in report.audited_scopes
        assert not report.is_exhaustive
        assert {
            issue.attribute for issue in report.issues if issue.scope == "structures"
        } == {"velocities", "kinetic_energy", "temperature"}
        np.testing.assert_array_equal(trajectory.xyz, xyz[[2, 0, 2]][:, [1, 3]])
        np.testing.assert_array_equal(trajectory.time, time[[2, 0, 2]])
        np.testing.assert_allclose(
            trajectory.unitcell_vectors, box[[2, 0, 2]], atol=1e-6
        )
        reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
        (leg,) = [
            leg
            for leg in reopened.operations[0]["outputs"]["conversion_path"]
            if "hdf5_trajectory" in leg
        ]
        assert leg["target_form"] == "mdtraj.Trajectory"
        assert leg["hdf5_trajectory"]["time_source"] == "stored"
        assert leg["hdf5_trajectory"]["omitted_fields"] == [
            "kinetic_energy",
            "temperature",
            "velocities",
        ]
        assert leg["hdf5_trajectory"]["source_intervals"] == 2
        assert leg["hdf5_trajectory"]["output_structures"] == 3
        assert leg["hdf5_trajectory"]["source_atom_indices"] == [1, 3]

        def forbidden(*args, **options):
            pytest.fail("Strict mode decoded trajectory records before rejection.")

        monkeypatch.setattr(
            mdtraj.formats.HDF5TrajectoryFile, "read_as_traj", forbidden
        )
        with pytest.raises(msm.NotCompatibleConversionError, match="velocities"):
            msm.convert(source, strict=True, **kwargs)
        if borrow:
            assert source.tell() == 1
    assert path.read_bytes() == original


def test_hdf5_generated_time_is_distinguished_from_stored_time(tmp_path):
    mdtraj = pytest.importorskip("mdtraj")
    path = tmp_path / "untimed.h5"
    with mdtraj.formats.HDF5TrajectoryFile(str(path), "w") as writer:
        writer.write(np.zeros((3, 2, 3), dtype=np.float32))
    result, report = msm.convert(
        path,
        to_form="mdtraj.Trajectory",
        structure_indices=[2, 0, 2],
        return_report=True,
    )
    np.testing.assert_array_equal(result.time, [2, 0, 2])
    assert [(issue.attribute, issue.kind) for issue in report.issues] == [
        ("time", "target_inference")
    ]
