"""Independent pair-domain, geometry and provenance checks for #737."""

import json
from itertools import combinations

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError

screen = msm.structure.get_steric_overlaps


@pytest.fixture
def peptide():
    return msm.build.build_peptide("AceSerSerNme")


def test_order_ties_exceptions_mobility_and_bounded_counts(peptide, monkeypatch):
    from molsysmt.structure import _steric

    monkeypatch.setattr(_steric, "_TILE", 2)
    ids = [1, 4, 8, 10]
    peptide.structures.set_coordinates(
        indices=ids, value=puw.quantity(np.zeros((1, 4, 3)), "nm")
    )
    original = peptide.structures.coordinates.copy()
    options = dict(
        selection=[10, 4, 8, 4],
        selection_2=[1, 4, 8, 10, 1],
        mobile_selection=[10],
        excluded_pairs=[[4, 1], [1, 4]],
        exception_pairs=[[1, 4], [8, 4]],
    )
    result = screen(peptide, **options)
    json.dumps(result, allow_nan=False)
    assert result["selection"] == [4, 8, 10]
    assert result["selection_2"] == ids
    assert result["status"] == "evaluated"
    assert result["n_pairs_evaluated"] == result["n_overlaps"] == 5
    assert result["n_overlapping_group_pairs"] == 2
    assert result["overlapping_group_indices"] == {"A": [0, 1], "B": [0, 1]}
    assert result["n_fixed_overlaps"] == 2
    assert result["n_pairs_excluded"] == 1
    assert result["n_pairs_unassessed"] == 0
    assert result["max_overlap_nm"] == pytest.approx(0.34)
    assert result["excluded_witnesses"][0]["exception"]
    assert result["excluded_witnesses"][0]["exclusion"] == "explicit"
    rows = result["witnesses"]
    assert [w["atom_indices"] for w in rows] == [
        [4, 8],
        [4, 10],
        [8, 1],
        [8, 10],
        [10, 1],
    ]
    assert rows[0]["exception"] and rows[0]["distance_nm"] == 0
    assert rows[3]["roles"] == ["backbone", "side_chain"]
    assert rows[3]["mobile"] == [False, True]
    assert rows[3]["group_indices"] == [1, 1]
    for cap in [0, 2]:
        limited = screen(peptide, **options, max_witnesses=cap)
        assert limited["witnesses"] == rows[:cap] and limited["witnesses_truncated"]
        assert (
            limited["overlapping_group_indices"] == result["overlapping_group_indices"]
        )
        for key in (
            "n_pairs_evaluated",
            "n_pairs_excluded_by_reason",
            "n_pairs_unassessed_by_reason",
            "n_overlaps",
            "n_overlapping_group_pairs",
            "max_overlap_nm",
            "status",
        ):
            assert limited[key] == result[key]
    np.testing.assert_array_equal(
        puw.get_value(peptide.structures.coordinates), puw.get_value(original)
    )


def test_equal_distance_contacts_can_have_different_steric_outcomes(peptide):
    for element, overlap_nm, count in (("C", 0.040, 1), ("O", 0.004, 0)):
        atoms = msm.select(peptide, f'atom_type == "{element}"')
        i, j = int(atoms[0]), int(atoms[-1])
        peptide.structures.set_coordinates(
            indices=[i, j], value=puw.quantity([[[0, 0, 0], [0.3, 0, 0]]], "nm")
        )
        contacts = msm.structure.get_contacts(
            peptide,
            selection=[i],
            selection_2=[j],
            pbc=False,
            threshold="5 angstrom",
            use_gpu=False,
        )
        assert contacts.item()
        report = screen(
            peptide, [i], [j], overlap_threshold="0.4 angstrom", exclude_bonded_within=3
        )
        assert report["n_pairs_evaluated"] == 1
        assert report["max_overlap_nm"] == pytest.approx(overlap_nm)
        assert report["n_overlaps"] == count


