"""Check the single CHARMM card axis across paths, readers and native output."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import FormatError, NotWithThisFormError

EDGES = {
    ("file:crd", target)
    for target in (
        "file:crd",
        "molsysmt.MolSys",
        "molsysmt.Structures",
        "molsysmt.Topology",
        "openmm.CharmmCrdFile",
    )
} | {("openmm.CharmmCrdFile", "molsysmt.MolSys")}

CARD = """* test labels
*
3
23 10 ALA CA 1.0 2.0 3.0 A 1 0.0
41 10 ALA N 4.0 5.0 6.0 A 1 0.5
77 10 GLY CA 7.0 8.0 9.0 B 1 0.0
"""
XYZ = np.arange(1, 10, dtype=float).reshape(1, 3, 3)


@pytest.fixture
def card(tmp_path):
    path = tmp_path / "test.crd"
    path.write_text(CARD)
    return str(path)


@pytest.fixture(params=["path", "reader"])
def source(request, card):
    if request.param == "path":
        return card
    return pytest.importorskip("openmm.app").CharmmCrdFile(card)


@pytest.mark.parametrize("origin,target", sorted(EDGES))
@pytest.mark.parametrize("route", ["direct", "public"])
def test_card_routes(card, tmp_path, origin, target, route):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    if "openmm.CharmmCrdFile" in (origin, target):
        app = pytest.importorskip("openmm.app")
    item = card if origin == "file:crd" else app.CharmmCrdFile(card)
    output = tmp_path / "copy.crd"
    if route == "direct":
        kwargs = {"output_filename": str(output)} if target == "file:crd" else {}
        result = _execute_direct(origin, target, item, **kwargs)
    else:
        result = msm.convert(
            item, to_form=str(output) if target == "file:crd" else target
        )
    assert msm.get_form(result) == target
    assert Path(card).read_text() == CARD
    if target == "file:crd":
        assert Path(result) == output
        assert output.read_text() == CARD
    if target != "molsysmt.Structures":
        assert msm.get(result, element="atom", atom_id=True) == ["23", "41", "77"]
        assert msm.get(result, element="atom", group_index=True) == [0, 0, 1]
        assert msm.get(result, element="atom", group_name=True) == ["ALA", "ALA", "GLY"]
        assert msm.get(result, element="group", group_id=True) == ["10", "10"]
    if target != "molsysmt.Topology":
        assert msm.get(result, n_structures=True) == 1
        np.testing.assert_allclose(
            puw.get_value(msm.get(result, coordinates=True), to_unit="angstrom"), XYZ
        )
        assert not msm.has_attribute(result, "structure_id")
    if target == "molsysmt.MolSys":
        assert result.chemical_states is None
        assert result.topology.chains.chain_name.tolist() == ["A", "B"]


def test_separate_segment_and_structure_axes(source):
    assert msm.get(source, n_atoms=True, n_groups=True, n_structures=True) == [3, 2, 1]
    assert msm.get(source, n_structures=True, structure_indices=[]) == 0
    assert msm.get(source, n_structures=True, structure_indices=[0, 0]) == 2
    assert msm.get(source, structure_index=True, structure_indices=[0, 0]) == [0, 0]
    assert not {"structure_id", "time", "box"}.intersection(msm.get_attributes(source))
    selected = msm.get(
        source,
        element="atom",
        selection=[2, 0, 2],
        structure_indices=[0, 0],
        atom_id=True,
        group_name=True,
        coordinates=True,
        output_type="dictionary",
    )
    assert selected["atom_id"] == ["77", "23", "77"]
    assert selected["group_name"] == ["GLY", "ALA", "GLY"]
    np.testing.assert_allclose(
        puw.get_value(selected["coordinates"], to_unit="angstrom"),
        XYZ[np.ix_([0, 0], [2, 0, 2])],
    )
    subset = msm.convert(source, selection=[2, 0], structure_indices=[0, 0])
    assert subset.topology.atoms.atom_id.tolist() == ["23", "77"]
    np.testing.assert_allclose(
        puw.get_value(subset.structures.coordinates, to_unit="angstrom"),
        XYZ[np.ix_([0, 0], [0, 2])],
    )


@pytest.mark.parametrize("attribute", ["box", "time", "structure_id"])
def test_legacy_direct_reads_do_not_advertise_missing_metadata(card, attribute):
    from molsysmt.form import file_crd

    getter = getattr(file_crd, f"get_{attribute}_from_system")
    assert getter(card, structure_indices=[0]) is None
    assert not msm.has_attribute(card, attribute)
    assert attribute not in msm.get_attributes(card)


def test_segment_distinguishes_repeated_group_labels_in_selected_counts(source):
    assert msm.get(
        source, element="atom", selection=[1, 0, 1], n_atoms=True, n_groups=True
    ) == [3, 1]
    assert msm.get(source, element="atom", selection=[2, 0, 2], n_groups=True) == 2
    assert msm.get(
        source,
        element="group",
        selection=[1, 0, 1],
        n_atoms=True,
        n_groups=True,
        atom_index=True,
        atom_id=True,
        atom_name=True,
        atom_type=True,
        output_type="dictionary",
    ) == {
        "n_atoms": [1, 2, 1],
        "n_groups": 3,
        "atom_index": [[2], [0, 1], [2]],
        "atom_id": [["77"], ["23", "41"], ["77"]],
        "atom_name": [["CA"], ["CA", "N"], ["CA"]],
        "atom_type": [["C"], ["C", "N"], ["C"]],
    }
    assert list(
        msm.Iterator(
            source, element="group", selection=[1, 0, 1], atom_index=True, chunk=2
        )
    ) == [[[2], [0, 1]], [[2]]]


def test_read_only_cards_and_independent_inventory_and_coordinate_blocks(source, card):
    with pytest.raises(NotWithThisFormError):
        msm.set(source, atom_name=["x", "y", "z"])
    with pytest.raises(NotWithThisFormError):
        msm.set(source, coordinates=puw.quantity(np.zeros_like(XYZ), "nm"))
    assert list(msm.Iterator(source, selection=[2, 0, 2], atom_id=True, chunk=2)) == [
        ["77", "23"],
        ["77"],
    ]
    assert list(
        msm.Iterator(source, element="group", selection=[1, 0], group_name=True)
    ) == [["GLY"], ["ALA"]]
    blocks = list(
        msm.Iterator(
            source,
            coordinates=True,
            structure_index=True,
            selection=[2, 0, 2],
            structure_indices=[0, 0, 0],
            chunk=2,
            output_type="dictionary",
        )
    )
    assert [b["structure_index"] for b in blocks] == [[0, 0], [0]]
    np.testing.assert_allclose(
        puw.get_value(blocks[0]["coordinates"], to_unit="angstrom"),
        XYZ[np.ix_([0, 0], [2, 0, 2])],
    )
    assert blocks[1]["coordinates"].shape == (1, 3, 3)
    native = list(msm.Iterator(source, structure_indices=[0, 0, 0], chunk=2))
    assert [msm.get(x, n_structures=True) for x in native] == [2, 1]
    assert Path(card).read_text() == CARD
    np.testing.assert_allclose(
        puw.get_value(msm.get(source, coordinates=True), to_unit="angstrom"), XYZ
    )


def test_reader_metadata_preflight_and_recorda(card, tmp_path, monkeypatch):
    app = pytest.importorskip("openmm.app")
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    item = app.CharmmCrdFile(card)
    item.tag = "control"
    opts = dict(to_form="molsysmt.MolSys", selection=[2, 0], structure_indices=[0, 0])
    report = msm.get_conversion_report(item, **opts)
    assert report.is_exhaustive and report.is_lossy
    assert {x.attribute for x in report.issues} == {"title", "weighting", "tag"}
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(item, strict=True, **opts)
    (result, after), view = msm.convert(
        item, return_report=True, return_recorda=True, **opts
    )
    assert after == report
    assert result.topology.groups.group_name.tolist() == ["ALA", "GLY"]
    op = recorda.inspect_operation(view.journal_path, view.operation_id)
    leg = op.operations[0]["outputs"]["conversion_path"][-1]
    assert leg["crd_inventory"]["group_key"] == ["segment", "residue_number"]
    assert leg["crd_coordinates"]["n_selected_atoms"] == 2
    assert set(leg["crd_coordinates"]["omitted_fields"]) == {
        "title",
        "weighting",
        "tag",
    }
    del item.tag
    item.title = []
    item.weighting = []
    assert not msm.get_conversion_report(item, **opts).is_lossy
    msm.convert(item, strict=True, **opts)


def test_card_rows_decoded_once_per_native_conversion(card, monkeypatch):
    from molsysmt.form.file_crd import _card

    calls = []
    decode = _card._decode

    def count(path):
        calls.append(path)
        return decode(path)

    monkeypatch.setattr(_card, "_decode", count)
    assert msm.convert(card).topology.n_groups == 2
    assert calls == [card]
    Path(card).write_text(CARD.replace("GLY", "SER"))
    assert msm.convert(card).topology.groups.group_name.tolist() == ["ALA", "SER"]
    assert calls == [card, card]


@pytest.mark.parametrize("scale", [1, 2])
def test_fixed_width_coordinates_can_touch(scale, tmp_path):
    p = tmp_path / "packed.crd"
    values = (
        [-123.45678, -234.56789, -345.67891]
        if scale == 1
        else [-12345678.123456789, -23456789.123456789, -34567891.123456789]
    )
    prefix = (
        f"{1:5d}{3:5d} ALA  CA  "
        if scale == 1
        else f"{1:10d}{3:10d}  {'ALA':8s}  {'CA':8s}"
    )
    header = "1" if scale == 1 else "1 EXT"
    xyz = "".join(f"{value:{scale * 10}.{scale * 5}f}" for value in values)
    p.write_text(
        "* packed\n*\n"
        + header
        + "\n"
        + prefix
        + xyz
        + " " * scale
        + f"{'AB':{scale * 4}s} 1 0\n"
    )
    result = msm.convert(str(p))
    assert result.topology.chains.chain_name.tolist() == ["AB"]
    np.testing.assert_allclose(
        puw.get_value(result.structures.coordinates, to_unit="angstrom")[0, 0], values
    )


@pytest.mark.parametrize(
    "content",
    [
        "* header only\n",
        "-1\n",
        CARD.replace("\n3\n", "\n4\n"),
        CARD.replace("7.0", "nan"),
        CARD.replace("ALA N", "GLY N"),
    ],
)
def test_invalid_card_cannot_publish_a_native_system(tmp_path, content):
    path = tmp_path / "invalid.crd"
    path.write_text(content)
    with pytest.raises(FormatError):
        msm.convert(str(path))
