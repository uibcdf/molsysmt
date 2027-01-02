"""Use asymmetric positions and a nonadjacent bond to distinguish both atom axes."""

import gzip

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, NotImplementedMethodError
from molsysmt.form import _dict_modules, load_converter

FORM = "mdtraj.PDBTrajectoryFile"
puw = msm.pyunitwizard
XYZ = np.arange(36).reshape(3, 4, 3) / 100
BOX = np.array([[2, 0, 0], [1.5, 1.5 * np.sqrt(3), 0], [0, 0, 4]])


@pytest.fixture
def literal(tmp_path):
    path = tmp_path / "selected.pdb"
    text = "CRYST1   20.000   30.000   40.000  90.00  90.00  60.00 P 1           1\n"
    for k, frame in enumerate(XYZ * 10):
        text += f"MODEL     {k + 1:4d}\n"
        for j, (x, y, z) in enumerate(frame, 1):
            text += f"HETATM{j:5d}  C{j}  LIG A   1    {x:8.3f}{y:8.3f}{z:8.3f}  1.00  0.00           C  \n"
        text += "ENDMDL\n"
    text += "CONECT    2    4\nEND\n"
    path.write_text(text)
    yield path
    assert path.read_text() == text


@pytest.mark.parametrize("direct", [True, False])
@pytest.mark.parametrize(
    "target", ["mdtraj.Topology", "molsysmt.MolSys", "molsysmt.Structures"]
)
@pytest.mark.parametrize(
    "atoms,rows", [([3, 1, 3], [2, 0, 2]), ([], [0]), ([2, 0], [])]
)
def test_pdb_reader_selected_outputs(literal, direct, target, atoms, rows):
    md = pytest.importorskip("mdtraj")
    module = _dict_modules[FORM]
    with md.formats.PDBTrajectoryFile(str(literal)) as reader:
        before = reader.positions.copy()
        if direct:
            out = load_converter(module, module._convert_to[target])(
                reader, atom_indices=atoms, structure_indices=rows
            )
        else:
            out = msm.convert(
                reader, to_form=target, selection=atoms, structure_indices=rows
            )
        assert msm.get_form(out) == target
        expected = atoms if target == "molsysmt.Structures" else sorted(set(atoms))
        labels = [f"C{i + 1}" for i in expected]
        bonds = [(0, 1)] if expected == [1, 3] else []
        if target == "mdtraj.Topology":
            assert [a.name for a in out.atoms] == labels
            assert [a.serial for a in out.atoms] == [i + 1 for i in expected]
            assert [(a.index, b.index) for a, b in out.bonds] == bonds
        else:
            if target == "molsysmt.MolSys":
                assert out.topology.atoms.atom_name.tolist() == labels
                assert out.topology.atoms.atom_id.tolist() == [
                    str(i + 1) for i in expected
                ]
                assert msm.get(out, n_bonds=True) == len(bonds)
                out = out.structures
            np.testing.assert_allclose(
                puw.get_value(out.coordinates, to_unit="nm"),
                XYZ[rows][:, expected, :],
                atol=1e-7,
            )
            np.testing.assert_allclose(
                puw.get_value(out.box, to_unit="nm"),
                np.repeat(BOX[None, :, :], len(rows), axis=0),
                atol=1e-6,
            )
        np.testing.assert_array_equal(reader.positions, before)
        assert reader.topology.n_atoms == 4 and reader.topology.n_bonds == 1


