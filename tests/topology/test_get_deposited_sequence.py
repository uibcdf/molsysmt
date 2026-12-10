"""Read declared sequences independently of observed coordinate groups."""

import gzip
import json
from pathlib import Path

import pytest

import molsysmt as msm


def test_tctim_declares_both_chains_including_unobserved_serine(tmp_path):
    compressed = Path(msm.systems["TcTIM"]["1tcd.bcif.gz"])
    binary = tmp_path / "1tcd.bcif"
    binary.write_bytes(gzip.decompress(compressed.read_bytes()))
    container = msm.convert(binary, to_form="mmcif.PdbxContainers.DataContainer")
    report = msm.topology.get_deposited_sequence(container)
    assert report == msm.topology.get_deposited_sequence(compressed)
    assert report == msm.topology.get_deposited_sequence(binary)
    assert report == json.loads(json.dumps(report))
    assert report["schema"] == "molsysmt.deposited_sequence@1"
    assert report["status"] == "available"
    chains = report["chains"]
    assert {key: len(rows) for key, rows in chains.items()} == {"A": 249, "B": 249}
    assert chains["A"][0] == {
        "reference_index": 0,
        "label_sequence_id": "1",
        "name": "SER",
        "pdb_sequence_id": "3",
        "author_sequence_id": None,
        "insertion_code": None,
        "numbering_status": "partial",
    }
    assert chains["B"][0] == {
        **chains["A"][0],
        "author_sequence_id": "3",
        "numbering_status": "available",
    }
    assert [r["reference_index"] for r in chains["A"]] == list(range(249))
    assert [r["name"] for r in chains["A"]] == [r["name"] for r in chains["B"]]
    assert chains["B"][-1]["name"] == "LYS"


def test_pdb_seqres_supplies_order_even_for_trimmed_lines(tmp_path):
    pdb = """SEQRES   1 A    3  SER LYS GLY
ATOM      1  CA  LYS A   4       1.000   0.000   0.000  1.00  0.00           C
END
"""
    path = tmp_path / "short.pdb"
    path.write_text(pdb)
    compressed = tmp_path / "short.pdb.gz"
    compressed.write_bytes(gzip.compress(pdb.encode()))
    handler = msm.convert(path, to_form="molsysmt.PDBFileHandler")
    try:
        for source in (handler, path, compressed, pdb):
            rows = msm.topology.get_deposited_sequence(source)["chains"]["A"]
            assert [r["name"] for r in rows] == ["SER", "LYS", "GLY"]
            assert all(r["numbering_status"] == "unavailable" for r in rows)
            assert all(
                r["author_sequence_id"] is r["pdb_sequence_id"] is None for r in rows
            )
        assert not handler.file.closed
    finally:
        handler.close()
    for source in (
        pdb.split("\n", 1)[1],
        msm.convert("AG", to_form="molsysmt.Topology"),
    ):
        report = msm.topology.get_deposited_sequence(source)
        assert (report["status"], report["chains"]) == ("unavailable", {})


@pytest.mark.parametrize("compressed", [False, True])
def test_cif_distinguishes_missing_conflicting_and_identical_labels(
    tmp_path, compressed
):
    cif = """data_construct
loop_
_entity_poly_seq.entity_id
_entity_poly_seq.num
_entity_poly_seq.mon_id
1 4 THR
1 4 SER
1 2 ASN
1 1 GLY
1 3 LYS
loop_
_struct_asym.id
_struct_asym.entity_id
X 1
loop_
_pdbx_poly_seq_scheme.asym_id
_pdbx_poly_seq_scheme.seq_id
_pdbx_poly_seq_scheme.mon_id
_pdbx_poly_seq_scheme.pdb_seq_num
_pdbx_poly_seq_scheme.auth_seq_num
_pdbx_poly_seq_scheme.pdb_ins_code
X 1 GLY 3 -4 A
X 1 GLY 3 -4 A
X 3 LYS 6 16 .
X 3 LYS 6 17 .
"""
    path = tmp_path / ("example.cif.gz" if compressed else "example.cif")
    path.write_bytes(gzip.compress(cif.encode()) if compressed else cif.encode())
    rows = msm.topology.get_deposited_sequence(path)["chains"]["X"]
    assert [r["name"] for r in rows] == ["GLY", "ASN", "LYS", None]
    assert rows[3]["alternative_names"] == ["SER", "THR"]
    assert [r["numbering_status"] for r in rows] == [
        "available",
        "unavailable",
        "ambiguous",
        "unavailable",
    ]
    assert (rows[0]["author_sequence_id"], rows[0]["insertion_code"]) == ("-4", "A")
    assert rows[2]["pdb_sequence_id"] is rows[2]["author_sequence_id"] is None


def test_gap_audit_marks_microheterogeneous_reference_unevaluated():
    source = msm.convert(
        msm.systems["TcTIM"]["1tcd.bcif.gz"],
        to_form="mmcif.PdbxContainers.DataContainer",
    )
    sequence = source.getObj("entity_poly_seq")
    sequence.append(["1", 1, "THR", "y"])
    missing, report = msm.build.get_missing_residues(source, return_report=True)
    assert missing == {}
    chains = report["chains"][:2]
    assert all(chain["reason"] == "ambiguous_reference" for chain in chains)
    assert all(chain["n_reference_residues"] == 249 for chain in chains)
    from molsysmt._private.smonitor import UserMolSysMTWarning

    with pytest.warns(UserMolSysMTWarning, match="alternative deposited monomers"):
        assert msm.build.get_missing_residues(source, selection='chain_id=="A"') == {}


def test_accession_reads_one_document_and_releases_its_temporary_file(monkeypatch):
    from importlib import import_module

    downloader = import_module("molsysmt.form.string_pdb_id.to_file_bcif_gz")
    bundled = Path(msm.systems["TcTIM"]["1tcd.bcif.gz"])
    paths = []

    def local_download(item, *, output_filename, skip_digestion):
        assert item == "pdb_id:1TCD"
        path = Path(output_filename)
        paths.append(path)
        path.write_bytes(bundled.read_bytes())
        return str(path)

    monkeypatch.setattr(downloader, "to_file_bcif_gz", local_download)
    assert msm.topology.get_deposited_sequence(
        "pdb_id:1TCD"
    ) == msm.topology.get_deposited_sequence(bundled)
    assert len(paths) == 1 and not paths[0].exists()
