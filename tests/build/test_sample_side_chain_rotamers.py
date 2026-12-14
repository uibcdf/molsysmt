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
    assert report["search_complete"] and report["improvement_found"] is True
    assert report["baseline"]["n_overlaps"] == len(groups)
    mobility = {
        str(group): list(range(oxygen - 2, oxygen + 2))
        for group, oxygen in zip(groups, sites, strict=True)
    }
    assert report["mobile_atom_indices_by_group"] == mobility
    assert report["mobile_atom_indices"] == sorted(sum(mobility.values(), []))
    selected = source.topology.atoms.group_index.isin(groups)
    assert report["fixed_atom_indices_in_groups"] == sorted(
        set(np.flatnonzero(selected)) - set(report["mobile_atom_indices"])
    )
    assert report["attempts"] == report["search_size"] == 4 ** len(groups) - 1
    assert report["atom_map"] == list(range(len(xyz)))
    assert report["group_map"] == list(range(len(source.topology.groups)))
    assert report["chain_map"] == list(range(len(source.topology.chains)))
    assert report["candidates"][0]["contacts"]["n_overlaps"] == 0
    assert report["candidates"][0]["all_local_overlaps_cleared"]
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
        mapped = []
        for choice in evidence["rotamers"]:
            group = choice["source_group_index"]
            assert group in groups
            assert report["group_map"][group] == choice["output_group_index"]
            assert choice["group_name"] == source.topology.groups.iloc[group].group_name
            assert choice["rotamer"] and choice["chi_degrees"]
            assert choice["changed_atom_indices"] == [
                i for i in changed if source.topology.atoms.iloc[i].group_index == group
            ]
            mapped.extend(report["atom_map"][i] for i in choice["changed_atom_indices"])
        assert sorted(mapped) == changed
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
            assert not evidence["all_local_overlaps_cleared"]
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
    assert result["report"]["move_existing"] is False
    assert result["report"]["improvement_found"] is None
    assert not result["report"]["search_complete"]
    assert result["molecular_systems"] == [] and result["report"]["attempts"] == 0
    options = dict(
        move_existing=True, max_attempts=2, max_candidates=1, overlap_threshold="1 nm"
    )
    bounded = sample(source, [1, 2], **options)
    assert bounded["report"]["status"] == "budget_exhausted"
    assert not bounded["report"]["search_complete"]
    assert bounded["report"]["improvement_found"] is None
    assert bounded["report"]["attempts"] == 2
    assert len(bounded["molecular_systems"]) == 1
    assert bounded["report"] == sample(source, [1, 2], **options)["report"]
    unchanged = sample(source, [1], move_existing=True, overlap_threshold="1 nm")[
        "report"
    ]
    assert unchanged["status"] == "no_improvement" and not unchanged["budget_exhausted"]
    assert unchanged["search_complete"] and unchanged["improvement_found"] is False
    assert not any(c["improved"] for c in unchanged["candidates"])
    assert unchanged["baseline"]["n_overlaps"] == 0
    assert not any(c["all_local_overlaps_cleared"] for c in unchanged["candidates"])
    early = sample(
        source,
        [1, 2],
        move_existing=True,
        max_attempts=1,
        overlap_threshold="1 angstrom",
    )["report"]
    assert early["improvement_found"] is True and not early["search_complete"]
    assert early["budget_exhausted"] and early["attempts"] == 1
    assert early["candidates"][0]["improved"]
    assert early["candidates"][0]["contacts"]["n_overlaps"] == 1
    assert not early["candidates"][0]["all_local_overlaps_cleared"]


def test_effective_mobility_excludes_beta_carbon_even_with_no_witnesses():
    unit = msm.build.build_peptide("AceSerNme")
    source = msm.merge([unit, unit])
    beta = msm.select(source, 'atom_name == "CB"')
    report = sample(source, [1, 4], max_witnesses=0)["report"]
    assert set(beta).issubset(report["fixed_atom_indices_in_groups"])
    assert report["baseline"]["mobile_selection"] == report["mobile_atom_indices"]
    for mobile, fixed_count in [(beta, 0), (report["mobile_atom_indices"], 1)]:
        screen = msm.structure.get_steric_overlaps(
            source, [beta[0]], [beta[1]], mobile_selection=mobile, max_witnesses=0
        )
        assert screen["n_overlaps"] == 1 and not screen["witnesses"]
        assert screen["n_fixed_overlaps"] == fixed_count


