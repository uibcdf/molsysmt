"""Preserve the prepared atom axis when W sites interrupt physical rows."""

import json
from hashlib import sha256

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, FormatError
from tests.form.file_pdbqt.test_native_contract import ATOMS

W1 = "ATOM      8 WAT  LIG B   7      -1.500   2.000   3.000  1.00  0.00     0.000 W"
W2 = "ATOM     91 WAT  LIG B   7       6.500   7.000   8.000  1.00  0.00     0.000 W"
LIGAND = "\n".join(
    [
        "REMARK H PARENT 3 90",
        "ROOT",
        *ATOMS[:2],
        "ENDROOT",
        "BRANCH 17 45",
        ATOMS[2],
        W1,
        "ENDBRANCH 17 45",
        "BRANCH 3 90",
        ATOMS[3],
        W2,
        "ENDBRANCH 3 90",
        "TORSDOF 2",
        "",
    ]
)
PHYSICAL = LIGAND.replace(W1 + "\n", "").replace(W2 + "\n", "")
PREFIX = "pdbqt_text:"


def _ensemble(second):
    return f"MODEL 008\n{LIGAND}ENDMDL\nMODEL 2\n{second}ENDMDL\n"


def _read(payload, indices="all"):
    return msm.form.string_pdbqt_text.read_hydrated_poses(PREFIX + payload, indices)


def test_interleaved_sites_keep_physical_atom_serials_and_branches(tmp_path):
    path = tmp_path / "prepared.pdbqt"
    raw = LIGAND.replace("\n", "\r\n")
    path.write_bytes(raw.encode())
    result = msm.form.file_pdbqt.read_hydrated_poses(path)
    assert result == _read(raw)
    assert path.read_bytes() == raw.encode()
    text = result["physical_pdbqt_text"]
    assert text == PREFIX + PHYSICAL.replace("\n", "\r\n")
    assert msm.get(text, element="atom", atom_id=True) == ["17", "3", "45", "90"]
    np.testing.assert_array_equal(
        msm.get(text, element="atom", atom_ff_type=True), ["C", "A", "OA", "HD"]
    )
    tree = msm.form.string_pdbqt_text.get_torsion_tree(text)
    np.testing.assert_array_equal(tree["branch_atom_pairs"], [[0, 2], [1, 3]])
    report = result["report"]
    assert json.loads(json.dumps(report, allow_nan=False)) == report
    assert report["source_sha256"] == sha256(raw.encode()).hexdigest()
    assert (
        report["physical_sha256"]
        == sha256(text.removeprefix(PREFIX).encode()).hexdigest()
    )
    assert report["input_row_serials"] == [17, 3, 45, 8, 90, 91]
    assert report["physical_atom_serials"] == [17, 3, 45, 90]
    assert report["physical_atom_index_to_input_row"] == [0, 1, 2, 4]
    assert report["input_row_to_physical_atom_index"] == [0, 1, 2, None, 3, None]
    assert report["poses"][0]["model_id"] is None
    assert report["coordinate_unit"] == "nm"
    sites = report["poses"][0]["sites"]
    assert [s["input_row_index"] for s in sites] == [3, 5]
    assert [s["serial"] for s in sites] == [8, 91]
    assert [s["fragment_index"] for s in sites] == [1, 2]
    assert [s["branch_serials"] for s in sites] == [[17, 45], [3, 90]]
    assert [s["pdbqt_line"] for s in sites] == [W1, W2]
    assert all(s["atom_ff_type"] == "W" for s in sites)
    np.testing.assert_allclose(
        [s["coordinates_nm"] for s in sites], [[-0.15, 0.2, 0.3], [0.65, 0.7, 0.8]]
    )


def test_raw_models_preserve_requested_order_in_both_populations():
    second = LIGAND.replace("-1.500", "-8.000").replace(
        "4.000   5.000   6.000", "9.000   5.000   6.000"
    )
    source = _ensemble(second)
    result = _read(source, [1, 0])
    poses = result["report"]["poses"]
    assert [
        (p["input_structure_index"], p["model_id"], p["output_structure_index"])
        for p in poses
    ] == [(1, "2", 0), (0, "008", 1)]
    np.testing.assert_allclose(
        [p["sites"][0]["coordinates_nm"][0] for p in poses], [-0.8, -0.15]
    )
    xyz = msm.get(result["physical_pdbqt_text"], element="atom", coordinates=True)
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(xyz, to_unit="nm")[:, 3, 0], [0.9, 0.4]
    )
    assert _read(source, 1)["report"]["poses"] == poses[:1]


def test_ordinary_chemical_reader_stays_strict():
    with pytest.raises(FormatError):
        msm.get(PREFIX + LIGAND, element="atom", atom_ff_type=True)
    with pytest.raises(FormatError):
        msm.convert(
            PREFIX + LIGAND, to_form="molsysmt.MolSys", discard_torsion_tree=True
        )


@pytest.mark.parametrize(
    "changed",
    [
        PHYSICAL,
        LIGAND.replace(W1, W1.replace("0.000 W", "      W")),
        LIGAND.replace(W1, W1.replace("0.000 W", "1.000 W")),
        LIGAND.replace(W1, W1.replace("-1.500", "   nan")),
        LIGAND.replace(W2, W2.replace("91 WAT", "90 WAT")),
        LIGAND.replace(W2, W2.replace("91 WAT", "92 WAT")),
        LIGAND.replace(W1, W1.replace("0.000 W", "0.000 Xx")),
        LIGAND.replace("BRANCH 3 90", "BRANCH 8 90"),
        LIGAND.replace("BRANCH 3 90", "BRANCH 3 91"),
        LIGAND.replace("0.225 HD", "0.125 HD"),
        LIGAND.replace("ENDBRANCH 3 90", "ENDBRANCH 3 91"),
    ],
)
def test_rejects_invalid_and_changed_rows_in_unselected_models(changed):
    with pytest.raises(FormatError):
        _read(_ensemble(changed), [0])


@pytest.mark.parametrize("indices", [[], [0, 0], [2], [True], [-1], [0.5]])
def test_rejects_invalid_serialized_axes(indices):
    with pytest.raises((ArgumentError, FormatError)):
        _read(_ensemble(LIGAND), indices)


def test_recorda_binds_projection_without_inline_payload(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    result, receipt = msm.form.string_pdbqt_text.read_hydrated_poses(
        PREFIX + _ensemble(LIGAND), [1], return_recorda=True
    )
    reopened = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    outputs = reopened.operations[0]["outputs"]
    assert outputs["input_structure_indices"] == {"indices": [1]}
    details = outputs["hydrated_pdbqt"]
    assert details["n_physical_atoms"] == 4 and details["n_sites_per_structure"] == 2
    assert details["source_sha256"] == result["report"]["source_sha256"]
    assert details["physical_sha256"] == result["report"]["physical_sha256"]
    assert "H PARENT" not in str(reopened) and "WAT" not in str(reopened)