def test_repeat_query_through_native_inventory(literal):
    """Keep both ways of composing the PDB query against independent positions."""
    md = pytest.importorskip("mdtraj")
    query = dict(selection=[3, 1, 3], structure_indices=[2, 0, 2])
    target = "molsysmt.Structures"
    with md.formats.PDBTrajectoryFile(str(literal)) as reader:
        direct = msm.convert(reader, to_form=target, **query)
        full = msm.convert(reader, to_form="molsysmt.MolSys")
        selected = msm.convert(reader, to_form="molsysmt.MolSys", **query)

    # The reduced inventory [1, 3] carries the structure query already.
    retained = msm.convert(selected, to_form=target)
    np.testing.assert_allclose(
        puw.get_value(retained.coordinates, to_unit="nm"),
        XYZ[[2, 0, 2]][:, [1, 3]],
        atol=1e-7,
    )
    late = msm.convert(full, to_form=target, **query)
    remapped = msm.convert(selected, to_form=target, selection=[1, 0, 1])
    for result in (direct, late, remapped):
        np.testing.assert_allclose(
            puw.get_value(result.coordinates, to_unit="nm"),
            XYZ[[2, 0, 2]][:, [3, 1, 3]],
            atol=1e-7,
        )
        np.testing.assert_allclose(
            puw.get_value(result.box, to_unit="nm"),
            np.repeat(BOX[None, :, :], 3, axis=0),
            atol=1e-6,
        )


def test_pdb_group_count_and_structure_blocks(literal):
    md = pytest.importorskip("mdtraj")
    with md.formats.PDBTrajectoryFile(str(literal)) as reader:
        assert msm.get(reader, n_groups=True, n_structures=True) == [1, 3]
        assert msm.get(reader, element="atom", selection=[], n_groups=True) == 0
        assert msm.get(reader, structure_id=True, time=True) == [None, None]
        with pytest.raises(msm.NotWithThisFormError):
            msm.set(
                reader,
                selection=[0],
                structure_indices=[0],
                coordinates=puw.quantity(XYZ[:1, :1], "nm"),
            )
        with pytest.raises(ArgumentError):
            msm.set(reader, n_groups=2)
        rows, atoms = [2, 0, 2], [3, 1, 3]
        blocks = list(
            msm.Iterator(
                reader,
                selection=atoms,
                structure_indices=rows,
                chunk=2,
                coordinates=True,
                box=True,
                structure_index=True,
                output_type="dictionary",
            )
        )
        assert [block["structure_index"] for block in blocks] == [[2, 0], [2]]
        for block in blocks:
            positions = block["structure_index"]
            np.testing.assert_allclose(
                puw.get_value(block["coordinates"], to_unit="nm"),
                XYZ[positions][:, atoms],
                atol=1e-7,
            )
            np.testing.assert_allclose(
                puw.get_value(block["box"], to_unit="nm"),
                np.repeat(BOX[None], len(positions), axis=0),
                atol=1e-6,
            )
        assert list(msm.Iterator(reader, coordinates=True, structure_indices=[])) == []
        assert reader.topology.n_atoms == 4


def test_pdb_reader_projection_reports_only_selected_bonds(literal):
    md = pytest.importorskip("mdtraj")
    with md.formats.PDBTrajectoryFile(str(literal)) as reader:
        for selection, expected in (
            ([3, 1, 3], {"topology", "bonded_atom_pairs"}),
            ([0, 1], {"topology"}),
            ([], set()),
        ):
            result, report = msm.convert(
                reader,
                to_form="molsysmt.Structures",
                selection=selection,
                structure_indices=[2, 0],
                return_report=True,
            )
            assert {issue.attribute for issue in report.issues} == expected
            assert report.is_lossy == bool(expected)
            assert result.coordinates.shape == (2, len(selection), 3)
            if expected:
                with pytest.raises(msm.NotCompatibleConversionError):
                    msm.convert(
                        reader,
                        to_form="molsysmt.Structures",
                        selection=selection,
                        strict=True,
                    )
        result, report = msm.convert(
            reader, to_form="mdtraj.Topology", return_report=True
        )
        assert result.n_bonds == 1
        assert {issue.attribute for issue in report.issues} == {"coordinates", "box"}
        assert not report.is_exhaustive


