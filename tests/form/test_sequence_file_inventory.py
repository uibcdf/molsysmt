"""Compare source and native inventories without identifying records by label."""

from importlib import import_module
from inspect import signature
from io import BytesIO

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    ArgumentError,
    FormatError,
    NotCompatibleConversionError,
    NotImplementedMethodError,
    NotWithThisFormError,
)

pytest.importorskip("Bio")

DATA = {
    "fasta": ">dup first\nAC\n>empty\n>dup second\nGQE\n",
    "pir": ">P1;dup\nfirst\nAC*\n>XX;empty\nempty\n*\n>F1;dup\nsecond\nGQE*\n",
}
EXPECTED = {
    "fasta": (["A", "B", "C"], ["dup first", "empty", "dup second"]),
    "pir": (["dup", "empty", "dup"], ["first", "empty", "second"]),
}
AXES = ("group", "molecule", "chain", "entity")
FIELDS = {
    f"{axis}_{key}" for axis in AXES for key in ("index", "id", "name", "type")
} | {"n_groups", "n_chains", "n_molecules", "n_entities", "n_amino_acids"}


@pytest.fixture(params=DATA)
def source(tmp_path, request):
    path = tmp_path / f"input.{request.param}"
    path.write_text(DATA[request.param])
    return path


def test_record_occurrences_and_empty_membership(source, tmp_path):
    fmt = source.suffix[1:]
    chain_ids, descriptions = EXPECTED[fmt]
    assert set(msm.get_attributes(source)) == FIELDS
    assert msm.get(
        source, n_molecules=True, n_chains=True, n_entities=True, n_groups=True
    ) == [3, 3, 3, 5]
    assert msm.get(source, element="chain", chain_id=True) == chain_ids
    assert msm.get(source, element="entity", entity_id=True) == ["dup", "empty", "dup"]
    assert msm.get(source, element="entity", entity_name=True) == descriptions
    assert msm.select(source, element="group", selection='entity_id=="dup"') == [
        0,
        1,
        2,
        3,
        4,
    ]
    assert msm.select(source, element="group", selection="chain_index==2") == [2, 3, 4]
    for level in AXES[1:]:
        assert msm.get(
            source, element=level, selection=[2, 1, 0, 2], group_index=True
        ) == [
            [2, 3, 4],
            [],
            [0, 1],
            [2, 3, 4],
        ]
    for options in ({}, {"from_naming_scheme": "sequence"}):
        assert msm.convert(source, to_form="string:amino_acids_1", **options) == [
            "AC",
            "",
            "GQE",
        ]
    system = msm.convert(source, to_form="molsysmt.MolSys")
    assert system.topology.chain_groups == ((0, 1), (), (2, 3, 4))
    assert system.topology.chains.chain_id.tolist() == chain_ids
    assert system.topology.entities.entity_id.tolist() == ["0", "1", "2"]
    assert system.topology.entities.entity_name.tolist() == descriptions
    assert system.topology.molecules.molecule_name.tolist() == ["dup", "empty", "dup"]
    assert system.topology.groups.molecule_index.tolist() == [0, 0, 2, 2, 2]
    assert system.topology.n_atoms == system.structures.n_structures == 0
    assert system.chemical_states is None
    filename = msm.convert(system, to_form=str(tmp_path / "records.h5msm"))
    restored = msm.convert(filename, to_form="molsysmt.MolSys")
    assert restored.topology.chain_groups == system.topology.chain_groups
    for field in ("groups", "chains", "molecules", "entities"):
        assert getattr(restored.topology, field).equals(getattr(system.topology, field))


