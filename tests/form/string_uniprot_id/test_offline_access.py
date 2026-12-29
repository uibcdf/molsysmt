"""Check the exact UniProt response through public and registered entry points."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path

import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    FormatError,
    NotImplementedMethodError,
    NotWithThisFormError,
)

FORM = "string:uniprot_id"
ID = "uniprot_id:P12345"
EDGES = {(FORM, target) for target in (FORM, "file:fasta", "molsysmt.Topology")}
DATA = b">sp|P12345|TEST Synthetic sequence\r\nAC\r\nDE\r\n"


@pytest.fixture
def replay(monkeypatch, tmp_path):
    import tempfile
    import urllib.request

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    calls = []

    def respond(request, **kwargs):
        calls.append(request.full_url)
        assert request.full_url == "https://rest.uniprot.org/uniprotkb/P12345.fasta"
        return BytesIO(DATA)

    monkeypatch.setattr(urllib.request, "urlopen", respond)
    return calls


@pytest.mark.parametrize("source,target", sorted(EDGES))
@pytest.mark.parametrize("direct", [False, True])
def test_replay_record(replay, tmp_path, source, target, direct):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    options = {}
    if target == "file:fasta":
        options["output_filename"] = str(tmp_path / "entry.fasta")
    if direct:
        value = _execute_direct(source, target, ID, **options)
    else:
        value = msm.convert(ID, to_form=target, **options)
    assert msm.get_form(value) == target
    if target == FORM:
        assert not replay
        assert value == ID
        return
    assert len(replay) == 1
    if target == "file:fasta":
        assert Path(value).read_bytes() == DATA
        return
    assert not list(tmp_path.iterdir())
    assert value.n_atoms == 0
    assert value.groups.group_name.tolist() == ["ALA", "CYS", "ASP", "GLU"]
    assert value.chains.chain_name.tolist() == ["sp|P12345|TEST"]
    assert value.entities.entity_name.tolist() == ["sp|P12345|TEST Synthetic sequence"]
    pytest.importorskip("Bio")
    path = tmp_path / "control.fasta"
    path.write_bytes(DATA)
    expected = msm.convert(str(path), to_form=target)
    for field in ("atoms", "groups", "molecules", "chains", "entities"):
        assert getattr(value, field).equals(getattr(expected, field))


def test_identifier_operations_are_local(replay, tmp_path):
    assert msm.get_form("A0A1I7VC25") == FORM
    assert msm.copy(ID) == msm.extract(ID) == ID
    assert "group_name" in msm.get_attributes(ID, include_none=True)
    assert not msm.has_attribute(ID, "coordinates")
    with pytest.raises(NotWithThisFormError):
        msm.set(ID, element="group", selection=[0], group_name=["VAL"])
    for _, target in EDGES:
        for kwargs, error in (
            ({"selection": [0]}, NotImplementedMethodError),
            ({"structure_indices": [0]}, NotWithThisFormError),
        ):
            with pytest.raises(error):
                msm.convert(ID, to_form=target, **kwargs)
    assert not replay
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("element", ["atom", "bond", "component"])
def test_unrepresented_rows_fail_before_retrieving_a_record(element, replay):
    from molsysmt.attribute import attributes

    declared = msm.get_attributes(ID, include_none=True)
    for field in declared:
        if element in attributes[field]["get_from"]:
            with pytest.raises(NotWithThisFormError):
                msm.get(ID, element=element, **{field: True})
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(ID, element=element, group_name=True)
    with pytest.raises(NotWithThisFormError):
        msm.get(ID, element=element, group_index=True, group_name=True)
    assert msm.get(ID, element=element, atom_id=True) is None
    assert not replay


def test_invalid_cursor_does_not_fetch_a_sequence(replay):
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(ID, element="group", group_name=True, structure_indices=[0])
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(ID, element="group", coordinates=True)
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(ID, element="group", group_name=True, coordinates=True)
    assert not replay


@pytest.mark.parametrize("element", ["chain", "molecule", "entity"])
def test_record_cursor_keeps_group_membership_and_original_positions(replay, element):
    cursor = msm.Iterator(
        ID,
        element=element,
        selection=[0, 0],
        chunk=2,
        group_index=True,
        n_groups=True,
        output_type="dictionary",
    )
    assert list(cursor) == [
        {"group_index": [[0, 1, 2, 3], [0, 1, 2, 3]], "n_groups": [4, 4]}
    ]
    assert len(replay) == 1


def test_expression_uses_the_same_record_as_the_output(replay):
    assert list(
        msm.Iterator(
            ID,
            element="group",
            selection='group_name=="CYS"',
            group_index=True,
            group_name=True,
            output_type="dictionary",
        )
    ) == [{"group_index": [1], "group_name": ["CYS"]}]
    assert len(replay) == 1


@pytest.mark.parametrize("direct", [True, False])
def test_group_cursor_owns_one_record_and_preserves_repetitions(replay, direct):
    from molsysmt.form import string_uniprot_id as adapter

    args = {"indices" if direct else "selection": [0, 3, 1, 3]}
    factory = adapter.TopologyIterator if direct else msm.Iterator
    cursor = factory(
        ID,
        element="group",
        start=1,
        chunk=2,
        group_index=True,
        group_name=True,
        output_type="dictionary",
        **args,
    )
    assert len(replay) == 1
    assert list(cursor) == [
        {"group_index": [3, 1], "group_name": ["GLU", "CYS"]},
        {"group_index": [3], "group_name": ["GLU"]},
    ]
    assert len(replay) == 1


def test_queries_and_iteration_on_the_native_record_axis(replay):
    assert msm.get("P12345", n_groups=True, n_chains=True) == [4, 1]
    assert len(replay) == 1
    result = msm.get(
        ID,
        element="group",
        selection=[3, 1, 3],
        group_index=True,
        group_name=True,
        chain_name=True,
        output_type="dictionary",
    )
    assert result["group_index"] == [3, 1, 3]
    assert result["group_name"] == ["GLU", "CYS", "GLU"]
    assert result["chain_name"] == ["sp|P12345|TEST"] * 3
    assert len(replay) == 2
    assert list(
        msm.Iterator(ID, element="group", selection=[3, 1, 0], chunk=2, group_name=True)
    ) == [["GLU", "CYS"], ["ALA"]]
    assert len(replay) == 3
    assert msm.get(ID, coordinates=True) is None


@pytest.mark.parametrize(
    "payload",
    [
        b"<html>error</html>",
        b">P12345\n",
        b">sp|P12346|wrong\nACD\n",
        b">P12345\nACD\n>P12345\nAEC\n",
        b">P12345\n12345\n",
    ],
)
def test_invalid_response_preserves_destination(monkeypatch, tmp_path, payload):
    monkeypatch.setattr("urllib.request.urlopen", lambda *_a, **_k: BytesIO(payload))
    path = tmp_path / "entry.fasta"
    path.write_bytes(b"existing")
    with pytest.raises(FormatError):
        msm.convert(ID, to_form=str(path))
    assert path.read_bytes() == b"existing"
    assert list(tmp_path.iterdir()) == [path]


def test_recorda_reopens_the_identified_source(replay, monkeypatch, tmp_path):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    topology, view = msm.convert(ID, to_form="molsysmt.Topology", return_recorda=True)
    assert topology.n_groups == 4
    saved = recorda.inspect_operation(view.journal_path, view.operation_id)
    assert saved.operations[0]["outputs"]["conversion_path"][-1]["uniprot_entry"] == {
        "accession": "P12345",
        "format": "fasta",
        "sha256": sha256(DATA).hexdigest(),
        "n_positions": 4,
    }


def test_getter_levels_and_values_against_a_local_fasta(replay, tmp_path):
    from inspect import signature

    import numpy as np

    from molsysmt._private.query_readers import reader_scope
    from molsysmt.form import molsysmt_Topology as native
    from molsysmt.form import string_uniprot_id as adapter

    path = tmp_path / "sequence.fasta"
    path.write_bytes(DATA)
    topology = msm.convert(path, to_form="molsysmt.Topology")
    fields = {
        f"{owner}_{field}"
        for owner in ("group", "molecule", "chain", "entity")
        for field in ("id", "index", "name", "type")
    } | {"n_groups", "n_chains", "n_entities", "n_molecules", "n_amino_acids"}
    assert set(msm.get_attributes(ID)) == fields
    assert len(replay) == 1
    assert msm.select(ID, element="group", selection='group_name=="CYS"') == [1]
    assert len(replay) == 2
    names = adapter.get_topological_attributes.__all__
    assert len(names) == 89
    with reader_scope({ID: {}}):
        for name in names:
            function = getattr(adapter, name)
            reference = getattr(native, name)
            assert signature(function) == signature(reference)
            kwargs = (
                {"indices": [0]} if "indices" in signature(function).parameters else {}
            )
            np.testing.assert_equal(
                function(ID, **kwargs), reference(topology, **kwargs), err_msg=name
            )
    assert len(replay) == 3
    with pytest.raises(NotWithThisFormError):
        list(msm.Iterator(ID, coordinates=True))