def test_inclusive_threshold_and_periodic_box(peptide):
    peptide.structures.set_coordinates(
        indices=[8, 10], value=puw.quantity([[[0, 0, 0], [0.7, 0, 0]]], "nm")
    )
    with pytest.raises(ArgumentError):
        screen(peptide, [8], [10], pbc=True)
    peptide.structures.box = puw.quantity(np.eye(3)[None], "nm")
    across = screen(peptide, [10], [8], pbc=True, pair_minima=True, max_witnesses=0)
    closest = across["pair_minima"]["minimum_heavy_atom_ratio"]
    assert closest["distance_nm"] == pytest.approx(0.3)
    assert closest["atom_indices"] == [10, 8]
    report = screen(peptide, [8], [10], pbc=True, overlap_threshold="0.4 angstrom")
    assert report["overlap_threshold_nm"] == pytest.approx(0.04)
    assert report["length_unit"] == "nm" and report["comparison"] == ">="
    assert report["comparison_tolerance_nm"] == 1e-12
    assert report["n_overlaps"] == 1
    assert report["witnesses"][0]["distance_nm"] == pytest.approx(0.30)
    assert report["witnesses"][0]["radii_nm"] == [0.17, 0.17]
    assert (
        screen(peptide, [8], [10], pbc=True, overlap_threshold="41 pm")["n_overlaps"]
        == 0
    )
    cartesian = screen(peptide, [8], [10])
    assert cartesian["max_overlap_nm"] == pytest.approx(-0.36)
    assert cartesian["n_pairs_evaluated"] == 1 and cartesian["n_overlaps"] == 0
    assert not cartesian["witnesses_truncated"]
    assert cartesian["overlapping_group_indices"] == {"A": [], "B": []}


@pytest.mark.parametrize("tile", [1, 2, 384])
def test_limiting_pairs_use_all_evaluated_distances_before_threshold(tile, monkeypatch):
    from molsysmt.structure import _steric

    monkeypatch.setattr(_steric, "_TILE", tile)
    builder = msm.MolSysBuilder()
    for element in ["C", "C", "O", "H", "O"]:
        builder.add_atom(atom_type=element, atom_name=element)
    builder.add_group(list(range(5)), group_name="LIG")
    xyz = np.zeros((2, 5, 3))
    xyz[:, :, 0] = [[0, 0.24, 0.224, 0.202, -0.224], [0, 0.51, 0.7, 0.48, -0.7]]
    builder.set_coordinates(puw.quantity(xyz, "nm"))
    system = builder.build()
    axes = ([0], [4, 3, 2, 1])
    baseline = screen(system, *axes, max_witnesses=1)
    assert "pair_minima" not in baseline
    assert baseline["witnesses"][0]["atom_indices"] == [0, 1]
    extended = screen(system, *axes, pair_minima=True, max_witnesses=1)
    minima = extended.pop("pair_minima")
    assert extended == baseline
    assert minima["minimum_distance_ratio"] == minima["minimum_heavy_atom_ratio"]
    heavy = minima["minimum_heavy_atom_ratio"]
    assert heavy["atom_indices"] == [0, 2]
    assert heavy["radii_nm"] == pytest.approx([0.17, 0.152])
    assert heavy["radius_sum_nm"] == pytest.approx(0.322)
    assert heavy["distance_ratio"] == pytest.approx(0.224 / 0.322)
    assert minima["minimum_hydrogen_distance"]["atom_indices"] == [0, 3]
    assert minima["n_heavy_atom_pairs_evaluated"] == 3
    assert minima["n_hydrogen_pairs_evaluated"] == 1
    for index in [1, 0, 1]:
        report = screen(
            system,
            *axes,
            structure_index=index,
            pair_minima=True,
            max_witnesses=0,
            overlap_threshold="1 nm",
        )
        assert report["structure_index"] == index
        assert report["n_overlaps"] == 0 and report["witnesses"] == []
        if index == 0:
            assert report["pair_minima"] == minima
        else:
            limiting = report["pair_minima"]["minimum_distance_ratio"]
            assert limiting["atom_indices"] == [0, 1]
            assert limiting["distance_ratio"] == pytest.approx(1.5)
            assert limiting["overlap_nm"] == pytest.approx(-0.17)
    np.testing.assert_array_equal(puw.get_value(system.structures.coordinates), xyz)


