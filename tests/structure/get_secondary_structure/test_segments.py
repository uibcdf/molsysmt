"""Project one full, chemically supported DSSP run per selected occurrence."""

import json

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, NotSupportedFormError
from tests.chemical_states.test_get_peptide_termini import (
    _atom,
    _peptide,
    _reorder_groups,
)

segments = msm.structure.get_secondary_structure_segments


@pytest.fixture(autouse=True)
def mdtraj():
    return pytest.importorskip("mdtraj")


def test_181l_segments_require_a_supported_path_for_the_same_labels():
    files = msm.systems["T4 lysozyme L99A"]
    for filename, options in [
        ("181l.h5msm", {}),
        ("181l.pdb", {"get_missing_bonds": False}),
    ]:
        molsys = msm.convert(files[filename], structure_indices=[0], **options)
        before = molsys.copy()
        report = segments(molsys, selection=[9, 4, 9], chemical_state="structure")
        assert json.loads(json.dumps(report, allow_nan=False)) == report
        assert report["structure_index"] == report["chemical_state_index"] == 0
        rows = report["selection"]
        assert [r["group_index"] for r in rows] == [9, 4, 9]
        assert [r["assignment"] for r in rows] == ["H"] * 3
        assert all(r["chain_index"] == 0 for r in rows)
        assert molsys.chemical_states._inventory_equals(before.chemical_states)
        np.testing.assert_equal(
            msm.pyunitwizard.get_value(molsys.structures.coordinates),
            msm.pyunitwizard.get_value(before.structures.coordinates),
        )
        if filename.endswith(".pdb"):
            assert report["status"] == "unassessed"
            assert report["segments"] == []
            assert all(
                r["segment_index"] is None
                and r["status"] == "unassessed_path"
                and r["reason"]
                for r in rows
            )
            continue
        assert report["status"] == "evaluated"
        assert [r["segment_index"] for r in rows] == [0, 0, 0]
        (run,) = report["segments"]
        assert run["group_indices"] == list(range(2, 11))
        assert run["molecule_indices"] == [run["molecule_index"]] * 9
        assert run["chain_index"] == run["molecule_index"] == 0
        assert run["complete"] and run["assignment"] == "H"
        for side, index in [("n", 1), ("c", 11)]:
            assert run[f"{side}_boundary"] == dict(
                kind="class_change", group_index=index, assignment="C"
            )
        run["group_indices"].clear()
        assert segments(molsys, selection=4)["segments"][0]["group_indices"] == list(
            range(2, 11)
        )


def _labels(monkeypatch, mdtraj, codes):
    def assign(trajectory, simplified):
        assert trajectory.n_frames == 1 and trajectory.n_residues == len(codes)
        assert simplified
        return np.asarray([codes])

    monkeypatch.setattr(mdtraj, "compute_dssp", assign)


def test_na_breaks_even_equal_runs_and_does_not_mean_coil(monkeypatch, mdtraj):
    _labels(monkeypatch, mdtraj, ["C", "NA", "C"])
    result = segments(_peptide(), selection=[2, 1, 0])
    assert result["status"] == "partial"
    assert [r["segment_index"] for r in result["selection"]] == [1, None, 0]
    assert result["selection"][1]["status"] == "missing_assignment"
    left, right = result["segments"]
    assert not left["complete"] and not right["complete"]
    assert left["n_boundary"]["kind"] == right["c_boundary"]["kind"] == "terminus"
    assert (
        left["c_boundary"]
        == right["n_boundary"]
        == dict(kind="missing_assignment", group_index=1, assignment="NA")
    )
    assert segments(_peptide(), selection=[2])["status"] == "partial"


def test_peptide_order_controls_extent_and_caps_keep_inventory_membership():
    reordered = _reorder_groups(_peptide(), [2, 0, 1])
    (run,) = segments(reordered, selection="group_index==2")["segments"]
    assert run["group_indices"] == [1, 2, 0]
    assert run["n_boundary"]["kind"] == run["c_boundary"]["kind"] == "terminus"
    capped = msm.build.build_peptide("AceAlaValProNme", engine="MolSysMT")
    out = segments(capped)
    assert out["status"] == "partial"
    for cap in (out["selection"][0], out["selection"][-1]):
        assert cap["status"] == "unsupported_group" and cap["chain_index"] == 0
    (run,) = out["segments"]
    assert run["group_indices"] == [1, 2, 3]
    assert run["n_boundary"]["kind"] == run["c_boundary"]["kind"] == "capped_terminus"


