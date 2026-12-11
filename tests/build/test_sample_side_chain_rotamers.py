"""Fixed-environment, graph and stereochemistry checks for complete groups."""

import json

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError

sample = msm.build.sample_side_chain_rotamers


def _fixture(sites):
    source = msm.build.build_peptide("AceSerSerNme")
    obstacle = msm.extract(source, selection=[1])
    system = msm.merge([source] + [obstacle] * len(sites))
    xyz = puw.get_value(source.structures.coordinates, to_unit="nm")[0]
    positions = xyz[sites].copy()
    if sites[0] != 8:
        # A fixed carbon beyond each serine oxygen, clear of the beta carbon.
        direction = positions - xyz[[i - 3 for i in sites]]
        positions += (
            0.115 * direction / np.linalg.norm(direction, axis=1, keepdims=True)
        )
    system.structures.set_coordinates(
        indices=list(range(len(xyz), len(xyz) + len(sites))),
        value=puw.quantity(positions[None], "nm"),
    )
    return system


def _xyz(system):
    return puw.get_value(system.structures.coordinates, to_unit="nm")[0]


@pytest.mark.parametrize("sites,groups", [([13], [1]), ([13, 24], [1, 2])])
def test_only_joint_motion_clears_both_obstacles(sites, groups):
    source = _fixture(sites)
    xyz = _xyz(source).copy()
    graph = msm.chemical_states.get_bondgraph(source)
    result = sample(
        source,
        groups,
        move_existing=True,
        max_candidates=20,
        overlap_threshold="1 angstrom",
    )
    report = result["report"]
    json.dumps(report, allow_nan=False)
    assert report["status"] == "improved"
    assert report["baseline"]["n_overlaps"] == len(groups)
    assert report["attempts"] == report["search_size"] == 4 ** len(groups) - 1
    assert report["atom_map"] == list(range(len(xyz)))
    assert report["group_map"] == list(range(len(source.topology.groups)))
    assert report["chain_map"] == list(range(len(source.topology.chains)))
    assert report["candidates"][0]["contacts"]["n_overlaps"] == 0
    assert len(report["candidates"][0]["rotamers"]) == len(groups)
    assert len(result["molecular_systems"]) == report["attempts"]
    for system, evidence in zip(
        result["molecular_systems"], report["candidates"], strict=True
    ):
        assert system is not source
        after = _xyz(system)
        changed = np.flatnonzero(np.any(after != xyz, axis=1)).tolist()
        assert changed == evidence["changed_atom_indices"]
        assert set(changed) <= set(report["mobile_atom_indices"])
        for i in sites:
            if i in changed:
                assert i + 1 in changed  # attached hydroxyl hydrogen
        fixed = set(range(len(xyz))) - {i + k for i in sites for k in (-2, -1, 0, 1)}
        np.testing.assert_array_equal(after[list(fixed)], xyz[list(fixed)])
        assert system.topology.atoms.equals(source.topology.atoms)
        assert system.topology.groups.equals(source.topology.groups)
        assert set(msm.chemical_states.get_bondgraph(system).edges) == set(graph.edges)
        for i, j in graph.edges:
            assert np.linalg.norm(xyz[i] - xyz[j]) == pytest.approx(
                np.linalg.norm(after[i] - after[j]), abs=1e-10
            )
        for ca in [8, 19]:
            neighbors = [ca - 2, ca + 7, ca + 2]
            assert (
                np.linalg.det(xyz[neighbors] - xyz[ca])
                * np.linalg.det(after[neighbors] - after[ca])
                > 0
            )
        if len(evidence["rotamers"]) < len(sites):
            assert evidence["contacts"]["n_overlaps"] > 0
        repeat = msm.structure.get_steric_overlaps(
            system,
            report["baseline"]["selection"],
            "all",
            mobile_selection=report["mobile_atom_indices"],
            exclude_bonded_within=3,
            include_hydrogens=False,
            overlap_threshold=".1 nm",
            max_witnesses=20,
        )
        assert repeat == evidence["contacts"]
    np.testing.assert_array_equal(_xyz(source), xyz)


def test_explicit_motion_budget_and_unchanged_control():
    source = _fixture([13, 24])
    result = sample(source, [1, 2])
    assert result["report"]["status"] == "baseline_only"
    assert result["molecular_systems"] == [] and result["report"]["attempts"] == 0
    options = dict(
        move_existing=True, max_attempts=2, max_candidates=1, overlap_threshold="1 nm"
    )
    bounded = sample(source, [1, 2], **options)
    assert bounded["report"]["status"] == "budget_exhausted"
    assert bounded["report"]["attempts"] == 2
    assert len(bounded["molecular_systems"]) == 1
    assert bounded["report"] == sample(source, [1, 2], **options)["report"]
    unchanged = sample(source, [1], move_existing=True, overlap_threshold="1 nm")[
        "report"
    ]
    assert unchanged["status"] == "no_improvement" and not unchanged["budget_exhausted"]
    assert not any(c["improved"] for c in unchanged["candidates"])


