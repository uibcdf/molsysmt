"""Exercising the native CIF document codec through local files."""

import gzip

import numpy as np
import pytest
from mmcif.io.PdbxWriter import PdbxWriter

import molsysmt as msm
from molsysmt.native.cif_file_handler import CifFileHandler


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
