"""Exercise offline prediction transport using synthetic source files only."""

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    ArgumentError,
    FormatError,
    StructuralInconsistencyError,
)
from molsysmt.build._prediction_archive import archive_outputs

CIF_HEADER = """data_fixture
_entity.id 1
_entity.type polymer
_entity.pdbx_description 'test'
_entity_poly.entity_id 1
_entity_poly.type 'polypeptide(L)'
loop_
_entity_poly_seq.entity_id
_entity_poly_seq.num
_entity_poly_seq.mon_id
1 1 ALA
1 2 ALA
1 3 GLY
loop_
_chem_comp.id
_chem_comp.type
ALA 'L-peptide linking'
GLY 'peptide linking'
loop_
_atom_site.group_PDB
_atom_site.id
_atom_site.type_symbol
_atom_site.label_atom_id
_atom_site.label_alt_id
_atom_site.label_comp_id
_atom_site.label_asym_id
_atom_site.label_entity_id
_atom_site.label_seq_id
_atom_site.pdbx_PDB_ins_code
_atom_site.Cartn_x
_atom_site.Cartn_y
_atom_site.Cartn_z
_atom_site.occupancy
_atom_site.B_iso_or_equiv
_atom_site.auth_seq_id
_atom_site.auth_asym_id
_atom_site.pdbx_PDB_model_num
"""


def model_cif(offset=0):
    lines = [CIF_HEADER]
    index = 0
    for pos, (name, score) in enumerate(
        zip(("ALA", "ALA", "GLY"), (80, 70, 90), strict=True), 1
    ):
        atoms = ("N", "CA", "C", "O") + (("CB",) if name == "ALA" else ())
        for atom in atoms:
            index += 1
            lines.append(
                f"ATOM {100 + index} {atom[0]} {atom} . {name} A 1 {pos} ? {index + offset}.25 {pos}.5 3.0 1.0 {score}.0 {pos + 40} X 1\n"
            )
    return "".join(lines) + "#\n"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def seal(path, data):
    """Model a new, internally consistent receipt for a malformed archive."""
    data.pop("evidence_sha256")
    data["evidence_sha256"] = sha(
        json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    )
    path.write_text(json.dumps(data))


def populate(source, rank=1, offset=0):
    stem = f"demo_model_{rank}"
    (source / f"{stem}.cif").write_text(model_cif(offset))
    np.savez_compressed(source / f"plddt_{stem}.npz", plddt=[0.8, 0.7, 0.9])
    np.savez_compressed(source / f"pae_{stem}.npz", pae=np.arange(9.0).reshape(3, 3))
    (source / f"confidence_{stem}.json").write_text('{"ptm":0.83}')


def pack(tmp_path, sequence=b"AAG", count=2):
    return archive_outputs(
        tmp_path / "source",
        tmp_path / "archive",
        sequence_bytes=sequence,
        record_id="demo",
        n_candidates=count,
    )


@pytest.fixture()
def source(tmp_path):
    folder = tmp_path / "source"
    folder.mkdir()
    populate(folder)
    return folder


@pytest.fixture()
def manifest(tmp_path, source):
    return pack(tmp_path)