def test_fixed_collision_remains_visible():
    result = sample(_fixture([8]), [1], move_existing=True, overlap_threshold=".1 nm")
    report = result["report"]
    assert report["status"] == "fixed_collision"
    assert report["fixed_collision"]
    assert all(c["contacts"]["n_fixed_overlaps"] > 0 for c in report["candidates"])
    assert any(
        w["distance_nm"] == 0 and w["mobile"] == [False, False]
        for w in report["baseline"]["witnesses"]
    )


def test_disulfide_unsupported_incomplete_and_wrong_chirality():
    sulfur = msm.build.build_peptide("AceCysCysNme")
    sulfur.chemical_states.add_bonds([msm.select(sulfur, 'atom_name=="SG"')])
    unsupported = msm.build.build_peptide("AceAlaNme")
    ser = msm.build.build_peptide("AceSerNme")
    incomplete = msm.extract(ser, selection='atom_name != "OG" and atom_type != "H"')
    inverted = msm.extract(ser, selection='atom_type != "H"')
    inverted.structures.coordinates = -inverted.structures.coordinates
    for source, reason in (
        (sulfur, "disulfide"),
        (unsupported, "unsupported_chemistry"),
        (incomplete, "incomplete_side_chain"),
        (inverted, "invalid_chirality"),
    ):
        result = sample(source, [1], move_existing=True)
        assert result["report"]["status"] == "unsupported"
        assert result["report"]["stop_reason"] == reason
        assert not result["molecular_systems"]


def test_heavy_only_state_and_recorda(tmp_path, monkeypatch):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    system = msm.extract(_fixture([13]), selection='atom_type != "H"')
    result, view = sample(
        system, [1], move_existing=True, overlap_threshold=".1 nm", return_recorda=True
    )
    report = result["report"]
    facts = view.operations[0]["outputs"]["side_chain_rotamers"]
    assert facts["status"] == "improved"
    assert facts["attempts"] == 3
    assert facts["baseline"]["chemical_state_index"] == 0
    assert facts["candidate_0"]["n_overlaps"] == 0
    assert facts["rotamers"][0] == report["candidates"][0]["rotamers"]
    assert len(facts["rotamer_reference_sha256"]) == 64
    assert len(report["mobile_atom_indices"]) == 1


@pytest.mark.parametrize(
    "opts",
    [
        {"move_existing": 1},
        {"max_attempts": False},
        {"max_candidates": 0},
        {"group_indices": [1, 1]},
        {"group_indices": []},
        {"group_indices": [25]},
    ],
)
def test_reject_invalid_motion_domain(opts):
    with pytest.raises(ArgumentError):
        sample(_fixture([13]), **{"group_indices": [1], **opts})


def test_multiple_structures_are_not_implicitly_reduced():
    source = msm.convert(
        msm.systems["Trp-Cage"]["1l2y.h5msm"], to_form="molsysmt.MolSys"
    )
    result = sample(source, [1], move_existing=True)
    assert not result["molecular_systems"]
    assert result["report"]["stop_reason"] == "requires_one_structure_and_state"


def test_multiple_torsions_and_explicit_hydrogen_scoring():
    system = msm.build.build_peptide("AceLysNme")
    result = sample(
        system, [1], move_existing=True, include_hydrogens=True, max_attempts=2
    )
    report = result["report"]
    assert report["baseline"]["hydrogen_model"] == "as_supplied"
    assert report["budget_exhausted"]
    assert len(report["candidates"][0]["rotamers"][0]["chi_degrees"]) == 4
    xyz = _xyz(system)
    for model in result["molecular_systems"]:
        pose = _xyz(model)
        for i, j in msm.chemical_states.get_bondgraph(model).edges:
            assert np.linalg.norm(xyz[i] - xyz[j]) == pytest.approx(
                np.linalg.norm(pose[i] - pose[j]), abs=1e-10
            )


def test_fewer_hits_can_have_a_worse_peak():
    source = _fixture([13, 13])
    options = dict(move_existing=True, overlap_threshold="0.10 nm", max_candidates=3)
    pose = sample(source, [1], **options)["molecular_systems"][0]
    # A third obstacle is closer to a proposed oxygen than either initial one.
    obstacle = msm.extract(source, selection=[1])
    system = msm.merge([source, obstacle])
    direction = _xyz(pose)[13] - _xyz(pose)[10]
    point = _xyz(pose)[13] + 0.095 * direction / np.linalg.norm(direction)
    system.structures.set_coordinates(
        indices=[len(_xyz(source))], value=puw.quantity(point[None, None], "nm")
    )
    result = sample(system, [1], **options)["report"]
    assert any(
        row["improved"]
        and row["max_overlap_increased"]
        and row["contacts"]["n_overlaps"] < result["baseline"]["n_overlaps"]
        and row["contacts"]["max_overlap_nm"] > result["baseline"]["max_overlap_nm"]
        for row in result["candidates"]
    )