def test_minima_partition_exclusions_unassessed_and_hydrogen_only(peptide):
    peptide.topology.atoms.loc[19, "atom_type"] = "X"
    report = screen(
        peptide,
        [6],
        [19, 8, 10, 14],
        pair_minima=True,
        exclude_bonded_within=1,
        excluded_pairs=[[6, 10]],
        exception_pairs=[[6, 14]],
        max_witnesses=0,
    )
    assert report["status"] == "partial"
    assert report["n_pairs_excluded"] == 2
    assert report["n_pairs_unassessed_by_reason"]["unsupported_radius"] == 1
    assert report["n_pairs_evaluated"] == 1
    minima = report["pair_minima"]
    assert minima["minimum_heavy_atom_ratio"] is None
    assert minima["minimum_distance_ratio"] == minima["minimum_hydrogen_distance"]
    assert minima["minimum_distance_ratio"]["exception"]
    assert minima["minimum_distance_ratio"]["atom_indices"] == [6, 14]
    empty = screen(peptide, [6], [19, 8, 10], exclude_bonded_within=3, pair_minima=True)
    assert empty["pair_minima"] == dict(
        n_heavy_atom_pairs_evaluated=0,
        n_hydrogen_pairs_evaluated=0,
        minimum_distance_ratio=None,
        minimum_heavy_atom_ratio=None,
        minimum_hydrogen_distance=None,
    )
    json.dumps(empty, allow_nan=False)


def test_bond_paths_through_unselected_atoms_and_hydrogen_filter(peptide):
    report = screen(
        peptide, [6], [7, 8, 10, 13], include_hydrogens=False, exclude_bonded_within=3
    )
    assert report["selection_2"] == [8, 10, 13]
    assert report["chemical_state_index"] == 0 and report["structure_index"] == 0
    assert report["n_pairs_excluded"] == 3
    assert report["n_pairs_excluded_by_reason"] == {
        "explicit": 0,
        "bond_distance_1": 1,
        "bond_distance_2": 1,
        "bond_distance_3": 1,
    }
    assert [w["exclusion"] for w in report["excluded_witnesses"]] == [
        f"bond_distance_{i}" for i in (1, 2, 3)
    ]
    assert report["n_pairs_evaluated"] == 0 and report["max_overlap_nm"] is None
    assert report["n_pairs_unassessed"] == report["n_overlaps"] == 0
    assert not report["witnesses_truncated"]
    assert screen(peptide, [6], [13], exclude_bonded_within=2)["n_pairs_evaluated"] == 1


def test_unsupported_elements_and_invalid_coordinates_are_unassessed(peptide):
    peptide.topology.atoms.loc[1, "atom_type"] = "X"
    peptide.structures.set_coordinates(
        indices=[4], value=puw.quantity([[[np.nan, 0, 0]]], "nm")
    )
    result = screen(
        peptide, [1, 4, 8, 10], [1, 4, 8, 10], excluded_pairs=[[1, 4]], max_witnesses=0
    )
    assert result["status"] == "partial"
    for side in ("A", "B"):
        assert result["unassessed_atom_indices"][side] == [1, 4]
        assert result["unassessed_reasons"][side] == {
            "1": "unsupported_radius",
            "4": "nonfinite_coordinates",
        }
    assert (
        result["n_pairs_excluded"],
        result["n_pairs_evaluated"],
        result["n_pairs_unassessed"],
    ) == (1, 1, 4)
    assert result["n_pairs_unassessed_by_reason"] == {
        "unsupported_radius": 2,
        "nonfinite_coordinates": 2,
        "unsupported_radius_and_nonfinite_coordinates": 0,
        "nonfinite_distance": 0,
    }
    json.dumps(result, allow_nan=False)


