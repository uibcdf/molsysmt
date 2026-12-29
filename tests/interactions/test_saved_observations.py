"""Check native detector outputs as saved observations, without a new search."""

import json
from copy import deepcopy
from math import inf, nextafter

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError
from molsysmt.native import MolSys
from tests.interactions.water_bridges.test_get_water_bridges import _system
from tests.interactions.water_bridges.test_two_water_bridges import _chain


def _ions():
    mol = MolSys(n_atoms=2)
    mol.topology.atoms["atom_type"] = ["Na", "Cl"]
    msm.set(mol, element="atom", formal_charge=[1, -1])
    xyz = np.zeros((3, 2, 3))
    xyz[:, 1, 0] = [0.30, 0.55, 0.31]
    mol.structures.append(coordinates=puw.quantity(xyz, "nm"))
    return mol


@pytest.fixture(params=["ionic", "hbond", "single", "double"])
def observed(request):
    method = request.param
    if method == "ionic":
        mol = _ions()
        result = msm.interactions.ionic.get_ionic_interactions(
            mol, "0.4 nm", pbc=False, assume_complete_connectivity=True
        )
    else:
        mol = _system()[0] if method == "single" else _chain()[0]
        if method == "hbond":
            result = msm.interactions.hbonds.get_hbonds(
                mol, method="baker_hubbard", pbc=False
            )
        else:
            result = msm.interactions.water_bridges.get_water_bridges(
                mol,
                order=1 if method == "single" else 2,
                pbc=False,
                hbond_method="baker_hubbard",
            )
    return mol, result


check = msm.interactions.check_declared_limits


@pytest.mark.parametrize("unit", ["nm", "pm"])
def test_method_limits_retain_order_exact_boundary_and_bridge_leg(observed, unit):
    _, result = observed
    page = result.query(structure_indices=[2, 0]).to_page(limit=20)
    assert len(page["occurrence_indices"]) >= 2
    assert page["structure_indices"][0] == 2
    saved = deepcopy(page)
    with puw.context(standard_units=[unit, "ps"]):
        initial = check(page)
        assert initial["status"] == "consistent"
        assert [r["occurrence_index"] for r in initial["rows"]] == page[
            "occurrence_indices"
        ].tolist()
        params = page["parameters"]
        values = page["measurements"]
        if "distance" in values:
            one_step = nextafter(0.4, inf)
            values["distance"][:2] = [one_step, nextafter(one_step, inf)]
            report = check(page)
            assert (
                report["status"] == "contradiction" and report["n_contradictions"] == 1
            )
            first, second = report["rows"][:2]
            assert first["differences"] == []
            assert second["differences"][0]["bound"] == one_step
            assert second["differences"][0]["field"] == "distance"
        else:
            n = params.get("mediator_order")
            leg = n + 1 if n else None
            prefix = f"leg_{leg}_" if leg else ""
            length = prefix + "hydrogen_acceptor_distance"
            angle = prefix + "dha_angle"
            cutoff = params.get("hbond_parameters", params)["angle_threshold"]["value"]
            values[length][:2] = [0.25, nextafter(0.25, 0)]
            values[angle][:2] = [cutoff, nextafter(cutoff, inf)]
            report = check(page)
            assert (
                report["status"] == "contradiction" and report["n_contradictions"] == 1
            )
            assert report["rows"][1]["differences"] == []
            assert [
                (d["field"], d["leg"]) for d in report["rows"][0]["differences"]
            ] == [(length, leg), (angle, leg)]
        json.dumps(report, allow_nan=False)
        assert page["parameters"] == saved["parameters"]
        assert check(result.to_page(limit=1))["status"] == "consistent"


def test_empty_validity_and_malformed_declarations(observed):
    _, result = observed
    empty = result.to_page(offset=result.n_interactions, limit=1)
    assert check(empty)["status"] == "empty"
    assert check(dict(empty, method="external"))["status"] == "unsupported"
    assert check(dict(empty, measure_units={}))["status"] == "invalid"
    params = empty["parameters"]
    original = params["method_definition"]
    params["method_definition"] = original + "1"
    assert check(empty)["status"] == "unsupported"
    params["method_definition"] = original
    target = params.get("hbond_parameters", params)
    target.pop("distance_threshold")
    assert check(empty)["status"] == "invalid"


