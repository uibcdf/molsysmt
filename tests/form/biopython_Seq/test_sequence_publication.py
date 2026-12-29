"""Protect the user's previous FASTA or PIR document on every failed write."""

import re

import pytest

import molsysmt as msm
from molsysmt._private.smonitor import NotCompatibleConversionError

pytest.importorskip("Bio")
from Bio import SeqIO
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord


@pytest.mark.parametrize("fmt", ["fasta", "pir"])
@pytest.mark.parametrize(
    "source",
    [
        Seq(None, length=3),
        Seq({1: "G"}, length=3),
        SeqRecord(None, id="absent"),
        SeqRecord(Seq(None, length=3), id="undefined"),
        SeqRecord(Seq({1: "AA"}, length=4), id="partial"),
    ],
)
def test_unavailable_letters_are_rejected_before_publication(tmp_path, source, fmt):
    target = tmp_path / ("previous." + fmt)
    before = b"preserve these bytes\r\n"
    target.write_bytes(before)
    preview = msm.get_conversion_report(source, to_form=target)
    assert preview.outcome == "rejected"
    assert [(i.attribute, i.kind) for i in preview.issues] == [
        ("group_name", "invalid_input")
    ]
    for options in ({}, {"strict": True}, {"return_report": True}):
        with pytest.raises(NotCompatibleConversionError):
            msm.convert(source, to_form=target, **options)
        assert target.read_bytes() == before
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(source, to_form=tmp_path / ("new." + fmt))
    assert list(tmp_path.iterdir()) == [target]


@pytest.mark.parametrize("fmt", ["fasta", "pir"])
@pytest.mark.parametrize("record", [False, True])
def test_provider_failure_never_publishes_a_header(tmp_path, monkeypatch, fmt, record):
    target = tmp_path / ("previous." + fmt)
    target.write_bytes(b"original")
    source = Seq("aG")
    if record:
        source = SeqRecord(source, id="a")

    def fail_after_header(records, handle, file_format):
        assert file_format == fmt
        handle.write(">staged\n")
        raise OSError("injected write failure")

    monkeypatch.setattr(SeqIO, "write", fail_after_header)
    with pytest.raises(OSError, match="injected write failure"):
        msm.convert(source, to_form=target)
    assert target.read_bytes() == b"original"
    assert list(tmp_path.iterdir()) == [target]


@pytest.mark.parametrize("fmt", ["fasta", "pir"])
def test_defined_positions_and_empty_exports_can_replace_an_existing_file(
    tmp_path, fmt
):
    target = tmp_path / ("record." + fmt)
    source = Seq({1: "aG"}, length=4)
    target.write_bytes(b"old contents")
    order = [2, 1, 2]
    preview = msm.get_conversion_report(source, to_form=target, selection=order)
    assert preview.outcome != "rejected"
    _, actual = msm.convert(source, selection=order, to_form=target, return_report=True)
    assert actual == preview
    assert str(SeqIO.read(target, fmt).seq) == "GaG"
    assert str(msm.convert(target, to_form="biopython.Seq")) == "GaG"
    msm.convert(Seq(""), to_form=target)
    assert len(SeqIO.read(target, fmt).seq) == 0


@pytest.mark.parametrize(
    "source,reason",
    [
        (SeqRecord(None, id="private_record"), "missing_sequence"),
        (Seq({0: "PRIVATE"}, length=9), "undefined_sequence"),
    ],
)
def test_recorda_reopens_the_reason_without_payload(tmp_path, source, reason):
    recorda = pytest.importorskip("recorda")
    path = tmp_path / "receipt.jsonl"
    target = tmp_path / "unchanged.fasta"
    policy = recorda.CapturePolicy(profiles=["molecular_conversion"], outputs=True)
    with recorda.session("sequence_rejection", path=path, capture_policy=policy):
        with pytest.raises(NotCompatibleConversionError) as error:
            msm.convert(source, to_form=target, return_recorda=True)
    oid = re.search(r"operation_id=([0-9a-f-]+)", str(error.value.__notes__))[1]
    reopened = recorda.inspect_operation(path, oid)
    assert reopened.status == "failed"
    assert reopened.operations[0]["outputs"] == {
        "rejection": dict(
            source=msm.get_form(source),
            target="file:fasta",
            reason=reason,
            scope="topology",
            fields=["group_name"],
        )
    }
    assert not target.exists()
    assert "private_record" not in str(reopened) and "PRIVATE" not in str(reopened)