def test_mixed_sites_report_their_axes_without_partial_sampling():
    source = msm.build.build_peptide("AceSerGlyProNme")
    before = _xyz(source).copy()
    run = sample(source, [3, 1, 2], move_existing=True)
    report = run["report"]
    assert report["status"] == "unsupported"
    assert report["unavailable_groups"] == {
        "2": "unsupported_chemistry",
        "3": "unsupported_chemistry",
    }
    assert report["mobile_atom_indices_by_group"] == {
        "1": [11, 12, 13, 14],
        "2": [],
        "3": [],
    }
    assert report["mobile_atom_indices"] == [11, 12, 13, 14]
    assert not run["molecular_systems"] and report["attempts"] == 0
    np.testing.assert_array_equal(before, _xyz(source))


def test_screen_to_sampler_without_witnesses_preserves_source_roles():
    unit = msm.build.build_peptide("AceSerNme")
    source = msm.merge([unit, unit])
    before = _xyz(source).copy()
    first, second = msm.select(source, 'atom_name == "OG"')
    screen = msm.structure.get_steric_overlaps(
        source, [second], [first], max_witnesses=0
    )
    assert screen["witnesses_truncated"] and not screen["witnesses"]
    axes = screen["overlapping_group_indices"]
    assert axes == {"A": [4], "B": [1]}
    groups = axes["A"] + axes["B"]
    control = sample(source, groups, max_witnesses=0)
    result = sample(
        source, groups, move_existing=True, max_attempts=32, max_witnesses=0
    )
    report = result["report"]
    assert report["baseline"] == control["report"]["baseline"]
    assert report["group_indices"] == [4, 1] and report["attempts"] == 15
    assert report["search_complete"] and report["candidates"]
    for pose, candidate in zip(
        result["molecular_systems"], report["candidates"], strict=True
    ):
        assert not candidate["contacts"]["witnesses"]
        indices = [i for r in candidate["rotamers"] for i in r["changed_atom_indices"]]
        assert sorted(indices) == candidate["changed_atom_indices"]
        fixed = np.setdiff1d(np.arange(len(before)), report["mobile_atom_indices"])
        np.testing.assert_array_equal(_xyz(pose)[fixed], before[fixed])
    np.testing.assert_array_equal(_xyz(source), before)


def test_degenerate_geometry_cannot_establish_no_improvement():
    source = msm.build.build_peptide("AceSerNme")
    source.structures.set_coordinates(
        indices=[13], value=puw.quantity(_xyz(source)[None, [10]], "nm")
    )
    result = sample(source, [1], move_existing=True, overlap_threshold="1 nm")
    report = result["report"]
    assert report["attempts"] == report["search_size"] == 3
    assert report["rejected"] == {"degenerate_torsion": 3}
    assert report["status"] == "unevaluated" and not result["molecular_systems"]
    assert report["stop_reason"] == "incomplete_evaluation"
    assert not report["search_complete"] and not report["budget_exhausted"]
    assert report["improvement_found"] is None


def test_incomplete_contact_screen_cannot_outrank_the_baseline(monkeypatch):
    from molsysmt.structure import _steric

    source = _fixture([13])
    original = _steric.rust_backend.get_distances_single_structure
    calls = 0

    def fail_after_baseline(left, right):
        nonlocal calls
        calls += 1
        if calls == 1:
            return original(left, right)
        return np.full((len(left), len(right)), np.inf)

    monkeypatch.setattr(
        _steric.rust_backend, "get_distances_single_structure", fail_after_baseline
    )
    result = sample(source, [1], move_existing=True, overlap_threshold=".1 nm")
    report = result["report"]
    assert report["baseline"]["n_overlaps"] == 1
    assert report["rejected"] == {"incomplete_contacts": 3}
    assert report["stop_reason"] == "incomplete_evaluation"
    assert report["improvement_found"] is None and not report["search_complete"]
    assert not result["molecular_systems"]


