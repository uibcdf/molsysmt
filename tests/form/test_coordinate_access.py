"""Exercise coordinates, positions, mutation and cursor independence on both axes."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from tests.conversion_truth.test_declared_coordinate_edges import (
    ATOMS,
    FILES,
    ROWS,
    VALUES,
    source_item,
)

FORMS = ("XYZ", *FILES)


def nm(item):
    return puw.get_value(item, to_unit="nm")


@pytest.mark.parametrize("form", FORMS)
def test_axis_queries(tmp_path, form):
    item = source_item(tmp_path, form)
    assert msm.get(item, n_atoms=True) == 4
    assert msm.get(item, structure_indices=ROWS, n_structures=True) == 4
    assert list(msm.get(item, structure_indices=ROWS, structure_index=True)) == ROWS
    assert (
        list(msm.get(item, element="atom", selection=ATOMS, atom_index=True)) == ATOMS
    )
    coord = msm.get(
        item, element="atom", selection=ATOMS, structure_indices=ROWS, coordinates=True
    )
    np.testing.assert_allclose(nm(coord), VALUES[ROWS][:, ATOMS])
    if form != "XYZ":
        np.testing.assert_allclose(nm(msm.get(item, coordinates=True)), VALUES)


@pytest.mark.parametrize("form", FORMS)
def test_cursor_and_positions(tmp_path, form):
    item = source_item(tmp_path, form)
    chunks = list(
        msm.Iterator(
            item,
            selection=ATOMS,
            structure_indices=ROWS,
            chunk=3,
            output_type="dictionary",
            coordinates=True,
            structure_index=True,
        )
    )
    assert [list(x["structure_index"]) for x in chunks] == [ROWS[:3], ROWS[3:]]
    for block, indices in zip(chunks, (ROWS[:3], ROWS[3:]), strict=True):
        np.testing.assert_allclose(nm(block["coordinates"]), VALUES[indices][:, ATOMS])
    cursor = msm.Iterator(
        item, structure_indices=ROWS, start=1, step=2, stop=4, coordinates=True
    )
    np.testing.assert_allclose(np.concatenate([nm(x) for x in cursor]), VALUES[[0, 1]])
    assert list(msm.Iterator(item, structure_indices=[], coordinates=True)) == []
    assert [
        list(block)
        for block in msm.Iterator(item, selection=ATOMS, atom_index=True, chunk=2)
    ] == [[3, 1], [3]]


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("output", ["molsysmt.MolSys", "molsysmt.Structures"])
def test_native_cursor(tmp_path, form, output):
    item = source_item(tmp_path, form)
    chunks = list(
        msm.Iterator(
            item, selection=[1, 3], structure_indices=ROWS, chunk=3, output_form=output
        )
    )
    assert [msm.get_form(chunk) for chunk in chunks] == [output] * 2
    for block, indices in zip(chunks, (ROWS[:3], ROWS[3:]), strict=True):
        np.testing.assert_allclose(
            nm(msm.get(block, coordinates=True)), VALUES[indices][:, [1, 3]]
        )
        assert msm.get(block, time=True) is None


@pytest.mark.parametrize("form", FORMS)
def test_setter_ownership(tmp_path, form):
    item = source_item(tmp_path, form)
    kw = dict(
        element="atom",
        selection=[3, 0],
        structure_indices=[2, 0],
        coordinates=puw.quantity(np.arange(12.0).reshape(2, 2, 3), "nm"),
    )
    if form == "XYZ":
        msm.set(item, **kw)
        expected = VALUES.copy()
        expected[np.ix_([2, 0], [3, 0])] = np.arange(12.0).reshape(2, 2, 3)
        np.testing.assert_allclose(puw.get_value(item), expected * 10)
    else:
        before = item.read_bytes()
        with pytest.raises(msm.NotWithThisFormError):
            msm.set(item, **kw)
        assert item.read_bytes() == before


@pytest.mark.parametrize("shape", [(3,), (4, 3), (3, 4, 3)])
def test_xyznpy_export_normalizes_rank(tmp_path, shape):
    values = np.arange(np.prod(shape), dtype=float).reshape(shape)
    item = puw.quantity(values * 10, "angstrom")
    out = tmp_path / "out.xyznpy"
    msm.convert(item, to_form=str(out))
    expected = values.reshape((shape[0] if len(shape) == 3 else 1, -1, 3))
    np.testing.assert_allclose(nm(msm.get(out, coordinates=True)), expected)


@pytest.mark.parametrize("form", FILES)
@pytest.mark.parametrize("target", ["molsysmt.Structures", "molsysmt.MolSys"])
def test_native_bridge_applies_selection_once(tmp_path, monkeypatch, form, target):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    item = source_item(tmp_path, form)
    (result, report), view = msm.convert(
        item,
        to_form=target,
        selection=ATOMS,
        structure_indices=ROWS,
        strict=True,
        return_report=True,
        return_recorda=True,
    )
    assert report.is_exhaustive and not report.issues
    atoms = sorted(ATOMS) if form == "file:xyz" else ATOMS
    np.testing.assert_allclose(
        nm(msm.get(result, coordinates=True)), VALUES[ROWS][:, atoms]
    )
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    first, second = reopened.operations[0]["outputs"]["conversion_path"]
    assert (first["target_form"], second["source_form"], second["target_form"]) == (
        "XYZ",
        "XYZ",
        target,
    )
    facts = first["coordinate_document"]
    assert (facts["n_atoms"], facts["n_structures"], facts["length_unit"]) == (
        3,
        4,
        "nm",
    )
    assert facts["atom_order"] == ("source" if form == "file:xyz" else "requested")


@pytest.mark.parametrize("form", FILES)
def test_same_form_selection_receipt_and_alias(tmp_path, form, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    path = source_item(tmp_path, form)
    original = path.read_bytes()
    link = tmp_path / ("link" + path.suffix)
    link.hardlink_to(path)
    from molsysmt._private.smonitor import ArgumentError

    with pytest.raises(ArgumentError):
        msm.convert(path, to_form=str(link), selection=ATOMS)
    assert path.read_bytes() == original
    for selection, method in [("all", "byte_copy"), (ATOMS, "serialize")]:
        out = tmp_path / (method + path.suffix)
        _, view = msm.convert(
            path, to_form=str(out), selection=selection, return_recorda=True
        )
        receipt = recorda.inspect_operation(view.journal_path, view.operation_id)
        (leg,) = receipt.operations[0]["outputs"]["conversion_path"]
        assert leg["coordinate_document"]["method"] == method
        if method == "byte_copy":
            assert out.read_bytes() == original
        else:
            np.testing.assert_array_equal(
                nm(msm.get(out, coordinates=True)), VALUES[:, ATOMS]
            )


@pytest.mark.parametrize("form", FILES)
@pytest.mark.parametrize("native", [False, True])
def test_one_index_per_cursor_and_no_open_handle(tmp_path, form, native, monkeypatch):
    from molsysmt.form import _coordinate_files as streams

    cls = streams._TextIndex if form == "file:xyz" else streams._BinaryIndex
    builds = []
    original_init = cls.__init__

    def count(index, path):
        builds.append(str(path))
        original_init(index, path)

    monkeypatch.setattr(cls, "__init__", count)
    path = source_item(tmp_path, form)
    opts = {} if native else {"coordinates": True}
    cursor = msm.Iterator(path, structure_indices=ROWS, **opts)
    next(cursor)
    next(cursor)
    assert builds == [str(path)]
    with path.open("ab") as stream:
        stream.write(b"!")
    with pytest.raises(ValueError, match="changed"):
        next(cursor)


@pytest.mark.parametrize("form", FILES)
def test_subset_rejects_truncation_before_overwrite(tmp_path, form):
    source = source_item(tmp_path, form)
    source.write_bytes(source.read_bytes()[:-43])
    out = tmp_path / ("existing" + source.suffix)
    out.write_bytes(b"keep")
    with pytest.raises(ValueError):
        msm.convert(source, to_form=str(out), selection=[1], structure_indices=[2])
    assert out.read_bytes() == b"keep"


@pytest.mark.parametrize("form", FORMS)
def test_direct_stride_and_empty_selections(tmp_path, form):
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.form import _dict_modules

    item = source_item(tmp_path, form)
    factory = _dict_modules[form].StructuresIterator
    chunks = list(factory(item, interval=2, structure_indices=ROWS, atom_indices=ATOMS))
    np.testing.assert_allclose(
        np.concatenate([nm(block) for block in chunks]), VALUES[ROWS[::2]][:, ATOMS]
    )
    with pytest.raises(ArgumentError):
        factory(item, interval=2, step=3)
    empty = msm.get(
        item, element="atom", selection=[], structure_indices=[1, 0], coordinates=True
    )
    assert empty.shape == (2, 0, 3)


def test_xyz_unassigned_mechanics_is_lossy_and_native_storage_is_independent(tmp_path):
    item = source_item(tmp_path, "XYZ")
    with pytest.raises(msm.NotCompatibleConversionError, match="coordinates"):
        msm.convert(item, to_form="molsysmt.MolecularMechanics", strict=True)
    structures = msm.convert(item, to_form="molsysmt.Structures")
    msm.set(item, coordinates=puw.quantity(np.zeros(VALUES.shape), "nm"))
    np.testing.assert_allclose(nm(structures.coordinates), VALUES)


@pytest.mark.parametrize("form", FILES)
def test_session_extraction_is_independent(tmp_path, form):
    item = source_item(tmp_path, form)
    before = item.read_bytes()
    output = msm.extract(item, selection=ATOMS, structure_indices=ROWS)
    try:
        assert str(output) != str(item)
        np.testing.assert_array_equal(
            nm(msm.get(output, coordinates=True)), VALUES[ROWS][:, ATOMS]
        )
        assert item.read_bytes() == before
    finally:
        from molsysmt._private.session_files import discard_copy

        discard_copy(output)


@pytest.mark.parametrize("shape", [(3, 4, 2), (4, 3, 3)])
def test_inconsistent_binary_header(tmp_path, shape):
    path = tmp_path / "bad.xyznpy"
    with path.open("wb") as stream:
        np.save(stream, shape)
        np.save(stream, VALUES)
    with pytest.raises(ValueError, match="shape"):
        msm.get(path, coordinates=True)