def test_every_getter_matches_native_membership_and_source_labels(source):
    from molsysmt._private.query_readers import reader_scope
    from molsysmt.form.molsysmt_Topology import get_topological_attributes as native

    fmt = source.suffix[1:]
    expected = msm.convert(str(source), to_form="molsysmt.Topology")
    expected.entities.loc[:, "entity_id"] = ["dup", "empty", "dup"]
    expected.entities.loc[:, "entity_type"] = "protein"
    expected.chains.loc[:, "chain_type"] = "protein"
    adapter = import_module("molsysmt.form.file_" + fmt)
    names = {f"get_{field}_from_{axis}" for field in FIELDS for axis in AXES}
    names.update(
        f"get_{field}_from_system" for field in FIELDS if field.startswith("n_")
    )
    assert set(adapter.get_topological_attributes.__all__) == names
    with reader_scope({str(source): {}}):
        for name in sorted(names):
            function = getattr(adapter, name)
            reference = getattr(native, name)
            assert signature(function) == signature(reference)
            element = name.split("_from_")[1]
            indices = [4, 0, 2, 4] if element == "group" else [2, 1, 0, 2]
            kwargs = {} if element == "system" else {"indices": indices}
            np.testing.assert_equal(
                function(str(source), **kwargs),
                reference(expected, **kwargs),
                err_msg=name,
            )
            if element != "system":
                assert function(str(source), indices=None) is None, name
                assert function(str(source), indices=[]) == [], name


@pytest.mark.parametrize("level", AXES)
def test_iterator_uses_one_snapshot_in_selected_order(source, level, monkeypatch):
    from Bio import SeqIO

    parsed = []
    parse = SeqIO.parse

    def count(*args, **kwargs):
        parsed.append(args[1])
        return parse(*args, **kwargs)

    monkeypatch.setattr(SeqIO, "parse", count)
    positions = [4, 1, 2, 4] if level == "group" else [2, 1, 0, 2]
    cursor = msm.Iterator(
        str(source),
        element=level,
        selection=positions,
        start=1,
        chunk=2,
        group_index=True,
        entity_id=True,
        output_type="dictionary",
    )
    source.write_text("")
    rows = list(cursor)
    assert parsed == [source.suffix[1:]]
    assert [row["group_index"] for row in rows] == (
        [[1, 2], [4]] if level == "group" else [[[], [0, 1]], [[2, 3, 4]]]
    )
    if level == "group":
        assert [row["entity_id"] for row in rows] == [["dup", "dup"], ["dup"]]
    assert msm.get(source, n_groups=True) == 0
    assert len(parsed) == 2


@pytest.mark.parametrize("element", ["atom", "bond", "component"])
def test_sequence_records_do_not_supply_chemical_or_atom_rows(source, element):
    from molsysmt.attribute import attributes

    for field in sorted(FIELDS):
        if element in attributes[field]["get_from"]:
            with pytest.raises(NotWithThisFormError):
                msm.get(source, element=element, **{field: True})
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(source, element=element, group_name=True)
    assert msm.get(source, element="system", n_groups=True) == 5


def test_low_level_inventory_and_absent_coordinates(source):
    adapter = import_module("molsysmt.form.file_" + source.suffix[1:])
    assert list(
        adapter.TopologyIterator(
            str(source), indices=[3, 1, 0], step=2, group_name=True
        )
    ) == [["GLN"], ["ALA"]]
    for kwargs in ({"coordinates": True}, {"group_name": True, "coordinates": True}):
        with pytest.raises(NotWithThisFormError):
            list(msm.Iterator(source, element="group", **kwargs))
    assert msm.get(source, coordinates=True) is None
    assert not msm.has_attribute(source, "atom_id")
    assert not msm.has_attribute(source, "coordinates")


def test_no_in_place_edit_and_no_implicit_subset(source):
    before = source.read_bytes()
    with pytest.raises(NotWithThisFormError):
        msm.set(source, element="group", selection=[0], group_name=["VAL"])
    for target in ("molsysmt.Topology", "molsysmt.MolSys"):
        for options in (
            {"selection": [1]},
            {"group_indices": [1]},
            {"atom_indices": [1]},
        ):
            with pytest.raises(NotImplementedMethodError):
                msm.convert(source, to_form=target, **options)
        with pytest.raises(NotWithThisFormError):
            msm.convert(source, to_form=target, structure_indices=[0])
    owner = msm.convert(source, to_form="molsysmt.Topology")
    msm.set(owner, element="group", selection=[0], group_name=["VAL"])
    assert owner.groups.group_name.tolist()[0] == "VAL"
    assert msm.get(source, element="group", selection=[0], group_name=True) == ["ALA"]
    assert source.read_bytes() == before