def test_pdb_inventory_bonds_and_coordinates_share_source_positions(literal):
    md = pytest.importorskip("mdtraj")
    with md.formats.PDBTrajectoryFile(str(literal)) as reader:
        atoms, rows = [3, 1, 3], [2, 0, 2]
        result = msm.get(
            reader,
            element="atom",
            selection=atoms,
            structure_indices=rows,
            atom_name=True,
            atom_id=True,
            atom_type=True,
            group_id=True,
            chain_id=True,
            coordinates=True,
            output_type="dictionary",
        )
        assert result["atom_name"] == ["C4", "C2", "C4"]
        assert result["atom_id"] == ["4", "2", "4"]
        assert result["atom_type"] == ["C"] * 3
        assert result["chain_id"] == ["A"] * 3
        assert result["group_id"] == ["1"] * 3
        np.testing.assert_allclose(
            puw.get_value(result["coordinates"], to_unit="nm"),
            XYZ[rows][:, atoms],
            atol=1e-7,
        )
        assert msm.get(reader, element="chain", atom_index=True, group_index=True) == [
            [[0, 1, 2, 3]],
            [[0]],
        ]
        assert msm.get(reader, n_bonds=True, n_chains=True) == [1, 1]
        assert list(
            msm.Iterator(
                reader,
                element="bond",
                selection=[0, 0],
                bond_index=True,
                bonded_atom_pairs=True,
                output_type="dictionary",
                chunk=2,
            )
        ) == [{"bond_index": [0, 0], "bonded_atom_pairs": [[1, 3], [1, 3]]}]
        labels = dict(
            atom_name=True,
            atom_id=True,
            atom_type=True,
            group_id=True,
            group_name=True,
            group_type=True,
            chain_id=True,
        )
        expected = msm.get(
            reader, element="atom", selection=[1, 3], output_type="dictionary", **labels
        )
        for target in ("mdtraj.Topology", "molsysmt.MolSys"):
            selected = msm.convert(
                reader, to_form=target, selection=atoms, structure_indices=rows
            )
            assert (
                msm.get(selected, element="atom", output_type="dictionary", **labels)
                == expected
            )
            assert msm.get(selected, element="bond", bonded_atom_pairs=True) == [[0, 1]]
        cursor = msm.Iterator(reader, selection=atoms, atom_name=True, chunk=2)
        reader.topology.atom(3).name = "CHANGED"
        assert list(cursor) == [["C4", "C2"], ["C4"]]
        assert msm.get(reader, element="atom", selection=[3], atom_name=True) == [
            "CHANGED"
        ]
        with pytest.raises(msm.NotWithThisFormError):
            msm.set(reader, element="atom", selection=[0], atom_name=["OTHER"])


def test_pdb_getters_and_whole_reader_ownership(literal):
    md = pytest.importorskip("mdtraj")
    with md.formats.PDBTrajectoryFile(str(literal)) as reader:
        np.testing.assert_allclose(
            puw.get_value(msm.get(reader, coordinates=True), to_unit="nm"),
            XYZ,
            atol=1e-7,
        )
        indices, coordinates = msm.get(
            reader,
            element="atom",
            selection=[3, 1, 3],
            structure_indices=[2, 0, 2],
            atom_index=True,
            coordinates=True,
        )
        assert indices == [3, 1, 3]
        np.testing.assert_allclose(
            puw.get_value(coordinates, to_unit="nm"),
            XYZ[[2, 0, 2]][:, indices, :],
            atol=1e-7,
        )
        with puw.context(standard_units=["angstrom", "ps", "radians"]):
            out = msm.convert(reader, to_form="molsysmt.MolSys")
            lengths, angles = msm.get(
                reader, structure_indices=[1, 0], box_lengths=True, box_angles=True
            )
            np.testing.assert_allclose(
                puw.get_value(lengths, to_unit="nm"), [[2, 3, 4]] * 2, atol=1e-6
            )
            np.testing.assert_allclose(
                puw.get_value(angles, to_unit="degrees"), [[90, 90, 60]] * 2, atol=1e-4
            )
            assert not np.shares_memory(
                puw.get_value(out.structures.coordinates), reader.positions
            )
            np.testing.assert_allclose(
                puw.get_value(out.structures.coordinates, to_unit="nm"), XYZ, atol=1e-7
            )
        detached = msm.convert(reader, to_form="mdtraj.Topology")
        detached.atom(0).name = "NEW"
        assert reader.topology.atom(0).name == "C1"
        with pytest.raises(NotImplementedMethodError, match="cannot be cloned"):
            msm.convert(reader, to_form=FORM)
        with pytest.raises(NotImplementedMethodError, match="complete source"):
            msm.convert(reader, to_form=FORM, copy_if_all=False, selection=[1])
        with pytest.raises(ArgumentError):
            msm.convert(reader, to_form="mdtraj.Topology", selection=[4])
        with pytest.raises(ArgumentError):
            msm.convert(reader, to_form="molsysmt.Structures", structure_indices=[3])