def test_moving_reordering_and_addressing_by_output_index(tmp_path, source):
    populate(source, 2, 100)
    original = ">synthetic α\naa\nG\n".encode()
    path = pack(tmp_path, original, 3)
    data = json.loads(path.read_text())
    ids = [r["candidate_id"] for r in data["candidates"]]
    assert len(set(ids)) == 3
    assert data["input_sha256"] == sha(original)
    assert data["input_format"] == "FASTA" and data["case_normalized"]
    assert data["sequence_sha256"] == sha(b"AAG")
    data["candidates"].reverse()
    path.write_text(json.dumps(data))
    moved = path.parent.rename(tmp_path / "moved") / path.name
    shutil.rmtree(source)
    pin = sha(moved.read_bytes())
    result = msm.build.load_structure_prediction(
        moved, manifest_sha256=pin, return_report=True
    )
    assert result["manifest_sha256"] == pin
    assert result["report"] == data
    rows = result["report"]["candidates"]
    assert [r["candidate_id"] for r in rows] == ids[::-1]
    assert [r["source_rank"] for r in rows] == [2, 1, None]
    assert [r["output_index"] for r in rows] == [1, 0, None]
    assert rows[2]["status"] == "missing" and rows[2]["requested_rank"] == 0
    for row in rows[:2]:
        idx = row["output_index"]
        assert row["position_to_group_index"] == row["token_to_position"] == [0, 1, 2]
        assert row["position_to_chain_index"] == [0, 0, 0]
        assert row["label_seq_id"] == ["1", "2", "3"]
        assert row["group_id"] == ["41", "42", "43"]
        assert (row["chain_id"], row["auth_asym_id"]) == ("A", "X")
        molsys = result["candidates"][idx]
        assert msm.convert(molsys, to_form="string:amino_acids_1") == "AAG"
        assert molsys.topology.atoms["atom_id"].tolist() == list(
            map(str, range(101, 115))
        )
        assert molsys.structures.b_factor is None
        assert row["n_deposited_bonds"] == msm.get(molsys, n_bonds=True) == 0
        xyz = msm.pyunitwizard.get_value(molsys.structures.coordinates, to_unit="nm")
        assert xyz.shape == (1, 14, 3)
        np.testing.assert_allclose(xyz[0, 0], [0.125 + 10 * idx, 0.15, 0.3])
        confidence = result["confidence"][idx]
        assert confidence["ptm"] == 0.83
        np.testing.assert_array_equal(confidence["plddt"], [0.8, 0.7, 0.9])
        pae = msm.pyunitwizard.get_value(confidence["pae"], to_unit="nm")
        np.testing.assert_allclose(pae, np.arange(9.0).reshape(3, 3) / 10)


def test_compatible_candidates_share_one_native_structure_axis(tmp_path, source):
    """Probe the native representation with the current reader and scalar columns."""
    populate(source, 2, 100)
    (source / "confidence_demo_model_2.json").write_text('{"ptm":0.51}')
    path = pack(tmp_path, count=3)
    data = json.loads(path.read_text())
    data["candidates"].reverse()
    path.write_text(json.dumps(data))
    result = msm.build.load_structure_prediction(path, return_report=True)
    rows = result["report"]["candidates"]
    assert rows[-1]["status"] == "missing" and rows[-1]["output_index"] is None
    for row in rows:
        index = row["output_index"]
        if index is None:
            continue
        structures = result["candidates"][index].structures
        structures.set_column("candidate_id", [row["candidate_id"]])
        structures.set_column(
            "ptm",
            [result["confidence"][index]["ptm"]],
            source={"manifest_sha256": result["manifest_sha256"]},
            depends_on_geometry=True,
        )

    first, second = result["candidates"]
    reordered = msm.permute_atoms(second, [1, 0, *range(2, 14)])
    with pytest.raises(StructuralInconsistencyError, match="ordered inventory"):
        msm.append_structures(first, reordered, attribute_policy="strict")
    molsys = msm.append_structures(first, second, attribute_policy="strict")
    assert msm.get(molsys, n_structures=True) == 2
    destination = str(tmp_path / "ensemble.h5msm")
    msm.convert(molsys, to_form=destination)
    restored = msm.convert(
        destination, to_form="molsysmt.MolSys", structure_indices=[1, 0, 1]
    )
    columns = restored.structures
    assert columns.get_column("candidate_id")["values"].tolist() == [
        rows[i]["candidate_id"] for i in (0, 1, 0)
    ]
    scores = columns.get_column("ptm")
    assert scores["source"]["manifest_sha256"] == result["manifest_sha256"]
    assert scores["values"].tolist() == [0.51, 0.83, 0.51]
    assert scores["current"].tolist() == [True, True, True]
    xyz = msm.pyunitwizard.get_value(msm.get(restored, coordinates=True), to_unit="nm")
    np.testing.assert_allclose(xyz[:, 0, 0], [10.125, 0.125, 10.125])

    subset = msm.extract(restored, selection="group_index in [0, 2]")
    assert subset.structures.get_column("ptm")["current"].tolist() == [False] * 3
    coordinates = msm.get(restored, structure_indices=[2], coordinates=True)
    msm.set(restored, structure_indices=[2], coordinates=1.05 * coordinates)
    assert columns.get_column("ptm")["current"].tolist() == [True, True, False]
    assert columns.get_column("candidate_id")["current"].tolist() == [True] * 3