def test_empty_file_is_distinct_from_empty_record(source):
    source.write_text("")
    assert not msm.has_attribute(source, "chain_index")
    assert msm.has_attribute(source, "chain_index", include_none=True)
    assert msm.get(source, element="chain", group_index=True) == []
    assert list(msm.Iterator(source, element="chain", chain_index=True)) == []
    source.write_text(">x\n" if source.suffix == ".fasta" else ">P1;x\nempty\n*\n")
    assert msm.has_attribute(source, "chain_index")
    assert not msm.has_attribute(source, "group_name")
    assert msm.get(source, n_groups=True, n_chains=True) == [0, 1]
    assert msm.get(source, element="chain", group_index=True) == [[]]
    assert list(msm.Iterator(source, element="group", group_name=True)) == []


def test_matches_one_uniprot_occurrence_offline(source, monkeypatch):
    token = "sp|P12345|TEST"
    header = token + " Synthetic"
    content = f">{header}\nACDE\n"
    source.write_text(
        content if source.suffix == ".fasta" else f">P1;{token}\n{header}\nACDE*\n"
    )
    monkeypatch.setattr(
        "urllib.request.urlopen", lambda *_a, **_k: BytesIO(content.encode())
    )
    entry = msm.convert("uniprot_id:P12345", to_form="molsysmt.Topology")
    local = msm.convert(source, to_form="molsysmt.Topology")
    assert local.groups.equals(entry.groups)
    assert local.molecules.equals(entry.molecules)
    assert local.entities.equals(entry.entities)
    assert local.chain_groups == entry.chain_groups
    for item in (source, "uniprot_id:P12345"):
        assert list(
            msm.Iterator(
                item, element="group", selection=[3, 1, 3], chunk=2, group_name=True
            )
        ) == [["GLU", "CYS"], ["GLU"]]


def test_conversions_share_only_the_decoding(source, monkeypatch):
    from Bio import SeqIO

    parsed = []
    parse = SeqIO.parse

    def count(*args, **kwargs):
        parsed.append(args[1])
        return parse(*args, **kwargs)

    monkeypatch.setattr(SeqIO, "parse", count)
    (system, topology, first, second), _ = msm.convert(
        source,
        to_form=[
            "molsysmt.MolSys",
            "molsysmt.Topology",
            "biopython.SeqRecord",
            "biopython.SeqRecord",
        ],
        return_report=True,
    )
    assert parsed == [source.suffix[1:]]
    first[0].annotations["changed"] = True
    assert "changed" not in second[0].annotations
    topology.groups.loc[0, "group_name"] = "VAL"
    assert system.topology.groups.loc[0, "group_name"] == "ALA"


@pytest.mark.parametrize("target", ["molsysmt.Topology", "molsysmt.MolSys"])
def test_preflight_and_recorda_preserve_the_inventory_scope(source, target, tmp_path):
    recorda = pytest.importorskip("recorda")
    fmt = source.suffix[1:]
    preflight = msm.get_conversion_report(source, to_form=target)
    assert preflight.outcome == ("lossy" if fmt == "pir" else "equivalent")
    assert [issue.attribute for issue in preflight.issues] == (
        ["annotations"] if fmt == "pir" else []
    )
    if fmt == "pir":
        with pytest.raises(NotCompatibleConversionError):
            msm.convert(source, to_form=target, strict=True)
    with recorda.session("sequences", path=tmp_path / "record.jsonl"):
        (_, report), view = msm.convert(
            source, to_form=target, return_recorda=True, return_report=True
        )
    assert report == preflight
    saved = recorda.inspect_operation(view.journal_path, view.operation_id)
    outputs = saved.operations[0]["outputs"]
    assert outputs["sequence_preflight"]["outcome"] == report.outcome
    assert outputs["conversion_path"][-1]["sequence_inventory"] == {
        "format": fmt,
        "reader": "Bio.SeqIO",
        "alphabet": "amino_acids_1",
        "n_records": 3,
        "n_groups": 5,
        "n_empty_records": 1,
        "n_repeated_ids": 1,
        "chain_id_source": "record_id" if fmt == "pir" else "alphabetic",
        "entity_id_source": "record_index",
        "omitted_fields": ["annotations"] if fmt == "pir" else [],
    }