def test_malformed_columns_disallow_unitless_angles_and_missing_data(observed):
    _, result = observed
    page = result.to_page(limit=1)
    key = next(
        k for k in page["measurements"] if k.endswith("angle") or k == "distance"
    )
    page["measure_units"][key] = "percent" if key.endswith("angle") else "ps"
    assert check(page)["status"] == "invalid"
    page = result.to_page(limit=1)
    page["measurements"][key][0] = np.nan
    assert check(page)["status"] == "invalid"
    page = result.to_page(limit=1)
    page["occurrence_indices"] = np.array([False])
    assert check(page)["status"] == "invalid"


def test_ionic_column_units_and_page_validation():
    page = msm.interactions.ionic.get_ionic_interactions(
        _ions(), "0.4 nm", pbc=False, assume_complete_connectivity=True
    ).to_page(limit=1)
    page["measurements"]["distance"] *= 1000
    page["measure_units"]["distance"] = "pm"
    assert check(page)["status"] == "consistent"
    params = page["parameters"]
    params["distance_threshold"] = {"value": 0.2, "unit": "nm"}
    assert check(page)["rows"][0]["differences"][0]["value"] == pytest.approx(0.3)
    for v in (False, 0, "0.2", np.inf):
        params["distance_threshold"]["value"] = v
        assert check(page)["status"] == "invalid"
    params["distance_threshold"] = {"value": 0.4, "unit": "nm"}
    params.pop("cutoff_roundoff")
    assert check(page)["status"] == "invalid"
    with pytest.raises(ArgumentError):
        check([])


geometry = msm.interactions.check_stored_geometry


def _axes(page):
    return dict(
        atom_map={i: i for i in range(page["n_atoms"])},
        structure_map={0: 0, 1: 1, 2: 2},
        chemical_state_index=0,
    )


def test_replay_permuted_subset_preserves_occurrences_and_both_source_axes(
    observed, monkeypatch
):
    mol, result = observed
    page = result.query(structure_indices=[2, 0]).to_page(limit=20)
    n = page["n_atoms"]
    page.update(
        atom_source_indices=np.arange(n) + 1200,
        source_n_atoms=n + 1200,
        structure_source_indices=np.array([24, 6, 7]),
        source_n_structures=25,
    )
    mapped = msm.permute_atoms(
        msm.extract(mol, structure_indices=[2, 0]), list(reversed(range(n)))
    )
    axes = dict(
        atom_map={1200 + i: n - i - 1 for i in range(n)},
        structure_map={24: 1, 7: 0},
        chemical_state_index=0,
    )

    def no_search(*args, **kwargs):
        pytest.fail("Replaying a page must not repeat detection")

    for family in ["ionic", "hbonds", "water_bridges"]:
        monkeypatch.setattr(
            getattr(msm.interactions, family),
            {
                "ionic": "get_ionic_interactions",
                "hbonds": "get_hbonds",
                "water_bridges": "get_water_bridges",
            }[family],
            no_search,
        )
    with puw.context(standard_units=["pm", "radians", "e"]):
        report = geometry(mapped, page, **axes)
    assert report["status"] == "consistent", report
    assert report["n_mismatches"] == 0
    assert [r["occurrence_index"] for r in report["rows"]] == page[
        "occurrence_indices"
    ].tolist()
    assert [r["relation_index"] for r in report["rows"]] == page[
        "relation_indices"
    ].tolist()
    assert len(report["participants"]) == len(page["relation_catalog_indices"])
    first = report["rows"][0]
    assert (
        first["structure_index"],
        first["source_structure_index"],
        first["model_structure_index"],
    ) == (2, 7, 0)
    assert max(abs(v) for v in first["residuals"].values()) < 1e-12
    assert first["recomputed"].keys() == page["measurements"].keys()
    for roles in report["participants"].values():
        for part in roles.values():
            assert part["source_atom_indices"] == [
                1200 + i for i in part["atom_indices"]
            ]
            assert part["model_atom_indices"] == [
                n - 1 - i for i in part["atom_indices"]
            ]
    json.dumps(report, allow_nan=False)
    assert geometry(mapped, page, **_axes(page))["status"] == "unavailable"


