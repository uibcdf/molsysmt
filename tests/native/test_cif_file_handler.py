"""Exercising the native CIF document codec through local files."""

import gzip

import numpy as np
import pytest
from mmcif.io.PdbxWriter import PdbxWriter

import molsysmt as msm
from molsysmt.native.bcif_file_handler import BinaryCifFileHandler
from molsysmt.native.cif_file_handler import CifFileHandler


@pytest.mark.parametrize("suffix", [".cif", ".cif.gz", ".bcif", ".bcif.gz"])
def test_document_limit_is_in_uncompressed_bytes(tmp_path, monkeypatch, suffix):
    from molsysmt.native import cif_file_handler

    if suffix.startswith(".bcif"):
        factory = BinaryCifFileHandler
        document = [("B", [("_entry", 1, [("id", ["β" * 300], None)])])]
    else:
        factory = CifFileHandler
        document = [("B", [(False, ["_entry.id"], ["'{}'".format("β" * 300)])])]
    path = tmp_path / f"source{suffix}"
    factory(path).write_document(document)
    original = path.read_bytes()
    size = len(gzip.decompress(original)) if suffix.endswith(".gz") else len(original)
    monkeypatch.setattr(cif_file_handler, "_MAX_DOCUMENT_BYTES", size)
    assert factory(path).read_document() == document
    monkeypatch.setattr(cif_file_handler, "_MAX_DOCUMENT_BYTES", size - 1)
    with pytest.raises(ValueError, match="materialized reader limit"):
        factory(path).read_document()
    dest = tmp_path / f"output{suffix}"
    with pytest.raises(ValueError, match="materialized reader limit"):
        factory(dest).write_document(document)
    assert path.read_bytes() == original
    assert set(tmp_path.iterdir()) == {path}


def test_cif_document_preserves_literals_missing_values_and_block_order(tmp_path):
    source = tmp_path / "source.cif"
    source.write_bytes(
        b"data_first\r\n"
        b"_name.value 'a dog's life'\r\n"
        b"loop_\r\n_notes.a\r\n_notes.b\r\n"
        b". '?'\r\n'.' ?\r\n"
        b"_notes.long\r\n; first\r\n # part of the value\r\n;\r\n"
        b"data_second\r\n_entry.id other\r\n"
    )
    document = CifFileHandler(source).read_document()
    assert document == [
        (
            "first",
            [
                (False, ["_name.value"], ["'a dog's life'"]),
                (True, ["_notes.a", "_notes.b"], [".", "'?'", "'.'", "?"]),
                (False, ["_notes.long"], ["; first\r\n # part of the value\r\n;"]),
            ],
        ),
        ("second", [(False, ["_entry.id"], ["other"])]),
    ]

    plain = tmp_path / "written.cif"
    compressed = tmp_path / "compressed.cif.gz"
    repeat = tmp_path / "repeat.cif.gz"
    for output in (plain, compressed, repeat):
        handler = CifFileHandler(output)
        handler.write_document(document)
        assert handler.read_document() == document

    assert gzip.decompress(compressed.read_bytes()) == plain.read_bytes()
    assert repeat.read_bytes() == compressed.read_bytes()


def test_cif_document_write_rejects_invalid_content_and_existing_destination(tmp_path):
    output = tmp_path / "destination.cif.gz"
    handler = CifFileHandler(output)

    with pytest.raises(ValueError, match="CIF"):
        handler.write_document([("test", [(False, ["_entry.id"], ["two values"])])])
    assert list(tmp_path.iterdir()) == []

    output.write_bytes(b"An existing file")
    with pytest.raises(FileExistsError):
        handler.write_document([("test", [(False, ["_entry.id"], ["one"])])])
    assert output.read_bytes() == b"An existing file"
    assert list(tmp_path.iterdir()) == [output]