def test_inactive_group_cannot_move_in_a_single_site_attempt(monkeypatch):
    from molsysmt.build import _side_chain_rotamers as library

    source = _fixture([13, 24])
    before = _xyz(source).copy()
    original = library.apply_centers

    def move_inactive_group(xyz, active, rows):
        pose, choices = original(xyz, active, rows)
        assert [c["output_group_index"] for c in choices] == [2]
        pose[13, 0] += 0.01
        return pose, choices

    monkeypatch.setattr(library, "apply_centers", move_inactive_group)
    result = sample(source, [1, 2], move_existing=True, max_attempts=1)
    assert 13 in result["report"]["mobile_atom_indices"]
    assert result["report"]["rejected"] == {"fixed_atom_moved": 1}
    assert not result["molecular_systems"]
    np.testing.assert_array_equal(_xyz(source), before)


def test_fixed_collision_remains_visible():
    result = sample(_fixture([8]), [1], move_existing=True, overlap_threshold=".1 nm")
    report = result["report"]
    assert report["status"] == "fixed_collision"
    assert report["fixed_collision"]
    assert report["search_complete"] and report["improvement_found"] is False
    early = sample(
        _fixture([8]),
        [1],
        move_existing=True,
        max_attempts=1,
        overlap_threshold=".1 nm",
    )["report"]
    assert early["status"] == "fixed_collision" and early["budget_exhausted"]
    assert not early["search_complete"] and early["improvement_found"] is None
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
        assert result["report"]["unavailable_groups"] == {"1": reason}
        assert result["report"]["improvement_found"] is None
        assert not result["report"]["search_complete"]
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
    assert facts["search_complete"] and facts["improvement_found"] is True
    assert facts["attempts"] == 3
    assert facts["baseline"]["chemical_state_index"] == 0
    assert facts["candidate_0"]["n_overlaps"] == 0
    assert facts["candidate_0"]["all_local_overlaps_cleared"]
    assert facts["candidate_0"]["improved"]
    assert (
        facts["mobile_atom_indices_by_group"] == report["mobile_atom_indices_by_group"]
    )
    axes = view.operations[0]["outputs"]["rotamer_axes"]
    assert (
        axes["fixed_atom_indices_in_groups"] == report["fixed_atom_indices_in_groups"]
    )
    assert axes["mobile_atom_indices"] == report["mobile_atom_indices"]
    assert facts["rotamers"][0] == report["candidates"][0]["rotamers"]
    assert len(facts["rotamer_reference_sha256"]) == 64
    assert len(report["mobile_atom_indices"]) == 1
    _, unsupported = sample(
        msm.build.build_peptide("AceAlaNme"),
        [1],
        move_existing=True,
        return_recorda=True,
    )
    trace = unsupported.operations[0]["outputs"]["side_chain_rotamers"]
    assert trace["unavailable_groups"] == {"1": "unsupported_chemistry"}
    assert trace["improvement_found"] is None and not trace["search_complete"]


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


def test_protor_one_assignment_for_baseline_and_every_copy(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    system = _fixture([13])
    xyz = _xyz(system).copy()
    with pytest.raises(ArgumentError):
        sample(system, [1], radius_definition="protor", include_hydrogens=True)
    result, view = sample(
        system,
        [1],
        radius_definition="protor",
        move_existing=True,
        max_witnesses=0,
        return_recorda=True,
    )
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    assert (
        sum(
            op["name"] == "molsysmt.physchem.get_protor_vdw_radius"
            for op in view.operations
        )
        == 1
    )
    report = result["report"]
    facts = view.operations[0]["outputs"]["side_chain_rotamers"]
    assert facts["radius_definition"] == report["radius_definition"] == "protor"
    baseline = report["baseline"]["radius_assignment"]
    assert (
        facts["radius_assignment"]["assignment_sha256"] == baseline["assignment_sha256"]
    )
    assert len(facts["radius_assignment"]["atom_indices"]) == 8 < baseline["n_atoms"]
    assert result["molecular_systems"] and report["attempts"] > 1
    for candidate, copy in zip(
        report["candidates"], result["molecular_systems"], strict=True
    ):
        actual = candidate["contacts"]
        assert actual["radius_assignment"] == baseline
        check = msm.structure.get_steric_overlaps(
            copy,
            selection="group_index==1",
            selection_2="all",
            radius_definition="protor",
            include_hydrogens=False,
            exclude_bonded_within=3,
            overlap_threshold="0.04 nm",
            max_witnesses=0,
        )
        for field in [
            "n_pairs_evaluated",
            "n_overlaps",
            "max_overlap_nm",
            "overlapping_group_indices",
        ]:
            assert actual[field] == check[field]
    np.testing.assert_array_equal(_xyz(system), xyz)
