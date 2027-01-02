"""Qualify the private BinaryCIF document path against independent data."""

import gzip
import struct

import msgpack
import numpy as np
import pytest

import molsysmt as msm
from molsysmt.native.bcif_file_handler import BinaryCifFileHandler


def test_first_provider_read_preserves_import_precedence():
    import subprocess
    import sys

    code = """
import sys
import molsysmt as msm
from molsysmt import _rust
path = msm.systems["T4 lysozyme L99A"]["181l.bcif.gz"]
before = list(sys.path)
for options in ({}, {"cif_block_index": 0}):
    result = msm.convert(path, to_form="molsysmt.Structures", **options)
    assert result.n_atoms == 1441
    assert sys.path == before
assert msm._rust is _rust
"""
    subprocess.run([sys.executable, "-B", "-c", code], check=True, timeout=60)


def _single(payload, rows, *, mask=None):
    column = dict(name="c", data=payload, mask=mask)
    category = dict(name="_demo", rowCount=rows, columns=[column])
    block = dict(header="TEST", categories=[category])
    return msgpack.packb(dict(version="0.3.0", encoder="test", dataBlocks=[block]))


def _data(raw, code, *stages):
    return dict(data=raw, encoding=[*stages, dict(kind="ByteArray", type=code)])


def test_masks_and_unknown_categories_survive_plain_and_gzip_round_trip(tmp_path):
    document = [
        (
            "alpha",
            [
                (
                    "_extra",
                    5,
                    [
                        ("text", [".", "?", None, "", "β🌊"], bytes([0, 0, 2, 1, 0])),
                        ("unsigned", [0, 1, 2**32 - 1, 2, 3], None),
                        ("signed", [-(2**31), -1, 1, 0, 2**31 - 1], None),
                        (
                            "real",
                            [-0.0, 2.25, 1.5, 3.75, 1e-18],
                            bytes([0, 1, 0, 2, 0]),
                        ),
                    ],
                )
            ],
        ),
        ("beta", [("_entry", 1, [("id", ["second"], None)])]),
    ]
    plain, compressed, repeat = [
        tmp_path / name for name in ("a.bcif", "a.bcif.gz", "b.bcif.gz")
    ]
    for path in (plain, compressed, repeat):
        handler = BinaryCifFileHandler(path)
        handler.write_document(document)
        assert handler.read_document() == document
        assert handler.read_document(tags=["_EXTRA.TeXT", "_absent.column"]) == [
            ("alpha", [("_extra", 5, [document[0][1][0][2][0]])]),
            ("beta", []),
        ]
        assert handler.read_document(tags=[]) == [("alpha", []), ("beta", [])]
    assert gzip.decompress(compressed.read_bytes()) == plain.read_bytes()
    assert repeat.read_bytes() == compressed.read_bytes()
    # Independent MessagePack check for the two UTF-16 units of the last character.
    column = msgpack.unpackb(plain.read_bytes())["dataBlocks"][0]["categories"][0][
        "columns"
    ][0]
    table = column["data"]["encoding"][0]
    assert struct.unpack("<5i", table["offsets"]) == (0, 1, 2, 2, 5)


def test_write_failure_never_publishes_or_overwrites(tmp_path):
    path = tmp_path / "out.bcif"
    handler = BinaryCifFileHandler(path)
    for column in [
        ("id", [1], bytes([3])),
        ("id", [1, 2], None),
        ("id", [None], None),
        ("id", [2**32], None),
    ]:
        with pytest.raises(ValueError, match="BinaryCIF"):
            handler.write_document([("A", [("_sample", 1, [column])])])
        assert not list(tmp_path.iterdir())
    path.write_bytes(b"original")
    with pytest.raises(FileExistsError):
        handler.write_document([("A", [("_sample", 1, [("v", [1], None)])])])
    assert path.read_bytes() == b"original"


@pytest.mark.parametrize(
    "code,fmt,values",
    [
        (1, "b", [-128, 0, 127]),
        (2, "h", [-32768, 0, 32767]),
        (3, "i", [-(2**31), 0, 2**31 - 1]),
        (4, "B", [0, 1, 255]),
        (5, "H", [0, 1, 65535]),
        (6, "I", [0, 1, 2**32 - 1]),
        (32, "f", [-0.25, 0.0, 2.5]),
        (33, "d", [1e-20, 0.0, 1e20]),
    ],
)
def test_little_endian_numeric_columns(code, fmt, values):
    from molsysmt._rust import _parse_bcif

    payload = _data(struct.pack("<3" + fmt, *values), code)
    parsed = _parse_bcif(_single(payload, 3))
    assert parsed == [("TEST", [("_demo", 3, [("c", values, None)])])]


@pytest.mark.parametrize(
    "payload, expected",
    [
        (
            _data(
                bytes([127, 3, 128, 254, 0]),
                1,
                dict(kind="IntegerPacking", srcSize=3, byteCount=1, isUnsigned=False),
            ),
            [130, -130, 0],
        ),
        (
            _data(
                bytes([255, 255, 1, 3]),
                4,
                dict(kind="IntegerPacking", srcSize=2, byteCount=1, isUnsigned=True),
            ),
            [511, 3],
        ),
        (
            _data(
                bytes([0, 1, 2, 3]),
                4,
                dict(kind="Delta", origin=7, srcType=3),
                dict(kind="RunLength", srcSize=4, srcType=3),
            ),
            [7, 9, 11, 13],
        ),
        (
            _data(
                bytes([255, 0, 1]), 1, dict(kind="FixedPoint", factor=10, srcType=33)
            ),
            [-0.1, 0.0, 0.1],
        ),
        (
            _data(
                bytes([0, 1, 2]),
                4,
                dict(
                    kind="IntervalQuantization", min=-1, max=1, numSteps=3, srcType=32
                ),
            ),
            [-1.0, 0.0, 1.0],
        ),
    ],
)
def test_independent_encoding_pipelines(payload, expected):
    from molsysmt._rust import _parse_bcif

    parsed = _parse_bcif(_single(payload, len(expected)))
    assert parsed == [("TEST", [("_demo", len(expected), [("c", expected, None)])])]