@pytest.mark.parametrize("code", ["D1", "RL"])
def test_explicit_nucleic_acid_cannot_be_read_as_amino_acids(tmp_path, code):
    path = tmp_path / "mixed.pir"
    path.write_text(f">P1;x\nfirst\nAC*\n>{code};x\nsecond\nACG*\n")
    assert msm.get(path, element="chain", chain_type=True) == [
        "protein",
        "dna" if code == "D1" else "rna",
    ]
    assert [str(seq) for seq in msm.convert(path, to_form="biopython.Seq")] == [
        "AC",
        "ACG",
    ]
    assert not msm.has_attribute(path, "group_name")
    for target in ("molsysmt.Topology", "molsysmt.MolSys", "string:amino_acids_1"):
        assert msm.get_conversion_report(path, to_form=target).outcome == "rejected"
        with pytest.raises(ArgumentError):
            msm.convert(path, to_form=target)


@pytest.mark.parametrize(
    "suffix", [">P1;missing\n", ">P1;missing\ndesc\n", ">P1;missing\ndesc\nAC\n"]
)
def test_incomplete_pir_cannot_publish_a_prefix(tmp_path, suffix):
    path = tmp_path / "incomplete.pir"
    path.write_text(">P1;x\nvalid\nAC*\n" + suffix)
    out = tmp_path / "intact.fasta"
    out.write_text("previous content")
    for target in (str(out), "biopython.SeqRecord", "molsysmt.Topology"):
        with pytest.raises(FormatError):
            msm.convert(path, to_form=target)
    assert out.read_text() == "previous content"
    assert (
        msm.get_conversion_report(path, to_form="molsysmt.Topology").outcome
        == "rejected"
    )


@pytest.mark.parametrize("symbol", ["?", "-", "*"])
def test_gaps_and_stops_prevent_group_assignment_even_outside_selection(source, symbol):
    source.write_text(source.read_text().replace("GQE", "G" + symbol + "E"))
    assert (
        msm.get_conversion_report(source, to_form="molsysmt.Topology").outcome
        == "rejected"
    )
    with pytest.raises(ArgumentError):
        msm.convert(source, to_form="molsysmt.Topology")
    with pytest.raises(ArgumentError):
        msm.get(source, element="group", selection=[0], group_name=True)


def test_sparse_query_validates_letters_without_constructing_a_native_system(
    source, monkeypatch
):
    from Bio import SeqIO

    from molsysmt.native import _sequence_topology

    def unexpected(*args, **kwargs):
        raise AssertionError("The flat query constructed a native hierarchy")

    parse = SeqIO.parse
    parsed = []

    def counted(*args, **kwargs):
        parsed.append(args[1])
        return parse(*args, **kwargs)

    monkeypatch.setattr(SeqIO, "parse", counted)
    monkeypatch.setattr(_sequence_topology, "from_group_records", unexpected)
    rows = msm.get(
        source,
        element="group",
        selection=[4, 1, 2, 4],
        group_name=True,
        chain_index=True,
        molecule_id=True,
        entity_id=True,
        output_type="dictionary",
    )
    assert rows == {
        "group_name": ["GLU", "CYS", "GLY", "GLU"],
        "chain_index": [2, 0, 2, 2],
        "molecule_id": ["2", "0", "2", "2"],
        "entity_id": ["dup"] * 4,
    }
    assert parsed == [source.suffix[1:]]


@pytest.mark.parametrize("indices", [[-1], [True], [[0]], [5]])
def test_invalid_file_positions_are_not_projected(source, indices):
    adapter = import_module("molsysmt.form.file_" + source.suffix[1:])
    with pytest.raises(ArgumentError):
        adapter.get_chain_index_from_group(str(source), indices=indices)
