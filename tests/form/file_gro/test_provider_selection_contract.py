"""Verify GRO provider selections against literal coordinate and box populations."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from tests.conversion_truth.test_declared_gro_edges import GRO_TEXT
from tests.conversion_truth.test_declared_native_edges import _execute_direct

FIRST = np.array([[0.1, 0.2, 0.3], [0.195, 0.2, 0.3], [0.076, 0.292, 0.3]])
FIRST_BOX = np.array([[2, 0, 0], [0.3, 3, 0], [0.5, 0.6, 4]])
SECOND = (
    "Local water t= 7.5\n"
    "    3\n"
    "    7HOH      O   17   0.400   0.500   0.600\n"
    "    7HOH     H1    3   0.495   0.500   0.600\n"
    "    7HOH     H2   45   0.376   0.592   0.600\n"
    "   5.00000   6.00000   7.00000   0.00000   0.00000   0.20000   0.00000   0.40000   0.70000\n"
)
XYZ = np.stack([FIRST, FIRST + [0.3, 0.3, 0.3]])
BOX = np.stack([FIRST_BOX, [[5, 0, 0], [0.2, 6, 0], [0.4, 0.7, 7]]])


@pytest.fixture
def reader(tmp_path):
    app = pytest.importorskip("openmm.app")
    path = tmp_path / "two_groups.gro"
    path.write_text((GRO_TEXT + SECOND).replace("7HOH     H2", "8HOH     H2"))
    return app.GromacsGroFile(str(path))


def test_openmm_group_rows_use_source_positions_without_fetching_coordinates(
    reader, monkeypatch
):
    from molsysmt.form.openmm_GromacsGroFile import TopologyIterator

    def unexpected_read(*args, **kwargs):
        pytest.fail("Reading labels must not request a structure")

    monkeypatch.setattr(reader, "getPositions", unexpected_read)
    assert msm.get(
        reader, element="atom", selection=[1, 0, 1], n_atoms=True, n_groups=True
    ) == [3, 1]
    assert msm.get(reader, element="atom", selection=[0, 2], n_groups=True) == 2
    assert msm.get(
        reader,
        element="group",
        selection=[1, 0, 1],
        n_atoms=True,
        n_groups=True,
        group_index=True,
        group_id=True,
        atom_index=True,
        atom_name=True,
        output_type="dictionary",
    ) == {
        "n_atoms": [1, 2, 1],
        "n_groups": 3,
        "group_index": [1, 0, 1],
        "group_id": ["8", "7", "8"],
        "atom_index": [[2], [0, 1], [2]],
        "atom_name": [["H2"], ["O", "H1"], ["H2"]],
    }
    assert list(
        TopologyIterator(reader, element="group", indices=[1, 0, 1], chunk=2)
    ) == [[1, 0], [1]]
    cursor = msm.Iterator(
        reader, element="group", selection=[1, 0, 1], atom_name=True, chunk=2
    )
    reader.atomNames[2] = "other"
    assert list(cursor) == [[["H2"], ["O", "H1"]], [["H2"]]]


@pytest.mark.parametrize("unit", ["nm", "pm"])
def test_openmm_blocks_align_repeated_positions_and_boxes(reader, unit):
    from molsysmt.form.openmm_GromacsGroFile import StructuresIterator

    with puw.context(standard_units=[unit, "ps", "radians"]):
        rows = [1, 0, 1]
        atoms = [2, 0, 2]
        options = dict(
            coordinates=True,
            box=True,
            structure_index=True,
            structure_indices=rows,
            chunk=2,
            output_type="dictionary",
        )
        for cursor in (
            StructuresIterator(reader, atom_indices=atoms, **options),
            msm.Iterator(reader, selection=atoms, **options),
        ):
            blocks = list(cursor)
            assert [block["structure_index"] for block in blocks] == [[1, 0], [1]]
            for block, indices in zip(blocks, [rows[:2], rows[2:]], strict=True):
                np.testing.assert_allclose(
                    puw.get_value(block["coordinates"], to_unit="nm"),
                    XYZ[indices][:, atoms],
                    atol=1e-7,
                )
                np.testing.assert_allclose(
                    puw.get_value(block["box"], to_unit="nm"), BOX[indices], atol=1e-7
                )
        assert msm.get(reader, structure_indices=rows, structure_index=True) == rows
        assert list(msm.Iterator(reader, coordinates=True, structure_indices=[])) == []
        assert msm.get(reader, coordinates=True, structure_indices=[]).shape == (
            0,
            3,
            3,
        )
        assert msm.get(reader, box=True, structure_indices=[]).shape == (0, 3, 3)
        assert msm.get(
            reader,
            element="atom",
            selection=[1],
            coordinates=True,
            structure_indices=[],
        ).shape == (0, 1, 3)


def test_openmm_read_only_reader_and_whole_blocks(reader):
    from molsysmt._private.smonitor import NotWithThisFormError

    with pytest.raises(NotWithThisFormError):
        msm.set(reader, atom_name=["X", "Y", "Z"])
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(reader, time=True)
    chunks = list(msm.Iterator(reader, structure_indices=[1, 0, 1], chunk=2))
    assert [msm.get(chunk, n_structures=True) for chunk in chunks] == [2, 1]
    for chunk, rows in zip(chunks, [[1, 0], [1]], strict=True):
        np.testing.assert_allclose(
            puw.get_value(msm.get(chunk, coordinates=True), to_unit="nm"),
            XYZ[rows],
            atol=1e-7,
        )
    assert reader.atomNames == ["O", "H1", "H2"]


def test_group_membership_is_an_inventory_query_even_with_structures(reader):
    native = msm.convert(reader)
    for source in (reader, native):
        cursor = msm.Iterator(
            source,
            element="group",
            selection=[1, 0, 1],
            atom_index=True,
            n_atoms=True,
            chunk=2,
            output_type="dictionary",
        )
        assert list(cursor) == [
            {"atom_index": [[2], [0, 1]], "n_atoms": [1, 2]},
            {"atom_index": [[2]], "n_atoms": [1]},
        ]
        assert list(
            msm.Iterator(source, element="group", selection=[1, 0], n_atoms=True)
        ) == [[1], [2]]


@pytest.mark.parametrize("route", ["direct", "public"])
@pytest.mark.parametrize("form", ["openmm.GromacsGroFile", "mdtraj.GroTrajectoryFile"])
@pytest.mark.parametrize("target", ["molsysmt.MolSys", "molsysmt.Structures"])
@pytest.mark.parametrize("selection", [[2, 0], [1]])
@pytest.mark.parametrize("unit", ["nm", "pm"])
def test_provider_coordinates_boxes_and_source_cursor(
    route, form, target, selection, unit, tmp_path
):
    path = tmp_path / "source.gro"
    text = GRO_TEXT + SECOND
    path.write_text(text)
    if form == "openmm.GromacsGroFile":
        app = pytest.importorskip("openmm.app")
        source = app.GromacsGroFile(str(path))
        snapshot = [
            np.asarray(puw.get_value(source.getPositions(frame=i), to_unit="nm")).copy()
            for i in range(2)
        ]
        cursor = None
    else:
        formats = pytest.importorskip("mdtraj.formats")
        source = formats.GroTrajectoryFile(str(path))
        source.read(n_frames=1)
        cursor = source._frame_index
    try:
        with puw.context(standard_units=[unit, "ps", "radians"]):
            out = (
                _execute_direct(
                    form,
                    target,
                    source,
                    atom_indices=selection,
                    structure_indices=[1, 0, 1],
                )
                if route == "direct"
                else msm.convert(
                    source,
                    to_form=target,
                    selection=selection,
                    structure_indices=[1, 0, 1],
                )
            )
            structures = out.structures if target == "molsysmt.MolSys" else out
            atom_order = (
                np.sort(selection) if target == "molsysmt.MolSys" else selection
            )
            np.testing.assert_allclose(
                puw.get_value(structures.coordinates, to_unit="nm"),
                XYZ[[1, 0, 1]][:, atom_order],
                atol=1e-7,
            )
            np.testing.assert_allclose(
                puw.get_value(structures.box, to_unit="nm"), BOX[[1, 0, 1]], atol=1e-7
            )
            if target == "molsysmt.MolSys":
                assert (
                    out.topology.atoms.atom_name.tolist()
                    == np.array(["O", "H1", "H2"])[atom_order].tolist()
                )
                assert out.topology.groups.group_id.tolist() == ["7"]
            if form == "mdtraj.GroTrajectoryFile":
                np.testing.assert_allclose(
                    puw.get_value(structures.time, to_unit="ps"), [7.5, 2.5, 7.5]
                )
                assert source._frame_index == cursor
                assert source._file.read() == SECOND
                assert not source._file.closed
            else:
                for i in range(2):
                    np.testing.assert_array_equal(
                        puw.get_value(source.getPositions(frame=i), to_unit="nm"),
                        snapshot[i],
                    )
            assert path.read_text() == text
    finally:
        if form == "mdtraj.GroTrajectoryFile":
            source.close()


@pytest.mark.parametrize("unit", ["nm", "pm"])
def test_mdt_gro_group_counts_and_bounded_blocks(tmp_path, monkeypatch, unit):
    formats = pytest.importorskip("mdtraj.formats")
    path = tmp_path / "groups.gro"
    text = (GRO_TEXT + SECOND).replace("7HOH     H2", "8HOH     H2")
    path.write_text(text)
    with formats.GroTrajectoryFile(str(path)) as source:
        source.read(n_frames=1)
        original = formats.GroTrajectoryFile.read
        opened = []
        coordinate_readers = set()

        def observed(reader, *args, **kwargs):
            assert reader is not source
            assert kwargs["n_frames"] == 1
            opened.append(reader)
            if not isinstance(kwargs["atom_indices"], slice):
                coordinate_readers.add(reader)
            return original(reader, *args, **kwargs)

        monkeypatch.setattr(formats.GroTrajectoryFile, "read", observed)
        assert msm.get(source, n_groups=True) == 2
        assert msm.get(source, element="atom", selection=[2, 0, 2], n_groups=True) == 2
        assert msm.get(source, element="atom", selection=[1, 0, 1], n_groups=True) == 1
        fields = dict(
            group_index=True,
            group_id=True,
            atom_index=True,
            atom_name=True,
            n_atoms=True,
        )
        selected = dict(element="group", selection=[1, 0, 1], output_type="dictionary")
        assert msm.get(source, **selected, **fields) == {
            "group_index": [1, 0, 1],
            "group_id": ["8", "7", "8"],
            "atom_index": [[2], [0, 1], [2]],
            "atom_name": [["H2"], ["O", "H1"], ["H2"]],
            "n_atoms": [1, 2, 1],
        }
        cursor = msm.Iterator(source, **selected, **fields, chunk=2)
        assert [row["atom_index"] for row in cursor] == [[[2], [0, 1]], [[2]]]
        assert list(msm.Iterator(source, selection=[], atom_name=True)) == []
        with pytest.raises(msm.NotWithThisFormError):
            msm.set(source, element="atom", selection=[0], atom_name=["OTHER"])
        assert not opened
        with pytest.raises(msm.NotWithThisFormError):
            msm.set(
                source,
                selection=[0],
                structure_indices=[0],
                coordinates=puw.quantity(XYZ[:1, :1], "nm"),
            )
        with pytest.raises(msm.ArgumentError):
            msm.set(source, n_groups=2)
        atoms, rows = [2, 0, 2], [1, 0, 1]
        with puw.context(standard_units=[unit, "fs", "radians"]):
            blocks = list(
                msm.Iterator(
                    source,
                    selection=atoms,
                    structure_indices=rows,
                    chunk=2,
                    coordinates=True,
                    box=True,
                    time=True,
                    structure_index=True,
                    output_type="dictionary",
                )
            )
            assert [b["structure_index"] for b in blocks] == [[1, 0], [1]]
            # Metadata checks also open readers, but only one per block
            # should read any selected atom coordinates.
            assert len(coordinate_readers) == len(blocks)
            for block in blocks:
                positions = block["structure_index"]
                np.testing.assert_allclose(
                    puw.get_value(block["coordinates"], to_unit="nm"),
                    XYZ[positions][:, atoms],
                    atol=1e-7,
                )
                np.testing.assert_allclose(
                    puw.get_value(block["box"], to_unit="nm"), BOX[positions], atol=1e-7
                )
                np.testing.assert_allclose(
                    puw.get_value(block["time"], to_unit="ps"),
                    np.array([2.5, 7.5])[positions],
                )
            selected = msm.convert(
                source,
                to_form="molsysmt.Structures",
                selection=atoms,
                structure_indices=rows,
            )
            np.testing.assert_allclose(
                puw.get_value(selected.coordinates, to_unit="nm"),
                XYZ[rows][:, atoms],
                atol=1e-7,
            )
            assert msm.get(source, coordinates=True, structure_indices=[]).shape == (
                0,
                3,
                3,
            )
        assert opened and all(reader._file.closed for reader in opened)
        assert source._file.read() == SECOND.replace("7HOH     H2", "8HOH     H2")


@pytest.mark.parametrize("route", ["direct", "public"])
def test_mdt_gro_topology_matches_reader_labels_and_retained_edges(
    tmp_path, monkeypatch, route
):
    formats = pytest.importorskip("mdtraj.formats")
    path = tmp_path / "inventory.gro"
    path.write_text(GRO_TEXT + SECOND)
    with formats.GroTrajectoryFile(str(path)) as source:
        source.read(n_frames=1)
        monkeypatch.setattr(
            source, "read", lambda **kw: pytest.fail("Read coordinates")
        )
        labels = dict(
            atom_name=True,
            atom_id=True,
            atom_type=True,
            group_id=True,
            group_name=True,
            group_type=True,
        )
        expected = msm.get(
            source, element="atom", selection=[0, 2], output_type="dictionary", **labels
        )
        assert expected["atom_id"] == ["17", "45"]
        assert expected["atom_name"] == ["O", "H2"]
        assert expected["group_id"] == ["7", "7"]
        for atoms in ([2, 0, 2], [], "all"):
            result = (
                _execute_direct(
                    "mdtraj.GroTrajectoryFile",
                    "mdtraj.Topology",
                    source,
                    atom_indices=atoms,
                )
                if route == "direct"
                else msm.convert(source, to_form="mdtraj.Topology", selection=atoms)
            )
            assert result is not source.topology
            if atoms == []:
                assert result.n_atoms == result.n_bonds == result.n_residues == 0
            elif atoms == "all":
                assert result.n_atoms == 3
                assert result.n_bonds == source.topology.n_bonds
            else:
                assert (
                    msm.get(result, element="atom", output_type="dictionary", **labels)
                    == expected
                )
                assert msm.get(result, element="bond", bonded_atom_pairs=True) == [
                    [0, 1]
                ]
            if result.n_atoms:
                result.atom(0).name = "OTHER"
                assert source.topology.atom(0).name == "O"
        assert source._file.read() == SECOND


def test_mdt_gro_topology_records_original_positions(tmp_path):
    formats = pytest.importorskip("mdtraj.formats")
    recorda = pytest.importorskip("recorda")
    path = tmp_path / "inventory.gro"
    path.write_text(GRO_TEXT)
    journal = tmp_path / "topology.jsonl"
    with formats.GroTrajectoryFile(str(path)) as source:
        with recorda.session("gro", path=journal):
            with recorda.call("user.method", return_recorda=True) as parent:
                result, receipt = msm.convert(
                    source,
                    to_form="mdtraj.Topology",
                    selection=[2, 0, 2],
                    return_recorda=True,
                )
        assert result.n_atoms == 2
        operation = recorda.inspect_operation(journal, receipt.operation_id).operations[
            0
        ]
        assert operation["parent_id"] == parent.operation_id
        inventory = operation["outputs"]["conversion_path"][0]["mdtraj_inventory"]
        assert inventory["source_atom_indices"] == [0, 2]
        assert inventory["n_atoms"] == 2
        assert operation["outputs"]["conversion_path"][0]["mdtraj_gro_topology"] == {
            "source": "reader_topology",
            "source_bonds": 2,
            "retained_bonds": 1,
            "coordinates_read": False,
        }
        policy = recorda.CapturePolicy(outputs=False)
        with recorda.session(
            "limited", path=tmp_path / "limited.jsonl", capture_policy=policy
        ):
            copied, receipt = msm.convert(
                source,
                to_form="mdtraj.Topology",
                selection=[2, 0, 2],
                return_recorda=True,
            )
        assert copied.n_atoms == 2
        assert receipt.operations[0]["outputs"] == {}
        source.topology.add_atom("EXTRA", None, source.topology.residue(0))
        with recorda.session("error", path=tmp_path / "error.jsonl") as session:
            with pytest.raises(msm.ArgumentError, match="share an atom axis"):
                msm.convert(source, to_form="mdtraj.Topology", return_recorda=True)
        failed = recorda.inspect_operation(
            tmp_path / "error.jsonl", session.record.operations[0]["id"]
        )
        assert failed.status == "failed"


@pytest.mark.parametrize("order", ["reader", "topology_first", "reader_first"])
@pytest.mark.parametrize("atoms", ["all", [2, 0, 2], []])
def test_mdt_gro_native_inventory_aligns_with_coordinates(tmp_path, order, atoms):
    formats = pytest.importorskip("mdtraj.formats")
    path = tmp_path / "source.gro"
    path.write_text(GRO_TEXT + SECOND)
    with formats.GroTrajectoryFile(str(path)) as reader:
        reader.read(n_frames=1)
        source = {
            "reader": reader,
            "topology_first": [reader.topology, reader],
            "reader_first": [reader, reader.topology],
        }[order]
        obj, report = msm.convert(
            source,
            to_form="molsysmt.MolSys",
            selection=atoms,
            structure_indices=[1, 0, 1],
            strict=True,
            return_report=True,
        )
        assert not report.is_lossy
        assert set(report.audited_scopes) == {
            "topology",
            "structures",
            "chemical_state",
            "source_metadata",
        }
        retained = [0, 1, 2] if atoms == "all" else sorted(set(atoms))
        assert obj.topology.atoms.atom_id.tolist() == [
            ["17", "3", "45"][i] for i in retained
        ]
        assert obj.topology.atoms.atom_name.tolist() == [
            ["O", "H1", "H2"][i] for i in retained
        ]
        assert obj.topology.groups.group_id.tolist() == (["7"] if retained else [])
        np.testing.assert_allclose(
            puw.get_value(obj.structures.coordinates, to_unit="nm"),
            XYZ[[1, 0, 1]][:, retained],
            atol=1e-7,
        )
        state = obj.chemical_states._resolve_chemical_state()
        assert state.connectivity_completeness == "partial"
        assert len(state.bonds) == max(0, len(retained) - 1)
        if retained:
            assert set(state.bonds.evidence) == {"unknown"}
        assert reader._file.read() == SECOND


@pytest.mark.parametrize("reverse", [False, True])
def test_mdt_gro_companion_must_match_even_outside_selection(tmp_path, reverse):
    formats = pytest.importorskip("mdtraj.formats")
    path = tmp_path / "source.gro"
    path.write_text(GRO_TEXT + SECOND)
    with formats.GroTrajectoryFile(str(path)) as reader:
        reader.read(n_frames=1)
        topology = msm.convert(reader, to_form="mdtraj.Topology")
        topology.atom(1).serial = 99
        items = [topology, reader]
        with pytest.raises(
            msm.StructuralInconsistencyError, match="matching ordered atoms"
        ):
            msm.convert(items[::-1] if reverse else items, selection=[0, 2])
        assert reader._file.read() == SECOND


def test_mdt_gro_companion_segment_is_checked_in_both_orders(tmp_path):
    formats = pytest.importorskip("mdtraj.formats")
    path = tmp_path / "source.gro"
    path.write_text(GRO_TEXT)
    with formats.GroTrajectoryFile(str(path)) as reader:
        companion = reader.topology.copy()
        companion.residue(0).segment_id = "S1"
        for source in ([reader, companion], [companion, reader]):
            _, report = msm.convert(source, return_report=True)
            assert [issue.attribute for issue in report.issues] == ["segment_id"]
            with pytest.raises(msm.NotCompatibleConversionError):
                msm.convert(source, strict=True)
            msm.convert(source, selection=[], strict=True)


def test_mdt_gro_recorda_and_strict_projection(tmp_path):
    formats = pytest.importorskip("mdtraj.formats")
    recorda = pytest.importorskip("recorda")
    path = tmp_path / "source.gro"
    path.write_text(GRO_TEXT)
    with formats.GroTrajectoryFile(str(path)) as reader:
        selection = [2, 0, 2]
        with recorda.session("gro", path=tmp_path / "native.jsonl"):
            (obj, report), view = msm.convert(
                reader,
                selection=selection,
                return_report=True,
                return_recorda=True,
            )
        assert not report.is_lossy and obj.topology.n_atoms == 2
        op = recorda.inspect_operation(view.journal_path, view.operation_id).operations[
            0
        ]
        leg = op["outputs"]["conversion_path"][0]
        assert leg["mdtraj_inventory"]["source_atom_indices"] == [0, 2]
        assert leg["mdtraj_gro_topology"]["bond_evidence"] == "unknown"
        assert leg["mdtraj_gro_topology"]["retained_bonds"] == 1
        for target, expected in (
            ("molsysmt.Structures", {"topology", "bonded_atom_pairs"}),
            ("mdtraj.Topology", {"coordinates", "box", "time"}),
        ):
            _, report = msm.convert(
                reader, to_form=target, selection=selection, return_report=True
            )
            assert report.is_lossy and not report.is_exhaustive
            assert {issue.attribute for issue in report.issues} == expected
            with pytest.raises(msm.NotCompatibleConversionError):
                msm.convert(reader, to_form=target, selection=selection, strict=True)
        _, report = msm.convert(
            reader, to_form="molsysmt.Structures", selection=[1], return_report=True
        )
        assert [issue.attribute for issue in report.issues] == ["topology"]
        failed_path = tmp_path / "rejected.jsonl"
        with recorda.session("gro", path=failed_path) as session:
            with pytest.raises(msm.NotCompatibleConversionError):
                msm.convert(
                    reader,
                    to_form="molsysmt.Structures",
                    selection=selection,
                    strict=True,
                )
        failure = recorda.inspect_operation(
            failed_path, session.record.operations[0]["id"]
        )
        assert failure.status == "failed"
        rejection = failure.operations[0]["outputs"]["rejection"]
        assert rejection["reason"] == "strict_loss"
        assert rejection["fields"] == ["bonded_atom_pairs", "topology"]


def test_mdt_gro_conversion_reopens_effective_axes_and_omissions(tmp_path):
    recorda = pytest.importorskip("recorda")
    formats = pytest.importorskip("mdtraj.formats")
    path = tmp_path / "source.gro"
    path.write_text(GRO_TEXT + SECOND)
    journal = tmp_path / "conversion.jsonl"
    options = dict(
        to_form="molsysmt.Structures", selection=[2, 0, 2], structure_indices=[1, 0, 1]
    )
    with formats.GroTrajectoryFile(str(path)) as source:
        ordinary = msm.convert(source, **options)
        with recorda.session("gro", path=journal):
            with recorda.call("user.method", return_recorda=True) as parent:
                output, view = msm.convert(source, return_recorda=True, **options)
        np.testing.assert_array_equal(
            puw.get_value(output.coordinates, to_unit="nm"),
            puw.get_value(ordinary.coordinates, to_unit="nm"),
        )
        op = recorda.inspect_operation(journal, view.operation_id).operations[0]
        assert op["parent_id"] == parent.operation_id
        leg = op["outputs"]["conversion_path"][0]
        assert leg["adapter_indices"] == {
            "atom_indices": [2, 0, 2],
            "structure_indices": [1, 0, 1],
        }
        assert leg["mdtraj_gro"] == {
            "source": "independent_reader",
            "time": "complete_title_series",
            "velocities": "unavailable_from_reader",
            "structure_id": "unavailable_from_reader",
            "n_structures": 3,
            "n_atoms": 3,
        }
        with recorda.session(
            "private",
            path=tmp_path / "private.jsonl",
            capture_policy=recorda.CapturePolicy(outputs=False),
        ):
            _, private = msm.convert(source, return_recorda=True, **options)
        assert private.operations[0]["outputs"] == {}
        with recorda.session("failure", path=tmp_path / "failure.jsonl") as session:
            with pytest.raises(msm.ArgumentError):
                msm.convert(
                    source,
                    to_form="molsysmt.Structures",
                    structure_indices=[2],
                    return_recorda=True,
                )
        failed = recorda.inspect_operation(
            tmp_path / "failure.jsonl", session.record.operations[0]["id"]
        )
        assert failed.status == "failed"
        assert source._file.read() == GRO_TEXT + SECOND


def test_mdt_gro_partial_title_times_are_unavailable(tmp_path):
    formats = pytest.importorskip("mdtraj.formats")
    path = tmp_path / "partial.gro"
    path.write_text(GRO_TEXT + SECOND.replace(" t= 7.5", ""))
    with formats.GroTrajectoryFile(str(path)) as source:
        assert not msm.has_attribute(source, "time")
        assert msm.has_attribute(source, "time", include_none=True)
        assert msm.get(source, time=True, structure_indices=[0]) is None
        assert (
            msm.convert(
                source, to_form="molsysmt.Structures", structure_indices=[0]
            ).time
            is None
        )


def test_mdt_gro_public_attribute_queries_keep_source_iteration(tmp_path):
    formats = pytest.importorskip("mdtraj.formats")
    path = tmp_path / "source.gro"
    path.write_text(GRO_TEXT + SECOND)
    with formats.GroTrajectoryFile(str(path)) as source:
        source.read(n_frames=1)
        names = [atom.name for atom in source.topology.atoms]
        n_atoms, n_structures = msm.get(source, n_atoms=True, n_structures=True)
        assert (n_atoms, n_structures) == (3, 2)
        coords, boxes, times = msm.get(source, coordinates=True, box=True, time=True)
        np.testing.assert_allclose(puw.get_value(coords, to_unit="nm"), XYZ, atol=1e-7)
        np.testing.assert_allclose(puw.get_value(boxes, to_unit="nm"), BOX, atol=1e-7)
        np.testing.assert_allclose(puw.get_value(times, to_unit="ps"), [2.5, 7.5])
        assert [atom.name for atom in source.topology.atoms] == names
        assert source._file.read() == SECOND


@pytest.mark.parametrize("failure", [RuntimeError, KeyboardInterrupt])
def test_mdt_gro_closes_independent_readers_on_failure(failure, monkeypatch, tmp_path):
    formats = pytest.importorskip("mdtraj.formats")
    path = tmp_path / "source.gro"
    path.write_text(GRO_TEXT + SECOND)
    with formats.GroTrajectoryFile(str(path)) as source:
        source.read(n_frames=1)
        created = []
        initialize = formats.GroTrajectoryFile.__init__

        def observe(reader, *args, **kwargs):
            initialize(reader, *args, **kwargs)
            created.append(reader)

        def fail(reader, *args, **kwargs):
            raise failure("independent GRO reader interrupted")

        monkeypatch.setattr(formats.GroTrajectoryFile, "__init__", observe)
        monkeypatch.setattr(formats.GroTrajectoryFile, "read", fail)
        with pytest.raises(failure, match="independent GRO reader interrupted"):
            msm.get(source, coordinates=True)
        assert created and all(reader._file.closed for reader in created)
        assert not source._file.closed
        assert source._file.read() == SECOND
        assert path.read_text() == GRO_TEXT + SECOND
