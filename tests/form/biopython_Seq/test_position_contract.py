"""Receive group queries, snapshots and explicit edit limits on sequence forms."""

import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    ArgumentError,
    NotImplementedMethodError,
    NotWithThisFormError,
)

pytest.importorskip("Bio")
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord


@pytest.fixture(params=["seq", "record"])
def sequence(request):
    def make(value):
        return value if request.param == "seq" else SeqRecord(value, id="source")

    return make


def test_letters_and_positions_share_the_selected_snapshot(sequence):
    source = sequence(Seq("aGXg"))
    assert set(msm.get_attributes(source)) == {"n_groups", "group_index", "group_name"}
    assert msm.select(source, 'group_name in ["g","a"]', element="group") == [0, 3]
    assert msm.get(
        source, element="group", selection='group_name == "G"', group_index=True
    ) == [1]
    cursor = msm.Iterator(
        source,
        element="group",
        selection=[3, 1, 2, 1, 0],
        start=1,
        chunk=3,
        group_index=True,
        group_name=True,
        output_type="dictionary",
    )
    if isinstance(source, SeqRecord):
        source.seq = Seq("ZZZZ")
    rows = list(cursor)
    assert rows == [
        {"group_index": [1, 2, 1], "group_name": ["G", "X", "G"]},
        {"group_index": [0], "group_name": ["a"]},
    ]
    assert rows[0] is not rows[1]


def test_empty_defined_and_undefined_positions(sequence):
    empty = sequence(Seq(""))
    assert list(msm.Iterator(empty, element="group", group_name=True)) == []
    assert msm.select(empty, 'group_name == "G"', element="group") == []
    for source in (sequence(Seq(None, length=4)), sequence(Seq({1: "GA"}, length=4))):
        assert msm.get(source, n_groups=True) == 4
        assert msm.get(source, element="group", group_name=True) is None
        assert list(
            msm.Iterator(
                source,
                element="group",
                selection="group_index >= 1",
                step=2,
                chunk=2,
                group_index=True,
            )
        ) == [[1, 3]]
        with pytest.raises(NotWithThisFormError):
            msm.Iterator(source, element="group", group_name=True)
        with pytest.raises(NotWithThisFormError):
            msm.select(source, 'group_name=="G"', element="group")


def test_missing_record_has_no_group_axis():
    source = SeqRecord(None, id="no-letters")
    assert msm.get(source, n_groups=True) is None
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(source, element="group", group_index=True)
    with pytest.raises(NotWithThisFormError):
        msm.select(source, "group_index > 1", element="group")


def test_coordinate_and_edit_refusals_leave_original_intact(sequence):
    source = sequence(Seq("aGXg"))
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(source, element="group", coordinates=True)
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(source, element="group", group_index=True, structure_indices=[0])
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(source, element="atom", atom_index=True)
    with pytest.raises(NotWithThisFormError):
        msm.set(source, element="group", selection=[1], group_name=["P"])
    assert msm.get(source, element="group", group_name=True) == list("aGXg")


def test_extraction_keeps_the_authoritative_axis(sequence):
    source = sequence(Seq("aGXg"))
    if isinstance(source, SeqRecord):
        with pytest.raises(NotImplementedMethodError):
            msm.extract(source, element="group", selection=[2])
        return
    assert str(msm.extract(source, element="group", selection='group_name=="g"')) == "g"
    assert str(msm.extract(source, selection=[2, 3, 2])) == "XgX"
    assert (
        str(
            msm.convert(
                source, selection='group_name=="a"', to_form="biopython.SeqRecord"
            ).seq
        )
        == "a"
    )


@pytest.mark.parametrize("target", ["biopython.Seq", "biopython.SeqRecord"])
def test_undefined_positions_are_never_filled(target):
    source = Seq({1: "Gx"}, length=4)
    result = msm.convert(source, to_form=target, selection=[3, 2, 1, 2, 0, 1])
    output = getattr(result, "seq", result)
    assert len(output) == 6
    assert output.defined_ranges == ((1, 4), (5, 6))
    assert str(output[1:4]) == "xGx" and output[5] == "G"
    assert source.defined_ranges == ((1, 3),)
    assert msm.extract(Seq(None, length=3), selection=[]).defined
    assert len(msm.extract(Seq(None, length=3), selection=[1, 1])) == 2


@pytest.mark.parametrize("positions", [[-1], [True], [1.5], [4]])
def test_adapter_rejects_invalid_positions(positions):
    from molsysmt.form.biopython_Seq.to_biopython_Seq import to_biopython_Seq

    with pytest.raises(ArgumentError):
        to_biopython_Seq(Seq("abc"), group_indices=positions)
