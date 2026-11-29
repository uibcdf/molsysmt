import gzip
import json

import pytest

import molsysmt as msm
from molsysmt._private.smonitor import NotImplementedMethodError


def test_selected_bcif_gap_anchors_refer_to_the_input_axes(tmp_path):
    compressed = msm.systems["Barnase-Barstar"]["1brs.bcif.gz"]
    uncompressed = tmp_path / "1brs.bcif"
    with gzip.open(compressed, "rb") as source:
        uncompressed.write_bytes(source.read())

    selection = 'chain_id=="E"'
    result = msm.build.get_missing_residues(
        compressed, selection=selection, return_report=True
    )
    assert (
        msm.build.get_missing_residues(
            uncompressed, selection=selection, return_report=True
        )
        == result
    )
    expected, report = result
    assert msm.build.get_missing_residues(compressed, selection=selection) == expected
    assert expected == {(0, 0): ["LYS"], (0, 62): ["GLU", "ASN"]}
    assert report["schema"] == "molsysmt.missing_residue_report@1"
    assert report["reference_source"] == "deposited"
    assert json.loads(json.dumps(report)) == report
    (chain,) = report["chains"]
    assert (chain["chain_index"], chain["source_chain_index"], chain["chain_id"]) == (
        0,
        4,
        "E",
    )
    assert chain["status"] == "evaluated"
    assert chain["selection_covers_source_groups"] is True
    first, internal = chain["gaps"]
    assert first["previous_group"] is None
    assert first["next_group"]["source_group_index"] == 413
    assert internal["previous_group"] == {
        "group_index": 61,
        "source_group_index": 474,
        "group_id": "63",
    }
    assert internal["next_group"] == {
        "group_index": 62,
        "source_group_index": 475,
        "group_id": "66",
    }
    assert [residue["pdb_sequence_id"] for residue in internal["residues"]] == [
        "64",
        "65",
    ]

    # Supply the same reference explicitly on the native system.
    molsys = msm.convert(compressed, to_form="molsysmt.MolSys")
    observed = msm.get(molsys, element="group", selection=selection, group_name=True)
    reference = {"E": ["LYS", *observed[:62], "GLU", "ASN", *observed[62:]]}
    missing, direct = msm.build.get_missing_residues(
        molsys, sequence=reference, selection=selection, return_report=True
    )
    assert missing == expected
    assert direct["reference_source"] == "explicit"
    assert (
        direct["chains"][0]["gaps"][1]["previous_group"] == internal["previous_group"]
    )
    assert direct["chains"][0]["gaps"][1]["residues"][0]["pdb_sequence_id"] is None


def test_file_report_distinguishes_missing_residue_from_complete_chain():
    path = msm.systems["TcTIM"]["1tcd.bcif.gz"]
    missing, report = msm.build.get_missing_residues(path, return_report=True)
    assert missing == {(0, 0): ["SER"]}
    chains = {chain["chain_id"]: chain for chain in report["chains"]}
    (gap,) = chains["A"]["gaps"]
    assert gap["previous_group"] is None
    assert gap["next_group"]["group_id"] == "4"
    assert gap["residues"] == [
        {
            "reference_index": 0,
            "name": "SER",
            "pdb_sequence_id": "3",
            "author_sequence_id": None,
            "insertion_code": None,
        }
    ]
    assert chains["B"]["status"] == "evaluated"
    assert chains["B"]["gaps"] == []


def test_report_preserves_explicit_numbering_from_the_source_scheme():
    path = msm.systems["TcTIM"]["1tcd.bcif.gz"]
    source = msm.convert(path, to_form="mmcif.PdbxContainers.DataContainer")
    scheme = source.getObj("pdbx_poly_seq_scheme")
    fields = {name: index for index, name in enumerate(scheme.getAttributeList())}
    missing_ser = next(
        row
        for row in scheme.data
        if row[fields["asym_id"]] == "A" and str(row[fields["seq_id"]]) == "1"
    )
    missing_ser[fields["auth_seq_num"]] = "-7"
    missing_ser[fields["pdb_ins_code"]] = "B"

    _, report = msm.build.get_missing_residues(
        source, selection='chain_id=="A"', return_report=True
    )
    residue = report["chains"][0]["gaps"][0]["residues"][0]
    assert residue["author_sequence_id"] == "-7"
    assert residue["insertion_code"] == "B"
    assert residue["pdb_sequence_id"] == "3"


def test_report_distinguishes_no_reference_and_terminal_gaps():
    pytest.importorskip("Bio")
    molsys = msm.convert("ACF", to_form="molsysmt.Topology")
    _, report = msm.build.get_missing_residues(molsys, return_report=True)
    assert report["reference_source"] == "unavailable"
    assert report["chains"][0]["status"] == "unevaluated"
    assert report["chains"][0]["reason"] == "missing_reference"
    assert report["chains"][0]["gaps"] == []

    missing, report = msm.build.get_missing_residues(
        molsys, sequence="MACFG", return_report=True
    )
    assert missing == {(0, 0): ["MET"], (0, 3): ["GLY"]}
    first, last = report["chains"][0]["gaps"]
    assert first["previous_group"] is None
    assert first["next_group"]["source_group_index"] == 0
    assert last["previous_group"]["source_group_index"] == 2
    assert last["next_group"] is None


def test_report_marks_a_partial_group_selection_on_the_input_chain():
    pytest.importorskip("Bio")
    molsys = msm.convert("ACF", to_form="molsysmt.Topology")
    missing, report = msm.build.get_missing_residues(
        molsys, selection="group_index in [0, 2]", sequence="ACF", return_report=True
    )
    assert missing == {(0, 1): ["CYS"]}
    (chain,) = report["chains"]
    assert chain["selection_covers_source_groups"] is False
    assert chain["gaps"][0]["next_group"]["source_group_index"] == 2


def test_pdbfixer_report_requires_an_admitted_engine():
    with pytest.raises(NotImplementedMethodError):
        msm.build.get_missing_residues(
            msm.systems["TcTIM"]["1tcd.bcif.gz"], engine="PDBFixer", return_report=True
        )