def test_changed_coordinates_are_independent_of_declared_limits(observed):
    model, result = observed
    page = result.to_page(limit=1)
    axes = _axes(page)
    original = deepcopy(page["measurements"])
    moved = msm.copy(model)
    xyz = puw.get_value(msm.get(model, coordinates=True), to_unit="nm").copy()
    xyz[0, page["participant_atoms"][0], 0] += 0.02
    msm.set(moved, coordinates=puw.quantity(xyz, "nm"))
    assert check(page)["status"] == "consistent"
    report = geometry(moved, page, **axes)
    assert report["status"] == "mismatch" and report["n_mismatches"] == 1
    row = report["rows"][0]
    assert row["differences"]
    if "distance" in original:
        assert row["minimum_pair"] == {
            "model_atom_indices": [0, 1],
            "source_atom_indices": [0, 1],
        }
        assert row["residuals"]["distance"] == pytest.approx(-0.02)
    for name, values in original.items():
        np.testing.assert_array_equal(page["measurements"][name], values)
    assert geometry(model, page, **axes)["status"] == "consistent"
    params = page["parameters"].get("hbond_parameters", page["parameters"])
    params["distance_threshold"]["value"] = 0.01
    assert check(page)["status"] == "contradiction"
    assert geometry(model, page, **axes)["status"] == "consistent"


def test_replay_validity_guards_and_recorda(observed, tmp_path, monkeypatch):
    model, result = observed
    page = result.to_page(limit=1)
    axes = _axes(page)
    assert geometry(model, result.to_page(limit=0), **axes)["status"] == "empty"
    for field in ("atom_map", "structure_map", "chemical_state_index"):
        assert geometry(model, page, **{**axes, field: None})["status"] == "unavailable"
    with pytest.raises(ArgumentError):
        geometry(model, page, **{**axes, "atom_map": {0: 0, 1: 0}})
    for wrong in (
        {"image_offsets": np.array([0])},
        {"image_vectors": np.array([[0, 0, 0]])},
    ):
        assert geometry(model, dict(page, **wrong), **axes)["status"] == "unsupported"
    for wrong in (
        {"relation_catalog_indices": np.array([22])},
        {"participant_roles": ("wrong",)},
        {"participant_atom_offsets": np.array([0, -1])},
    ):
        assert geometry(model, dict(page, **wrong), **axes)["status"] == "invalid"
    params = page["parameters"]
    params["pbc"] = True
    assert geometry(model, page, **axes)["status"] == "unsupported"
    params.pop("pbc")
    assert geometry(model, page, **axes)["status"] == "unavailable"
    params["pbc"] = False
    params["chemical_state_index"] = 1
    assert geometry(model, page, **axes)["status"] == "unavailable"
    params["chemical_state_index"] = 0
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    key = next(
        k
        for k in page["measurements"]
        if k.endswith("hydrogen_acceptor_distance") or k == "distance"
    )
    page["measurements"][key][0] = 0.9
    for tool, args, options, scope in (
        (check, (page,), {}, "declared_limits"),
        (geometry, (model, page), axes, "stored_geometry"),
    ):
        report, view = tool(*args, **options, return_recorda=True)
        reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
        facts = reopened.operations[0]["outputs"][scope]
        assert facts["status"] == report["status"]
        assert facts["discrepancies"][0]["differences"][0]["field"] == key
        assert "participants" not in facts


def test_ionic_minimum_uses_reference_oxygens_and_excludes_unavailable_geometry():
    from tests.interactions.ionic.test_get_ionic_interactions import _system as charged

    model = charged(
        ["C", "O", "O", "Na"],
        [0, -1, 0, 1],
        [[[0.1, 0, 0], [0.3, 0, 0], [0.3, 0.1, 0], [0, 0, 0]]],
        [(0, 1), (0, 2)],
        [1, 2],
    )
    page = msm.interactions.ionic.get_ionic_interactions(
        model, "0.4 nm", pbc=False
    ).to_page(limit=1)
    report = geometry(model, page, **_axes(page))
    assert report["rows"][0]["minimum_pair"]["source_atom_indices"] == [3, 1]
    assert report["rows"][0]["recomputed"]["distance"] == pytest.approx(0.3)
    page["measurements"]["positive_charge"][0] = 2
    assert (
        geometry(model, page, **_axes(page))["rows"][0]["differences"][0]["field"]
        == "positive_charge"
    )
    model.structures.set_coordinates(
        indices=[2], value=puw.quantity([[[np.nan, 0, 0]]], "nm")
    )
    assert geometry(model, page, **_axes(page))["status"] == "unavailable"