def test_cif_columns_keep_file_order_raw_values_and_empty_blocks(tmp_path):
    source = tmp_path / "input.cif.gz"
    content = (
        "data_first\n_entry.id first\n"
        "loop_\n_atom_site.id\n_atom_site.Cartn_x\n_atom_site.occupancy\n"
        "one -1.00 '.'\ntwo 0.00 .\nthree 5.30 ?\n"
        "data_second\n_other.name second\n"
    )
    source.write_bytes(gzip.compress(content.encode()))
    handler = CifFileHandler(source)

    assert handler.read_document(tags=["_atom_site.Occupancy", "_atom_site.id"]) == [
        (
            "first",
            [
                (
                    True,
                    ["_atom_site.id", "_atom_site.occupancy"],
                    ["one", "'.'", "two", ".", "three", "?"],
                ),
            ],
        ),
        ("second", []),
    ]
    assert handler.read_document(tags=[]) == [("first", []), ("second", [])]
    assert handler.read_document(tags=["_missing.tag"]) == [
        ("first", []),
        ("second", []),
    ]


def test_unrequested_cif_loop_must_have_complete_rows(tmp_path):
    source = tmp_path / "input.cif"
    source.write_text("data_first\n_entry.id first\nloop_\n_a\n_b\n1\n")
    with pytest.raises(ValueError, match="Incomplete CIF loop rows"):
        CifFileHandler(source).read_document(tags=["_entry.id"])


@pytest.mark.parametrize(
    ("system", "filename", "n_atoms"),
    [
        ("chicken villin HP35", "1vii.bcif.gz", 596),
        ("TcTIM", "1tcd.bcif.gz", 3983),
    ],
)
def test_repacking_real_cif_preserves_document_and_molecular_data(
    tmp_path, system, filename, n_atoms
):
    original = msm.systems[system][filename]
    source = tmp_path / "provider.cif"
    container = msm.convert(original, to_form="mmcif.PdbxContainers.DataContainer")
    with source.open("w") as stream:
        PdbxWriter(stream).write([container])

    output = tmp_path / "repacked.cif.gz"
    document = CifFileHandler(source).read_document()
    CifFileHandler(output).write_document(document)
    assert CifFileHandler(output).read_document() == document

    (native_container,) = CifFileHandler(source).read_native_containers()
    (provider,) = CifFileHandler(source).read_containers()
    assert native_container.getObjNameList() == provider.getObjNameList()
    for name in provider.getObjNameList():
        left, right = native_container.getObj(name), provider.getObj(name)
        assert left.getAttributeList() == right.getAttributeList()
        assert left.data == right.data, name
    expected = msm.convert(original, to_form="molsysmt.MolSys")
    observed = msm.convert(output, to_form="molsysmt.MolSys")
    assert msm.get(observed, n_atoms=True) == n_atoms
    assert msm.get(observed, element="atom", atom_id=True) == msm.get(
        expected, element="atom", atom_id=True
    )
    for attribute in ("coordinates", "occupancy", "b_factor"):
        reference = msm.get(expected, **{attribute: True})
        result = msm.get(observed, **{attribute: True})
        np.testing.assert_array_equal(
            msm.pyunitwizard.get_value(result), msm.pyunitwizard.get_value(reference)
        )


def test_native_text_tables_keep_category_order_and_mixed_case_fields(tmp_path):
    path = tmp_path / "test.cif"
    path.write_text(
        "data_first\n_entry.id 'A sample'\n"
        "loop_\n_other.a\n_other.b\n. '?'\n"
        "_ENTRY.extra 2\ndata_last\n_entry.id second\n"
    )
    handler = CifFileHandler(path)
    first, last = handler.read_native_containers()
    assert first.getObjNameList() == ["entry", "other"]
    assert first.getObj("entry").getAttributeList() == ["id", "extra"]
    assert first.getObj("entry").data == [["A sample", "2"]]
    assert last.getObj("entry").data == [["second"]]
    assert handler.read_document()[0][1][1][2] == [".", "'?'"]
    first, last = handler.read_native_containers(tags=["_other.B"])
    assert first.getObj("other").data == [["?"]]
    assert last.getObjNameList() == []


def test_general_cif_document_can_contain_non_pdbx_items(tmp_path):
    from molsysmt._private.smonitor import FormatError

    path = tmp_path / "generic.cif"
    path.write_text("data_values\n_general_tag a\n")
    handler = CifFileHandler(path)
    assert handler.read_document() == [("values", [(False, ["_general_tag"], ["a"])])]
    with pytest.raises(FormatError, match="category"):
        handler.read_native_containers()