def test_ordinary_return_without_optional_files(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "demo_model_0.cif").write_text(model_cif())
    path = pack(tmp_path, count=1)
    result = msm.build.load_structure_prediction(str(path))
    assert "report" not in result
    assert result["confidence"] == [dict(plddt=None, pae=None, ptm=None)]
    assert json.loads(path.read_text())["candidates"][0]["unavailable_confidence"] == [
        "plddt",
        "ptm",
        "pae",
    ]


@pytest.mark.parametrize(
    "sequence", [b">a\nAAG\n>b\nAAG", b"AA-G", b">empty", b"AXG", b"AAG*"]
)
def test_reject_ambiguous_targets_before_creating_archive(tmp_path, source, sequence):
    with pytest.raises(ValueError, match="expected_one_standard_protein"):
        pack(tmp_path, sequence)
    assert not (tmp_path / "archive").exists()


def test_preserve_diagnostics_with_no_valid_output(tmp_path, source):
    path = pack(tmp_path, b"AGA")
    data = json.loads(path.read_text())
    data["candidates"][0].update(status="failed", reasons=["worker_timeout"])
    seal(path, data)
    result = msm.build.load_structure_prediction(path, return_report=True)
    assert result["candidates"] == result["confidence"] == []
    failed, invalid = result["report"]["candidates"]
    assert failed["status"] == "failed" and failed["reasons"] == ["worker_timeout"]
    assert invalid["status"] == "invalid" and invalid["reasons"] == [
        "sequence_mismatch"
    ]
    assert invalid["output_index"] is None and invalid["source_rank"] == 1
    with pytest.raises(FormatError, match="No valid prediction"):
        msm.build.load_structure_prediction(path)


@pytest.mark.parametrize(
    ("original", "replacement", "reason"),
    [
        (" A 1 2 ?", " A 1 1 ?", "ambiguous_atom_site"),
        ("ATOM 102 ", "ATOM 101 ", "invalid_atom_ids"),
        ("ATOM 102 C CA .", "ATOM 102 C CA B", "ambiguous_atom_site"),
        (" 1.25 ", " nan ", "nonfinite_coordinates"),
        (" 80.0 ", " 88.0 ", "inconsistent_site_plddt"),
        (" 42 X ", " 41 X ", "incomplete_or_reordered_positions"),
        (" 42 X ", " 42 Y ", "expected_one_chain_and_model"),
        ("1 2 ALA", "1 1 ALA", "invalid_polymer_axis"),
        ("CB", None, "incomplete_heavy_atom_inventory"),
    ],
)
def test_malformed_cif_cannot_shift_a_valid_neighbour(
    tmp_path, source, original, replacement, reason
):
    populate(source, 0)
    text = model_cif()
    corrupt = (
        text.replace(original, replacement)
        if replacement
        else "".join(line for line in text.splitlines(True) if original not in line)
    )
    (source / "demo_model_0.cif").write_text(corrupt)
    result = msm.build.load_structure_prediction(pack(tmp_path), return_report=True)
    invalid, valid = result["report"]["candidates"]
    assert invalid["status"] == "invalid" and invalid["reasons"] == [reason]
    assert valid["output_index"] == 0 and valid["source_rank"] == 1
    assert len(result["candidates"]) == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("plddt", [0.8, 0.7]),
        ("plddt", [80, 70, 90]),
        ("plddt", [0.8, 0.7, np.nan]),
        ("pae", np.ones((3, 2))),
        ("pae", -np.ones((3, 3))),
        ("pae", np.full((3, 3), np.inf)),
        ("ptm", True),
        ("ptm", 1.1),
    ],
)
def test_invalid_confidence_is_not_silently_omitted(tmp_path, source, field, value):
    if field == "ptm":
        (source / "confidence_demo_model_1.json").write_text(json.dumps({"ptm": value}))
    else:
        np.savez(source / f"{field}_demo_model_1.npz", **{field: value})
    result = msm.build.load_structure_prediction(pack(tmp_path), return_report=True)
    assert result["report"]["candidates"][1]["reasons"] == [f"invalid_{field}"]
    assert result["confidence"] == []