def test_no_pairs_measured_with_mixed_problems_and_exclusion_precedence(peptide):
    peptide.topology.atoms.loc[6, "atom_type"] = "X"
    peptide.structures.set_coordinates(
        indices=[10], value=puw.quantity([[[np.nan, 0, 0]]], "nm")
    )
    report = screen(
        peptide,
        [6],
        [1, 8, 10, 13],
        exclude_bonded_within=1,
        excluded_pairs=[[8, 6], [6, 1], [1, 6]],
        max_witnesses=0,
    )
    assert report["status"] == "partial"
    assert report["n_pairs_evaluated"] == report["n_overlaps"] == 0
    assert report["max_overlap_nm"] is None
    assert not report["witnesses_truncated"] and report["excluded_witnesses_truncated"]
    assert report["n_pairs_excluded"] == report["n_pairs_unassessed"] == 2
    assert report["n_pairs_excluded_by_reason"] == {
        "explicit": 2,
        "bond_distance_1": 0,
        "bond_distance_2": 0,
        "bond_distance_3": 0,
    }
    assert report["n_pairs_unassessed_by_reason"] == {
        "unsupported_radius": 1,
        "nonfinite_coordinates": 0,
        "unsupported_radius_and_nonfinite_coordinates": 1,
        "nonfinite_distance": 0,
    }
    json.dumps(report, allow_nan=False)


@pytest.mark.parametrize("with_finite_pair", [True, False])
def test_nonfinite_distances_do_not_enter_maximum_or_witnesses(
    peptide, monkeypatch, with_finite_pair
):
    from molsysmt.structure import _steric

    distances = np.array(
        [[np.inf, np.nan, np.nan, 0.2 if with_finite_pair else np.inf]]
    )
    monkeypatch.setattr(
        _steric.rust_backend, "get_distances_single_structure", lambda a, b: distances
    )
    report = screen(peptide, [8], [1, 4, 6, 10], excluded_pairs=[[8, 4]])
    assert report["status"] == "partial"
    assert report["n_pairs_evaluated"] == report["n_overlaps"] == int(with_finite_pair)
    assert report["n_pairs_excluded"] == 1
    assert report["n_pairs_unassessed"] == 3 - int(with_finite_pair)
    assert (
        report["n_pairs_unassessed_by_reason"]["nonfinite_distance"]
        == report["n_pairs_unassessed"]
    )
    if with_finite_pair:
        assert report["max_overlap_nm"] == pytest.approx(0.14)
        assert [w["atom_indices"] for w in report["witnesses"]] == [[8, 10]]
    else:
        assert report["max_overlap_nm"] is None
        assert report["witnesses"] == []
    json.dumps(report, allow_nan=False)


