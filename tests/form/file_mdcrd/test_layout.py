"""Check the raw MDCRD file route independently of trajectory layout."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    FormatError,
    NotImplementedMethodError,
    NotWithThisFormError,
)
from molsysmt.native import MDCRDFileHandler

EDGES = {("file:mdcrd", "file:mdcrd")}
READER = "molsysmt.MDCRDFileHandler"
STRUCTURES = "molsysmt.Structures"
EDGES.update(
    (source, target)
    for source in ("file:mdcrd", READER)
    for target in (READER, STRUCTURES)
)


@pytest.mark.parametrize("mode", ["direct", "public"])
def test_copy_mdcrd_without_layout(tmp_path, mode):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    source = tmp_path / "source.mdcrd"
    source.write_bytes(b"title\n   0.100   0.200   0.300\n   1.000   2.000   3.000\n")
    output = tmp_path / "copy.mdcrd"
    if mode == "direct":
        result = _execute_direct(
            "file:mdcrd", "file:mdcrd", source, output_filename=str(output)
        )
    else:
        result = msm.convert(source, to_form=output)
    assert Path(result) == output and output.read_bytes() == source.read_bytes()
    assert output.stat().st_ino != source.stat().st_ino


def _file(
    tmp_path, *, n_atoms=4, periodic=True, newline="\n", final=True, title="trajectory"
):
    source = tmp_path / "periodic.mdcrd"
    xyz = (np.arange(3 * n_atoms * 3, dtype=float).reshape(3, n_atoms, 3) - 10) / 8
    # Two adjacent fields without any whitespace separator.
    xyz[0, 0, :2] = [-124.125, -456.375]
    lengths = 10.0 + np.arange(9, dtype=float).reshape(3, 3)
    lines = [title]
    for row, box in zip(xyz, lengths, strict=True):
        flat = row.ravel()
        for i in range(0, len(flat), 10):
            lines.append("".join(f"{x:8.3f}" for x in flat[i : i + 10]))
        if periodic:
            lines.append("".join(f"{x:8.3f}" for x in box))
    source.write_bytes((newline.join(lines) + (newline if final else "")).encode())
    opts = dict(n_atoms=n_atoms, box_shape="orthorhombic" if periodic else "none")
    return source, opts, xyz / 10, np.array([np.diag(x) for x in lengths]) / 10


def _nm(x):
    return msm.pyunitwizard.get_value(x, to_unit="nm")


@pytest.mark.parametrize(
    "origin,target", sorted(EDGES - {("file:mdcrd", "file:mdcrd")})
)
@pytest.mark.parametrize("mode", ["direct", "public"])
def test_layout_routes(tmp_path, origin, target, mode):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    source, opts, xyz, box = _file(tmp_path)
    item = source
    if origin == READER:
        item = MDCRDFileHandler(source, **opts)
        opts = {}
    atoms = [3, 0, 3]
    rows = [2, 0, 2]
    if mode == "direct":
        if target == STRUCTURES:
            opts.update(atom_indices=atoms, structure_indices=rows)
        output = _execute_direct(origin, target, item, **opts)
    else:
        if target == STRUCTURES:
            opts.update(selection=atoms, structure_indices=rows)
        output, rep = msm.convert(item, to_form=target, **opts, return_report=True)
        assert rep.is_exhaustive
        assert {i.attribute for i in rep.issues} == (
            {"title"} if target == STRUCTURES else set()
        )
        if origin == READER and target == READER:
            assert rep.outcome == "exact"
    if target == READER:
        assert output is not item and len(output) == 3 and output.n_atoms == 4
        assert output.title == b"trajectory" and output.filename == source
        assert output.box_shape == "orthorhombic"
        np.testing.assert_allclose(_nm(msm.get(output, coordinates=True)), xyz)
        np.testing.assert_allclose(_nm(msm.get(output, box=True)), box)
    else:
        np.testing.assert_allclose(_nm(output.coordinates), xyz[rows][:, atoms])
        np.testing.assert_allclose(_nm(output.box), box[rows])
        assert output.time is None and output.structure_id is None


@pytest.mark.parametrize("periodic", [True, False])
def test_parmed_reference(tmp_path, periodic):
    parmed = pytest.importorskip("parmed")
    source, opts, xyz, box = _file(tmp_path, periodic=periodic)
    reference = parmed.amber.AmberMdcrd(str(source), natom=4, hasbox=periodic)
    try:
        result = msm.convert(source, to_form=STRUCTURES, **opts)
        np.testing.assert_allclose(_nm(result.coordinates), reference.coordinates / 10)
        np.testing.assert_allclose(_nm(result.coordinates), xyz)
        if periodic:
            np.testing.assert_allclose(
                np.diagonal(_nm(result.box), axis1=1, axis2=2), reference.box / 10
            )
            np.testing.assert_allclose(_nm(result.box), box)
        else:
            assert result.box is None
    finally:
        reference.close()


def test_layout_is_external(tmp_path):
    source = tmp_path / "ambiguous.mdcrd"
    source.write_bytes(b"title\n   0.100   0.200   0.300\n   1.000   2.000   3.000\n")
    report = msm.get_conversion_report(source, to_form=STRUCTURES)
    assert report.outcome == "rejected"
    assert {i.attribute for i in report.issues} == {"n_atoms", "box_shape"}
    for opts in ({}, {"n_atoms": 1}, {"box_shape": "none"}):
        with pytest.raises(msm.NotCompatibleConversionError, match="n_atoms"):
            msm.convert(source, to_form=STRUCTURES, **opts)
    one = msm.convert(source, to_form=READER, n_atoms=1, box_shape="orthorhombic")
    two = msm.convert(source, to_form=READER, n_atoms=1, box_shape="none")
    assert len(one) == 1 and len(two) == 2
    assert not msm.has_attribute(two, "box") and msm.get(two, box=True) is None
    assert msm.has_attribute(one, "box")
    np.testing.assert_allclose(_nm(msm.get(one, box=True))[0], np.diag([0.1, 0.2, 0.3]))
    np.testing.assert_allclose(
        _nm(msm.get(two, coordinates=True))[1, 0], [0.1, 0.2, 0.3]
    )
    with pytest.raises(msm.ArgumentError):
        msm.convert(two, to_form=STRUCTURES, n_atoms=2)


@pytest.mark.parametrize(
    "n_atoms,shape",
    [
        (True, "none"),
        (0, "none"),
        (-2, "none"),
        (4.5, "none"),
        (4, False),
        (4, "cubic"),
        (4, "triclinic"),
    ],
)
def test_invalid_layout(tmp_path, n_atoms, shape):
    source, *_ = _file(tmp_path)
    for build in (
        MDCRDFileHandler,
        lambda p, **kwargs: msm.convert(p, to_form=READER, **kwargs),
    ):
        with pytest.raises(msm.ArgumentError):
            build(source, n_atoms=n_atoms, box_shape=shape)


@pytest.mark.parametrize("periodic", [True, False])
@pytest.mark.parametrize(
    "n_atoms,newline,final",
    [(4, "\r\n", True), (10, "\n", False), (10, "\r\n", False), (10, "\n", True)],
)
def test_widths_endings_and_empty_axes(tmp_path, periodic, n_atoms, newline, final):
    source, opts, xyz, box = _file(
        tmp_path,
        n_atoms=n_atoms,
        periodic=periodic,
        newline=newline,
        final=final,
        title="",
    )
    reader = MDCRDFileHandler(source, **opts)
    result, rep = msm.convert(
        reader, to_form=STRUCTURES, strict=True, return_report=True
    )
    assert not rep.is_lossy and rep.is_exhaustive
    np.testing.assert_allclose(_nm(result.coordinates), xyz)
    if periodic:
        np.testing.assert_allclose(_nm(result.box), box)
    assert msm.get(reader, element="atom", selection=[], coordinates=True).shape == (
        3,
        0,
        3,
    )
    assert msm.convert(
        reader, to_form=STRUCTURES, structure_indices=[]
    ).coordinates.shape == (0, n_atoms, 3)


def test_read_only_queries_and_cursor_independence(tmp_path, monkeypatch):
    source, opts, xyz, box = _file(tmp_path)
    reader = MDCRDFileHandler(source, **opts)
    before = source.read_bytes()
    calls = []
    row = MDCRDFileHandler._row

    def observed(self, stream, index):
        calls.append(index)
        return row(self, stream, index)

    monkeypatch.setattr(MDCRDFileHandler, "_row", observed)
    atoms = [3, 0, 3]
    rows = [2, 0, 2]
    assert msm.get(reader, n_atoms=True, n_structures=True) == [4, 3]
    assert msm.get(reader, n_structures=True, structure_indices=[2, 0]) == 2
    assert (
        list(msm.get(reader, element="atom", selection=atoms, atom_index=True)) == atoms
    )
    assert msm.get(reader, element="atom", selection=atoms, n_atoms=True) == 3
    assert calls == []
    chosen = msm.get(
        reader,
        element="atom",
        selection=atoms,
        structure_indices=[2],
        coordinates=True,
        box=True,
        structure_index=True,
        output_type="dictionary",
    )
    np.testing.assert_allclose(_nm(chosen["coordinates"]), xyz[[2]][:, atoms])
    np.testing.assert_allclose(_nm(chosen["box"]), box[[2]])
    assert list(chosen["structure_index"]) == [2] and set(calls) == {2}
    calls.clear()
    chunks = msm.Iterator(
        reader,
        selection=atoms,
        structure_indices=rows,
        chunk=2,
        coordinates=True,
        box=True,
        structure_index=True,
        output_type="dictionary",
    )
    first = next(chunks)
    assert calls == [2, 0]
    second = next(chunks)
    assert calls == rows
    with pytest.raises(StopIteration):
        next(chunks)
    for block, indices in [(first, [2, 0]), (second, [2])]:
        assert list(block["structure_index"]) == indices
        np.testing.assert_allclose(_nm(block["coordinates"]), xyz[indices][:, atoms])
        np.testing.assert_allclose(_nm(block["box"]), box[indices])
    calls.clear()
    for output, indices in zip(
        msm.Iterator(reader, chunk=2), [[0, 1], [2]], strict=True
    ):
        np.testing.assert_allclose(_nm(msm.get(output, coordinates=True)), xyz[indices])
        np.testing.assert_allclose(_nm(msm.get(output, box=True)), box[indices])
    assert calls == [0, 1, 2]
    assert msm.copy(reader) is not reader
    for attr in ("coordinates", "box"):
        with pytest.raises(NotWithThisFormError):
            msm.set(reader, **{attr: msm.get(reader, **{attr: True})})
    with pytest.raises(NotImplementedMethodError):
        msm.extract(reader, selection=[1])
    assert source.read_bytes() == before


@pytest.mark.parametrize("kw", [dict(selection=[3]), dict(structure_indices=[1])])
def test_selection_requires_a_value_target(tmp_path, kw):
    source, opts, *_ = _file(tmp_path)
    reader = MDCRDFileHandler(source, **opts)
    assert msm.get_conversion_report(reader, to_form=READER, **kw).outcome == "rejected"
    for item, kwargs in [(source, opts), (reader, {})]:
        with pytest.raises(NotImplementedMethodError):
            msm.convert(item, to_form=READER, **kw, **kwargs)


@pytest.mark.parametrize(
    "kw", [dict(selection=[-1]), dict(selection=[4]), dict(structure_indices=[3])]
)
def test_bounds(tmp_path, kw):
    source, opts, *_ = _file(tmp_path)
    reader = MDCRDFileHandler(source, **opts)
    for item, kwargs in [(source, opts), (reader, {})]:
        with pytest.raises(msm.ArgumentError):
            msm.convert(item, to_form=STRUCTURES, **kw, **kwargs)


def test_invalid_records_and_replaced_source(tmp_path):
    source, opts, *_ = _file(tmp_path)
    original = source.read_bytes()
    reader = MDCRDFileHandler(source, **opts)
    for content in (
        b"",
        b"title\n",
        original[:-8],
        original.replace(b"-124.125", b"********"),
        original.replace(b"  10.000", b"   0.000"),
    ):
        source.write_bytes(content)
        with pytest.raises(FormatError):
            MDCRDFileHandler(source, **opts)
    source.write_bytes(original.replace(b"  17.000", b"     NaN"))
    with pytest.raises(FormatError, match="changed"):
        msm.get(reader, coordinates=True)
    second = MDCRDFileHandler(source, **opts)
    assert msm.get(second, structure_indices=[0], coordinates=True).shape == (1, 4, 3)
    with pytest.raises(FormatError, match="position 2"):
        msm.get(second, structure_indices=[2], coordinates=True)


def test_mdcrd_report_and_recorda(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source, opts, xyz, box = _file(tmp_path)
    (reader, rep), view = msm.convert(
        source,
        to_form=READER,
        strict=True,
        return_report=True,
        return_recorda=True,
        **opts,
    )
    assert not rep.is_lossy and rep.is_exhaustive and reader.title == b"trajectory"

    def facts(view):
        op = recorda.inspect_operation(view.journal_path, view.operation_id)
        return op.operations[0]["outputs"]["conversion_path"][0]["amber_mdcrd"]

    info = facts(view)
    assert info["layout_source"] == "caller" and info["source_unit"] == "angstrom"
    assert info["box_shape"] == "orthorhombic" and not info["title_omitted"]
    assert (info["n_atoms"], info["n_structures"]) == (4, 3)
    for target in (STRUCTURES, "molsysmt.MolSys", tmp_path / "selected.h5msm"):
        rep = msm.get_conversion_report(reader, to_form=target)
        assert rep.is_lossy and "title" in {x.attribute for x in rep.issues}
        with pytest.raises(msm.NotCompatibleConversionError, match="title"):
            msm.convert(reader, to_form=target, strict=True)
    assert not (tmp_path / "selected.h5msm").exists()
    (result, rep), view = msm.convert(
        reader,
        selection=[1],
        structure_indices=[2, 0],
        return_report=True,
        return_recorda=True,
    )
    info = facts(view)
    assert (
        info["title_omitted"]
        and info["n_selected_atoms"] == 1
        and info["n_selected_structures"] == 2
    )
    np.testing.assert_allclose(
        _nm(msm.get(result, coordinates=True)), xyz[[2, 0]][:, [1]]
    )
    np.testing.assert_allclose(_nm(msm.get(result, box=True)), box[[2, 0]])
    assert rep.is_lossy and "source_metadata" in rep.audited_scopes


def test_reader_h5msm_and_structure_selection(tmp_path):
    source, opts, xyz, box = _file(tmp_path)
    reader = msm.convert(source, to_form=READER, **opts)
    selected = msm.convert(
        reader, to_form=STRUCTURES, selection="atom_index==2", structure_indices=[1]
    )
    np.testing.assert_allclose(_nm(selected.coordinates), xyz[1:2, 2:3])
    output, rep = msm.convert(
        reader,
        to_form=tmp_path / "values.h5msm",
        selection=[3, 1],
        structure_indices=[2, 0],
        return_report=True,
    )
    assert rep.is_lossy and "title" in {i.attribute for i in rep.issues}
    reopened = msm.convert(output, to_form=STRUCTURES)
    np.testing.assert_allclose(_nm(reopened.coordinates), xyz[[2, 0]][:, [3, 1]])
    np.testing.assert_allclose(_nm(reopened.box), box[[2, 0]])


def test_active_units_and_missing_metadata(tmp_path):
    puw = msm.pyunitwizard
    source, opts, xyz, box = _file(tmp_path)
    with puw.context(standard_units=["pm", "fs", "radians", "elementary_charge"]):
        reader = msm.convert(source, to_form=READER, **opts)
        result = msm.convert(reader, to_form=STRUCTURES)
        assert not msm.has_attribute(reader, "time")
        assert not msm.has_attribute(reader, "structure_id")
        assert not msm.has_attribute(reader, "atom_name")
        for key, expected in (("coordinates", xyz), ("box", box)):
            values = msm.get(reader, **{key: True})
            assert puw.get_unit(values) == puw.unit("pm")
            np.testing.assert_allclose(_nm(values), expected)
            np.testing.assert_allclose(_nm(getattr(result, key)), expected)