def test_missing_cell_and_misaligned_topology(literal, tmp_path):
    md = pytest.importorskip("mdtraj")
    path = tmp_path / "nonperiodic.pdb"
    path.write_text(literal.read_text().split("\n", 1)[1])
    with md.formats.PDBTrajectoryFile(str(path)) as reader:
        assert msm.get(reader, box=True) is None
        assert not msm.has_attribute(reader, "box")
        assert msm.has_attribute(reader, "box", include_none=True)
        assert not msm.has_attribute(reader, "box_angles")
        assert msm.convert(reader, to_form="molsysmt.MolSys").structures.box is None
        group = reader.topology.residue(0)
        reader.topology.add_atom("EXTRA", md.element.carbon, group)
        with pytest.raises(ArgumentError, match="share an atom axis"):
            msm.get(reader, element="atom", atom_name=True)
        with pytest.raises(ArgumentError, match="share an atom axis"):
            msm.Iterator(reader, element="group", group_name=True)
        for target in ("mdtraj.Topology", "molsysmt.MolSys"):
            with pytest.raises(ArgumentError, match="share an atom axis"):
                msm.convert(reader, to_form=target, selection=[1, 3])


def test_reader_certificate_and_native_reopen(literal, tmp_path, monkeypatch):
    pytest.importorskip("mdtraj")
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    with msm.convert(literal, to_form=FORM) as reader:
        native, view = msm.convert(
            reader,
            to_form="molsysmt.MolSys",
            selection=[3, 1, 3],
            structure_indices=[2, 0, 2],
            return_recorda=True,
        )
    op = recorda.inspect_operation(view.journal_path, view.operation_id)
    leg = op.operations[0]["outputs"]["conversion_path"][-1]
    assert leg["adapter_indices"]["atom_indices"] == [3, 1, 3]
    assert leg["mdtraj_inventory"]["source_atom_indices"] == [1, 3]
    path = tmp_path / "selected.h5msm"
    msm.convert(native, to_form=str(path))
    compressed = literal.with_suffix(".pdb.gz")
    compressed.write_bytes(gzip.compress(literal.read_bytes(), mtime=0))
    via_gzip = msm.convert(
        compressed,
        to_form="molsysmt.MolSys",
        selection=[3, 1],
        structure_indices=[2, 0, 2],
        get_missing_bonds=False,
    )
    for item in [via_gzip, msm.convert(str(path), to_form="molsysmt.MolSys")]:
        assert item.topology.atoms.atom_name.tolist() == ["C2", "C4"]
        assert msm.get(item, n_bonds=True) == 1
        np.testing.assert_allclose(
            puw.get_value(item.structures.coordinates, to_unit="nm"),
            XYZ[[2, 0, 2]][:, [1, 3]],
            atol=1e-7,
        )
        np.testing.assert_allclose(
            puw.get_value(item.structures.box, to_unit="nm"),
            np.repeat(BOX[None, :, :], 3, axis=0),
            atol=1e-6,
        )