def test_two_chains_and_independent_distances_on_trp_cage():
    source = msm.convert(
        msm.systems["Trp-Cage"]["1l2y.h5msm"], to_form="molsysmt.MolSys"
    )
    unit = msm.extract(source, structure_indices=[1], selection='atom_type != "H"')
    system = msm.merge([unit, unit])
    result = screen(system, "chain_index == 1", "chain_index == 0", max_witnesses=7)
    xyz = puw.get_value(unit.structures.coordinates, to_unit="nm")[0]
    radii = puw.get_value(msm.physchem.get_atomic_radius(unit), to_unit="nm")
    overlaps = radii[:, None] + radii - np.linalg.norm(xyz[:, None] - xyz, axis=2)
    assert result["n_overlaps"] == np.count_nonzero(overlaps >= -1e-12)
    assert result["n_pairs_evaluated"] == len(xyz) ** 2
    assert all(w["chain_indices"] == [1, 0] for w in result["witnesses"])
    n_groups = len(unit.topology.groups)
    assert result["overlapping_group_indices"] == {
        "A": list(range(n_groups, 2 * n_groups)),
        "B": list(range(n_groups)),
    }
    assert result["max_overlap_nm"] == pytest.approx(overlaps.max())
    single = screen(
        source, [4, 7, 8, 10], structure_index=1, overlap_threshold="-10 nm"
    )
    xyz = puw.get_value(source.structures.coordinates, to_unit="nm")[1]
    expected = {
        pair: np.linalg.norm(xyz[pair[0]] - xyz[pair[1]])
        for pair in combinations([4, 7, 8, 10], 2)
    }
    assert {
        tuple(w["atom_indices"]): w["distance_nm"] for w in single["witnesses"]
    } == pytest.approx(expected)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"selection": [0, False]},
        {"selection": [1.0]},
        {"selection": [99]},
        {"selection_2": [-1]},
        {"mobile_selection": [True]},
        {"excluded_pairs": [[1, 1]]},
        {"exception_pairs": [[1, 100]]},
        {"overlap_threshold": "1 ps"},
        {"overlap_threshold": 0.1},
        {"overlap_threshold": "nan nm"},
        {"exclude_bonded_within": 4},
        {"structure_index": True},
        {"max_witnesses": -1},
        {"pair_minima": "true"},
        {"radius_definition": "unknown"},
    ],
)
def test_invalid_settings_are_rejected(peptide, kwargs):
    with pytest.raises(ArgumentError):
        screen(peptide, **kwargs)


def test_recorda_keeps_bounded_witnesses_settings_and_counts(
    peptide, tmp_path, monkeypatch
):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    result, view = screen(
        peptide,
        overlap_threshold="-1 nm",
        exclude_bonded_within=2,
        include_hydrogens=False,
        exception_pairs=[[1, 8]],
        return_recorda=True,
    )
    facts = view.operations[0]["outputs"]["steric_overlaps"]
    axes = view.operations[0]["outputs"]["steric_axes"]
    for side in ("A", "B"):
        assert (
            axes["overlapping_group_indices_" + side.lower()]
            == result["overlapping_group_indices"][side]
        )
    for key in (
        "chemical_state_index",
        "n_pairs_evaluated",
        "n_pairs_excluded_by_reason",
        "n_pairs_unassessed_by_reason",
        "n_overlaps",
        "length_unit",
        "comparison_tolerance_nm",
        "hydrogen_model",
        "exception_pairs",
        "overlap_threshold_nm",
        "exclude_bonded_within",
        "radii_nm_by_element",
    ):
        assert facts[key] == result[key]
    assert len(facts["witnesses"]) == 8 < result["n_overlaps"]


def test_protor_uses_two_carbon_types_in_same_group(peptide):
    peptide.structures.set_coordinates(
        indices=[4, 1, 8, 10],
        value=puw.quantity(
            [[[0, 0, 0], [0.32, 0, 0], [0, 0.8, 0], [0.32, 0.8, 0]]], "nm"
        ),
    )
    settings = dict(
        selection=[4, 8], selection_2=[1, 10], overlap_threshold="0.4 angstrom"
    )
    default = screen(peptide, **settings)
    assert default == screen(peptide, radius_definition="vdw", **settings)
    assert default["n_overlaps"] == 0
    r = screen(peptide, radius_definition="protor", **settings)
    assert r["n_pairs_evaluated"] == 4 and r["n_overlaps"] == 1
    assert r["witnesses"][0]["atom_indices"] == [8, 10]
    assert r["witnesses"][0]["radii_nm"] == [0.188, 0.188]
    assert r["max_overlap_nm"] == pytest.approx(0.056)
    assert r["radii_nm_by_element"] == {}
    assignment = r["radius_assignment"]
    assert assignment["atom_indices"] == [1, 4, 8, 10]
    assert assignment["protor_types"] == ["C4H3", "C3H0", "C4H1", "C4H2"]
    assert assignment["radii_nm"] == pytest.approx([0.188, 0.161, 0.188, 0.188])
    limited = screen(peptide, radius_definition="protor", max_witnesses=0, **settings)
    assert limited["radius_assignment"] == assignment
    assert limited["witnesses"] == [] and limited["witnesses_truncated"]