@pytest.mark.parametrize(
    "blob",
    [
        b"",
        b"\x81",
        _single(_data(b"x", 4), 1).replace(b"0.3.0", b"0.3.x"),
        _single(_data(b"x", 4), 1).replace(b"0.3.0", b"0.4.0"),
        _single(_data(b"x", 4), 1) + b"\x00",
        _single(_data(b"\x00", 33), 1),
        _single(_data(b"\x00", 4), 2),
        _single(_data(b"\x00", 4), 1, mask=_data(b"\x03", 4)),
        _single(_data(b"\x00", 4), 1, mask=_data(b"", 4)),
        _single(_data(b"\x00", 4, dict(kind="FixedPoint", factor=0, srcType=33)), 1),
        _single(
            _data(
                b"\xff",
                4,
                dict(kind="IntegerPacking", srcSize=1, byteCount=1, isUnsigned=True),
            ),
            1,
        ),
        _single(
            _data(b"\x03\x05", 4, dict(kind="RunLength", srcType=3, srcSize=2**32)), 1
        ),
        _single(_data(b"\x02", 4, dict(kind="Delta", origin=2**63 - 1, srcType=3)), 1),
        _single(_data(b"\x01", 4, dict(kind="Foreign")), 1),
        _single(
            dict(
                data=b"\x00",
                encoding=[
                    dict(
                        kind="StringArray",
                        stringData="🌊",
                        offsets=b"\x00\x01",
                        offsetEncoding=[dict(kind="ByteArray", type=4)],
                        dataEncoding=[dict(kind="ByteArray", type=4)],
                    )
                ],
            ),
            1,
        ),
    ],
    ids=lambda blob: "malformed",
)
def test_invalid_envelopes_indices_sizes_and_masks_are_refused(blob):
    from molsysmt._rust import _parse_bcif

    with pytest.raises(ValueError, match="BinaryCIF"):
        _parse_bcif(blob)


def test_mask_is_optional_but_cannot_be_declared_twice():
    from molsysmt._rust import _parse_bcif

    source = _single(_data(b"x", 4), 1)
    # Use raw MessagePack map headers to retain duplicate keys on the wire.
    header = b"\x83\xa4name\xa1c"
    absent = source.replace(header, b"\x82" + header[1:]).replace(b"\xa4mask\xc0", b"")
    assert _parse_bcif(absent) == _parse_bcif(source)
    repeated = source.replace(header, b"\x84" + header[1:] + b"\xa4mask\xc0")
    with pytest.raises(ValueError, match="duplicate mask"):
        _parse_bcif(repeated)


@pytest.mark.parametrize(
    "system,filename",
    [
        ("chicken villin HP35", "1vii.bcif.gz"),
        ("TcTIM", "1tcd.bcif.gz"),
    ],
)
def test_all_category_values_and_molecular_projection_across_readers(
    tmp_path, system, filename
):
    handler = BinaryCifFileHandler(msm.systems[system][filename])
    (expected,) = handler.read_containers()
    document = handler.read_document()
    dest = BinaryCifFileHandler(tmp_path / filename)
    dest.write_document(document)
    assert dest.read_document() == document
    (actual,) = handler.read_native_containers()
    (restored,) = dest.read_containers()
    for block in (actual, restored):
        assert block.getName() == expected.getName()
        assert block.getObjNameList() == expected.getObjNameList()
        for name in expected.getObjNameList():
            observed, reference = block.getObj(name), expected.getObj(name)
            assert observed.getAttributeList() == reference.getAttributeList()
            assert observed.data == reference.data, name
    reference = msm.convert(expected)
    observed = msm.convert(actual)
    assert msm.get(observed, element="atom", atom_id=True) == msm.get(
        reference, element="atom", atom_id=True
    )
    for attribute in ("coordinates", "occupancy", "b_factor"):
        left = msm.get(observed, **{attribute: True})
        right = msm.get(reference, **{attribute: True})
        np.testing.assert_array_equal(
            msm.pyunitwizard.get_value(left), msm.pyunitwizard.get_value(right)
        )


def test_repetitive_label_projection_has_independent_rows_and_source_masks(tmp_path):
    path = tmp_path / "labels.bcif"
    handler = BinaryCifFileHandler(path)
    size = 4100
    values = ["long-label"] * (size - 1) + ["other"]
    mask = [0] * (size - 2) + [2, 0]
    handler.write_document([("b", [("_label", size, [("x", values, mask)])])])
    (block,) = handler.read_document()
    table = handler.container_from_block(block).getObj("label")
    (pooled,) = handler.read_native_containers()
    rows = pooled.getObj("label").data
    assert rows == table.data
    assert rows[-2:] == [["?"], ["other"]]
    assert rows[0][0] is rows[2000][0]
    rows[0][0] = "changed"
    assert rows[1][0] == "long-label"
    assert handler.read_document() == [block]
