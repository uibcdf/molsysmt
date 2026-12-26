"""Read sequence positions, including records without residue identities."""

from importlib import import_module

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, NotWithThisFormError


@pytest.mark.parametrize("kind", ["one", "three", "Seq", "SeqRecord"])
@pytest.mark.parametrize("empty", [False, True])
def test_position_counts_agree_with_source_and_validate_selections(kind, empty):
    letters = "" if empty else "AGX"
    if kind == "one":
        source = "amino_acids_1:" + letters
    elif kind == "three":
        source = "amino_acids_3:" + ("" if empty else "AceGlyNme")
    else:
        sequence = pytest.importorskip("Bio.Seq").Seq(letters)
        source = (
            sequence
            if kind == "Seq"
            else pytest.importorskip("Bio.SeqRecord").SeqRecord(sequence)
        )
    assert "n_groups" in msm.form.get_attributes(
        msm.get_form(source), output_type="list"
    )
    assert msm.has_attribute(source, "n_groups")
    assert msm.get(source, n_groups=True) == len(letters)
    assert msm.get(source, element="group", group_index=True) == list(
        range(len(letters))
    )
    with pytest.raises(ArgumentError, match="group"):
        msm.get(source, element="group", selection=[len(letters)], group_name=True)


def test_undefined_content_and_absent_sequence_have_different_counts():
    Seq = pytest.importorskip("Bio.Seq").Seq
    SeqRecord = pytest.importorskip("Bio.SeqRecord").SeqRecord
    for item in (Seq(None, length=5), Seq({2: "AG"}, length=5)):
        for source in (item, SeqRecord(item)):
            assert msm.has_attribute(source, "n_groups")
            assert not msm.has_attribute(source, "group_name")
            assert msm.get(source, n_groups=True) == 5
    absent = SeqRecord(None)
    assert not msm.has_attribute(absent, "n_groups")
    assert msm.get(absent, n_groups=True) is None


@pytest.mark.parametrize("record", [False, True])
def test_biopython_extract_refuses_nonexistent_structure_axis(record):
    item = pytest.importorskip("Bio.Seq").Seq("AGX")
    if record:
        item = pytest.importorskip("Bio.SeqRecord").SeqRecord(item)
    with pytest.raises(NotWithThisFormError):
        msm.extract(item, structure_indices=[0])


@pytest.mark.parametrize("extension", ["fasta", "fa", "pir"])
def test_multi_record_queries_read_once_and_keep_occurrences(
    tmp_path, monkeypatch, extension
):
    seqio = pytest.importorskip("Bio.SeqIO")
    fmt = "pir" if extension == "pir" else "fasta"
    path = tmp_path / f"records.{extension}"
    original = (
        ">P1;same\nfirst\nAG*\n>P1;same\nsecond\nW*\n"
        if fmt == "pir"
        else ">same first\nAG\n>same second\nW\n"
    )
    replacement = (
        ">P1;new\nreplacement\nKRAY*\n" if fmt == "pir" else ">new replacement\nKRAY\n"
    )
    path.write_text(original, encoding="utf-8")
    reads = []
    parse = seqio.parse

    def count(*args, **kwargs):
        reads.append(args[1])
        return parse(*args, **kwargs)

    monkeypatch.setattr(seqio, "parse", count)
    assert msm.get(
        path, n_groups=True, n_entities=True, n_chains=True, n_amino_acids=True
    ) == [3, 2, 2, 3]
    assert reads == [fmt]
    order = np.array([1, 0, 1])
    chain_ids = ["same"] * 3 if fmt == "pir" else ["B", "A", "B"]
    assert msm.get(
        path,
        element="chain",
        selection=order,
        chain_index=True,
        chain_id=True,
        n_groups=True,
    ) == [[1, 0, 1], chain_ids, [1, 2, 1]]
    assert reads == [fmt] * 2
    with pytest.raises(ArgumentError):
        msm.get(path, element="group", selection=[3], group_name=True)
    assert reads == [fmt] * 3
    path.write_text(replacement, encoding="utf-8")
    assert msm.get(
        molecular_system=str(path),
        element="group",
        selection=[3, 1, 3],
        group_name=True,
        group_index=True,
    ) == [["TYR", "ARG", "TYR"], [3, 1, 3]]
    assert reads == [fmt] * 4
    adapter = import_module("molsysmt.form.file_" + fmt)
    assert adapter.get_group_index_from_group(str(path), indices=order) == [1, 0, 1]
    assert adapter.get_group_name_from_group(str(path), indices=None) is None
    assert (
        adapter.get_group_name_from_group(str(path), indices=np.array([], dtype=int))
        == []
    )