def test_copy_boundaries_survive_matching_labels_and_partial_paths(monkeypatch, mdtraj):
    molsys = msm.merge([_peptide(), _peptide()], keep_ids=False)
    _labels(monkeypatch, mdtraj, ["E"] * 6)
    first = segments(molsys, selection=[5, 1, 4])
    assert [r["segment_index"] for r in first["selection"]] == [1, 0, 1]
    assert [r["group_indices"] for r in first["segments"]] == [[0, 1, 2], [3, 4, 5]]
    assert [r["molecule_index"] for r in first["segments"]] == [0, 1]
    molsys.chemical_states.add_bonds([[_atom(molsys, 0, "C"), _atom(molsys, 2, "N")]])
    second = segments(molsys, selection=[1, 3])
    assert second["status"] == "partial"
    assert second["selection"][0]["status"] == "unassessed_path"
    assert second["segments"][0]["group_indices"] == [3, 4, 5]


def test_associated_cycle_has_no_artificial_terminus_and_does_not_change_reference():
    molsys = _peptide()
    states = molsys.chemical_states
    pairs = states.get_bonds()[["atom1_index", "atom2_index"]].to_numpy(dtype=int)
    other = states.append_state()
    states.add_bonds(pairs, chemical_state=other)
    states.add_bonds(
        [[_atom(molsys, 2, "C"), _atom(molsys, 0, "N")]], chemical_state=other
    )
    msm.set(molsys, structure_chemical_state_index=[other])
    reference = states.reference_chemical_state_index
    for state in ("structure", other):
        report = segments(molsys, chemical_state=state)
        assert report["chemical_state_index"] == other and report["segments"] == []
        assert [r["reason"] for r in report["selection"]] == ["cyclic_path"] * 3
        assert states.reference_chemical_state_index == reference
    assert segments(molsys)["status"] == "evaluated"


@pytest.mark.parametrize(
    "key,value",
    [
        ("selection", None),
        ("selection", -1),
        ("selection", [3]),
        ("selection", [1.5]),
        ("structure_indices", None),
        ("structure_indices", []),
        ("structure_indices", [0, 0]),
        ("structure_indices", [1]),
        ("structure_indices", [True]),
    ],
)
def test_invalid_axes(key, value):
    with pytest.raises(ArgumentError):
        segments(_peptide(), **{key: value})


def test_one_structure_required_and_identity_survives_capture(tmp_path):
    recorda = pytest.importorskip("recorda")
    molsys = msm.convert(
        msm.systems["T4 lysozyme L99A"]["181l.h5msm"], structure_indices=[0, 0]
    )
    with pytest.raises(ArgumentError):
        segments(molsys)
    msm.set(
        molsys,
        selection=[1],
        structure_indices=[0],
        coordinates=msm.pyunitwizard.quantity(np.full((1, 1, 3), np.nan), "nm"),
    )
    with pytest.raises(msm.StructuralInconsistencyError, match="structure index 0"):
        segments(molsys, structure_indices=0)
    with recorda.session("segments", path=tmp_path / "segments"):
        report, view = segments(
            molsys, selection=[3, 1, 3], structure_indices=1, return_recorda=True
        )
    assert report["structure_index"] == 1
    record = recorda.inspect_operation(view.journal_path, view.operation_id).operations[
        0
    ]["outputs"]
    assert record["segment_axis"]["structure_indices"] == [1]
    assert record["segment_axis"]["group_indices"] == [3, 1, 3]
    evidence = record["secondary_structure_segments"]
    assert evidence["n_segments"] == len(report["segments"]) > 0
    assert evidence["selection_counts"] == {"assigned": 3}
    assert evidence["chemical_state_index"] == report["chemical_state_index"]
    assert evidence["method"] == report["method"]


def test_group_indices_alone_cannot_supply_missing_chain_membership():
    molsys = msm.convert(
        msm.systems["pentalanine"]["traj_pentalanine.h5msm"], structure_indices=[0]
    )
    with pytest.raises(msm.StructuralInconsistencyError, match="chain_index"):
        segments(molsys, selection=[3, 1, 3])


def test_empty_selection_and_unsupported_sources():
    molsys = _peptide()
    empty = segments(molsys, selection=[])
    assert empty["status"] == "empty" and empty["selection"] == empty["segments"] == []
    with pytest.raises(NotSupportedFormError):
        segments(molsys.topology)
    molsys.structures = None
    with pytest.raises(msm.StructuralInconsistencyError):
        segments(molsys)