@pytest.mark.parametrize("artifact", ["pae", "mmcif", "plddt", "confidence", "h5msm"])
def test_any_changed_artifact_fails_even_in_report_mode(manifest, artifact):
    ref = json.loads(manifest.read_text())["candidates"][1]["artifacts"][artifact]
    (manifest.parent / ref["path"]).write_bytes(b"other")
    with pytest.raises(FormatError, match="changed_or_missing_" + artifact):
        msm.build.load_structure_prediction(manifest, return_report=True)


@pytest.mark.parametrize(
    ("key", "value", "reason"),
    [
        ("requested_rank", 0, "candidate_id_or_rank"),
        ("candidate_id", "replaced", "candidate_id_or_rank"),
        ("source_rank", 0, "invalid_source_rank"),
        ("output_index", 1, "invalid_output_indices"),
        ("output_index", False, "invalid_output"),
        ("position_to_group_index", [1, 0, 2], "inconsistent_candidate_mapping"),
        ("token_to_position", [0, 2, 1], "inconsistent_candidate_mapping"),
        ("group_id", ["41", "43", "42"], "inconsistent_candidate_mapping"),
    ],
)
def test_validate_even_internally_resealed_rows(manifest, key, value, reason):
    data = json.loads(manifest.read_text())
    data["candidates"][1][key] = value
    seal(manifest, data)
    with pytest.raises(FormatError, match=reason):
        msm.build.load_structure_prediction(manifest)


def test_swapped_native_output_with_matching_digest(tmp_path, source):
    populate(source, 0, 100)
    path = pack(tmp_path)
    data = json.loads(path.read_text())
    first, second = (row["artifacts"]["h5msm"] for row in data["candidates"])
    shutil.copyfile(path.parent / first["path"], path.parent / second["path"])
    second["sha256"] = first["sha256"]
    seal(path, data)
    with pytest.raises(FormatError, match="h5msm_coordinate_mismatch"):
        msm.build.load_structure_prediction(path)


def test_external_pin_and_internal_integrity_are_distinct(manifest):
    pin = sha(manifest.read_bytes())
    manifest.write_bytes(manifest.read_bytes() + b"\n")
    with pytest.raises(FormatError, match="manifest_sha256_mismatch"):
        msm.build.load_structure_prediction(manifest, manifest_sha256=pin)
    assert msm.build.load_structure_prediction(manifest)["candidates"]
    data = json.loads(manifest.read_text())
    data["provenance"] = {"seed": 1234}
    manifest.write_text(json.dumps(data))
    with pytest.raises(FormatError, match="changed_prediction_evidence"):
        msm.build.load_structure_prediction(manifest)


def test_no_path_escape_or_remote_input(manifest, tmp_path):
    with pytest.raises(ArgumentError):
        msm.build.load_structure_prediction("https://example.invalid/manifest.json")
    with pytest.raises(ArgumentError):
        msm.build.load_structure_prediction(manifest, manifest_sha256="x")
    data = json.loads(manifest.read_text())
    ref = data["candidates"][1]["artifacts"]["pae"]
    local = manifest.parent / ref["path"]
    local.symlink_to(local.rename(tmp_path / "external"))
    with pytest.raises(FormatError, match="changed_or_missing_pae"):
        msm.build.load_structure_prediction(manifest)
    ref["path"] = "../external"
    seal(manifest, data)
    with pytest.raises(FormatError, match="unexpected_artifact_path"):
        msm.build.load_structure_prediction(manifest)


def test_duplicate_json_fields_rejected(manifest):
    manifest.write_text('{"schema":"x","schema":"y"}')
    with pytest.raises(FormatError, match="duplicate_json_field"):
        msm.build.load_structure_prediction(manifest)