@pytest.mark.parametrize("isotope", ["H", "D", "T"])
def test_protor_never_scores_explicit_hydrogens(peptide, isotope):
    peptide.topology.atoms.loc[0, "atom_type"] = isotope
    with pytest.raises(ArgumentError, match="include_hydrogens"):
        screen(peptide, [1, 4], [0, 5], radius_definition="protor")
    r = screen(
        peptide, [1, 4], [0, 5], radius_definition="protor", include_hydrogens=False
    )
    assert r["selection_2"] == [5] and r["hydrogen_model"] == "implicit_protor"
    empty = screen(peptide, [0], radius_definition="protor", include_hydrogens=False)
    assert empty["n_pairs_evaluated"] == 0 and empty["max_overlap_nm"] is None


def test_protor_unknowns_are_unassessed_not_global_estimates(peptide):
    peptide.topology.atoms.loc[1, "atom_type"] = "X"
    peptide.topology.atoms.loc[4, "atom_type"] = "Og"
    r = screen(peptide, [1, 4], [5], radius_definition="protor")
    assert r["status"] == "partial"
    assert r["radius_assignment"]["radius_sources"] == [
        "placeholder",
        "unsupported",
        "typed",
    ]
    assert r["n_pairs_unassessed_by_reason"]["unsupported_radius"] == 2
    assert r["n_pairs_evaluated"] == 0 and r["max_overlap_nm"] is None
    assert r["unassessed_atom_indices"]["A"] == [1, 4]
    json.dumps(r, allow_nan=False)


def test_protor_sulfur_inference_follows_structure_state():
    builder = msm.MolSysBuilder()
    for symbol in ["C", "S", "C"]:
        builder.add_atom(atom_type=symbol, atom_name=symbol)
    builder.add_group([0, 1, 2], group_name="LIG")
    builder.add_bond(0, 1)
    builder.add_bond(1, 2)
    builder.set_coordinates(puw.quantity(np.arange(18.0).reshape(2, 3, 3), "nm"))
    source = builder.build()
    source.chemical_states.append_state()
    msm.set(source, structure_chemical_state_index=[0, 1])
    for i, kind in enumerate(["S2H0", "S2H1"]):
        r = screen(source, [1], [2], structure_index=i, radius_definition="protor")
        assert (
            r["chemical_state_index"]
            == r["radius_assignment"]["chemical_state_index"]
            == i
        )
        assert r["radius_assignment"]["protor_types"] == [kind, None]
        assert r["radius_assignment"]["radius_sources"] == [
            "inferred",
            "element_fallback",
        ]


def test_protor_recorda_reopens_without_duplicate_assignments(
    peptide, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    report, view = screen(
        peptide,
        radius_definition="protor",
        include_hydrogens=False,
        max_witnesses=0,
        pair_minima=True,
        return_recorda=True,
    )
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    facts = view.operations[0]["outputs"]["steric_overlaps"]["radius_assignment"]
    minima = view.operations[0]["outputs"]["steric_overlaps"]["pair_minima"]
    assert minima == report["pair_minima"]
    assert minima["minimum_hydrogen_distance"] is None
    assert minima["minimum_distance_ratio"] == minima["minimum_heavy_atom_ratio"]
    calls = [
        op
        for op in view.operations
        if op["name"] == "molsysmt.physchem.get_protor_vdw_radius"
    ]
    assert len(calls) == 1
    assert len(facts["atom_indices"]) == 8 < facts["n_atoms"]
    assert (
        facts["assignment_sha256"]
        == report["radius_assignment"]["assignment_sha256"]
        == calls[0]["outputs"]["protor_radii"]["assignment_sha256"]
    )