def test_recorda_read_receipt_is_bounded_and_reopens(manifest, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("Recorda with the operation API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    result, view = msm.build.load_structure_prediction(
        manifest,
        manifest_sha256=sha(manifest.read_bytes()),
        return_report=True,
        return_recorda=True,
    )
    facts = view.operations[0]["outputs"]["structure_prediction"]
    assert facts["mode"] == "offline_read" and facts["externally_pinned"]
    assert facts["manifest_sha256"] == result["manifest_sha256"]
    assert facts["counts"] == {"valid": 1, "missing": 1}
    assert facts["reasons"] == {"missing_mmcif": 1}
    assert "AAG" not in json.dumps(facts)
    assert "pae" not in facts and "coordinates" not in facts
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view


def test_staging_cli_and_fresh_process_without_runtime_or_network(source, tmp_path):
    sequence = tmp_path / "target.fasta"
    sequence.write_text(">private\naag\n")
    details = {
        "engine_version": "synthetic",
        "weights_sha256": "3" * 64,
        "seed": 10,
        "requested_parameters": {"example": 1},
        "effective_parameters": {"example": 2},
    }
    provenance = tmp_path / "provenance.json"
    provenance.write_text(json.dumps(details))
    tool = (
        Path(__file__).resolve().parents[2]
        / "devtools/scripts/archive_structure_prediction.py"
    )
    dest = tmp_path / "offline"
    subprocess.run(
        [
            sys.executable,
            str(tool),
            str(sequence),
            str(source),
            str(dest),
            "--record-id",
            "demo",
            "--n-candidates",
            "2",
            "--provenance",
            str(provenance),
        ],
        check=True,
        timeout=90,
    )
    shutil.rmtree(source)
    sequence.unlink()
    provenance.unlink()
    script = """
import sys
attempts=[]
class Block:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'torch','boltz'}:
            attempts.append(fullname)
            raise ImportError(fullname)

def audit(event, args):
    if event in {'socket.connect','socket.getaddrinfo'}:
        attempts.append(event)
        raise RuntimeError(event)

sys.addaudithook(audit)
sys.meta_path.insert(0,Block())
import molsysmt as msm
result=msm.build.load_structure_prediction(sys.argv[1],return_report=True)
assert result['report']['provenance']['seed']==10
assert result['report']['provenance']['effective_parameters']=={'example':2}
assert len(result['candidates'])==1
assert not attempts, attempts
"""
    subprocess.run(
        [sys.executable, "-c", script, str(dest / "manifest.json")],
        check=True,
        timeout=90,
    )


@pytest.mark.parametrize(
    "name", ["demo_model_01.cif", "demo_model_2.cif", "pae_demo_model_2.npz"]
)
def test_ambiguous_or_unrequested_rank_is_not_lost(source, tmp_path, name):
    (source / name).write_text("unexpected extra artifact")
    with pytest.raises(ValueError, match="unexpected_provider_rank"):
        pack(tmp_path)
    assert not (tmp_path / "archive").exists()


@pytest.mark.parametrize(
    "key", ["confidence_demo_model_1.json", "pae_demo_model_1.npz"]
)
def test_damaged_original_retained_as_invalid_slot(source, tmp_path, key):
    (source / key).write_bytes(b"damaged")
    path = pack(tmp_path)
    result = msm.build.load_structure_prediction(path, return_report=True)
    assert result["report"]["candidates"][1]["status"] == "invalid"
    assert (path.parent / key).read_bytes() == b"damaged"


@pytest.mark.parametrize("field", ["chemical_state", "occupancy"])
def test_resealed_native_observations_are_compared_to_the_source(manifest, field):
    data = json.loads(manifest.read_text())
    ref = data["candidates"][1]["artifacts"]["h5msm"]
    path = manifest.parent / ref["path"]
    molsys = msm.convert(str(path), to_form="molsysmt.MolSys")
    if field == "chemical_state":
        msm.set(molsys, element="atom", selection=[0], formal_charge=[1])
    else:
        molsys.structures.occupancy[0, 0] = 0.25
    replacement = manifest.parent / "changed.h5msm"
    msm.convert(molsys, to_form=str(replacement))
    replacement.replace(path)
    ref["sha256"] = sha(path.read_bytes())
    seal(manifest, data)
    with pytest.raises(FormatError, match=f"h5msm_{field}_mismatch"):
        msm.build.load_structure_prediction(manifest)


def test_malformed_cif_cannot_mask_neighbour(source, tmp_path):
    (source / "demo_model_0.cif").write_text("data_incomplete\n_entity.id 1\n")
    result = msm.build.load_structure_prediction(pack(tmp_path), return_report=True)
    invalid, valid = result["report"]["candidates"]
    assert (
        invalid["reasons"] == ["missing_entity_poly"]
        and invalid["output_index"] is None
    )
    assert valid["output_index"] == 0
