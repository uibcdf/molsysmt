"""Check the frozen loop panel's geometry screen and flank-aligned backbone RMSD."""

import json

import numpy as np
import pytest

import molsysmt as msm
from benchmarks.loop_recovery import main, prepare_case, run, score
from molsysmt.build._loop_modeling import _assess


def observed_payload(reference, start, length):
    groups = reference.topology.chain_groups[0][start : start + length]
    rows = []
    for group in groups:
        indices = msm.select(
            reference, selection=f'group_index=={group} and atom_type!="H"'
        )
        names = msm.get(reference, selection=indices, atom_name=True)
        coordinates = reference.structures.get_coordinates(indices=indices)[0]
        rows.append(dict(zip(names, coordinates, strict=True)))
    return {(0, start): rows}


@pytest.mark.parametrize("code", ["1vii", "1atp"])
@pytest.mark.parametrize(
    ("length", "expected_start"), [(2, 8), (4, 10), (7, 7), (10, 12)]
)
def test_observed_heavy_atoms_pass_the_frozen_loop_screen(code, length, expected_start):
    reference, source, gaps, start = prepare_case(code, length)
    assert start == expected_start
    payload = observed_payload(reference, start, length)
    assessment = _assess(source, gaps, None, payload, "0.18 nm")
    assert assessment["passes_geometry_screen"]
    rmsd, retained = score(
        {"residue_coordinates": payload}, source, gaps, reference, start, length
    )
    assert retained == source.topology.n_atoms
    np.testing.assert_allclose(rmsd, 0, rtol=0, atol=1e-12)


@pytest.mark.parametrize("displacement_nm", [0.0, 0.6])
def test_flank_alignment_removes_rigid_motion_and_measures_a_backbone_error(
    displacement_nm,
):
    length = 2
    reference, source, gaps, start = prepare_case("1vii", length)
    payload = observed_payload(reference, start, length)
    rotation = np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]])
    translation = np.array([2.0, -1.5, 0.25])
    units = msm.pyunitwizard

    def rigid_motion(points):
        values = units.get_value(points, to_unit="nm")
        return units.quantity(values @ rotation + translation, "nm")

    msm.set(source, coordinates=rigid_motion(msm.get(source, coordinates=True)))
    for row in payload[(0, start)]:
        for atom, point in row.items():
            row[atom] = rigid_motion(point)
    first = payload[(0, start)][0]
    first["CA"] = first["CA"] + units.quantity([displacement_nm, 0, 0], "nm")
    rmsd, _ = score(
        {"residue_coordinates": payload}, source, gaps, reference, start, length
    )
    # One displaced Cα among eight scored N, CA, C and O positions.
    np.testing.assert_allclose(rmsd, displacement_nm / np.sqrt(8), rtol=0, atol=1e-12)


def test_panel_sends_only_observed_atoms_and_counts_an_unsuccessful_case(monkeypatch):
    reference, _, _, _ = prepare_case("1vii", 2)
    excluded = reference.topology.chain_groups[0][8:10]
    keep = ~reference.topology.atoms.group_index.isin(excluded).to_numpy()

    def empty_result(source, gaps, **options):
        assert gaps == {(0, 8): ["ALA", "VAL"]}
        assert options == {
            "engine": "PDBFixer",
            "max_attempts": 4,
            "max_seconds": 40,
            "random_seed": 711,
            "clash_distance": "0.18 nm",
            "refinement": None,
        }
        np.testing.assert_array_equal(
            source.topology.atoms.atom_id, reference.topology.atoms.atom_id[keep]
        )
        get_nm = msm.pyunitwizard.get_value
        np.testing.assert_array_equal(
            get_nm(source.structures.coordinates, to_unit="nm"),
            get_nm(reference.structures.coordinates, to_unit="nm")[:, keep],
        )
        return {
            "candidates": [],
            "report": {
                "accepted_candidate_indices": [],
                "attempts": [{"status": "time_budget", "seed": 711}],
                "stop_reason": "time_budget",
                "software": {},
            },
        }

    monkeypatch.setattr(msm.build, "model_missing_loop", empty_result)
    result = run("1vii", 2, "PDBFixer")
    assert result["attempts"] == ["time_budget"]
    assert result["attempt_details"] == [{"status": "time_budget", "seed": 711}]
    assert result["provider_search"] is None
    assert result["refinement"] is None
    assert result["candidate_screens"] == []
    assert result["selected_backbone_rmsd_nm"] is None
    assert result["recovered_within_0_2_nm"] is False


def test_patchr_json_preserves_search_provenance_and_failed_geometry(
    monkeypatch, capsys
):
    reference, _, _, start = prepare_case("1vii", 2)
    accepted = observed_payload(reference, start, 2)
    rejected = observed_payload(reference, start, 2)
    rejected[(0, start)][0]["N"] += msm.pyunitwizard.quantity([0.6, 0, 0], "nm")
    search = {
        "checkpoint_sha256": "1" * 64,
        "input_sha256": {"template.cif": "2" * 64},
        "runtime": {"gpu": "fixture", "cuda_version": "12.9"},
    }
    attempt = {
        "status": "modelled",
        "rank": 1,
        "modelcif_sha256": "3" * 64,
        "template_transfer": {"fit_group_pairs": np.array([[6, 6], [7, 7]])},
    }

    def result(source, gaps, **options):
        assert options["engine"] == "PATCHR"
        candidates = [
            {
                "candidate_index": index,
                "residue_coordinates": payload,
                "assessment": _assess(source, gaps, None, payload, "0.18 nm"),
            }
            for index, payload in enumerate((rejected, accepted))
        ]
        return {
            "candidates": candidates,
            "report": {
                "accepted_candidate_indices": [1],
                "attempts": [{"status": "modelled", "rank": 0}, attempt],
                "provider_search": search,
                "stop_reason": "search_exhausted",
                "software": {"patchr": "1.0.0"},
            },
        }

    monkeypatch.setattr(msm.build, "model_missing_loop", result)
    main(["--source", "1vii", "--length", "2", "--engine", "PATCHR"])
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["provider_search"] == search
    assert (
        receipt["attempt_details"][1]["modelcif_sha256"] == attempt["modelcif_sha256"]
    )
    assert receipt["attempt_details"][1]["template_transfer"]["fit_group_pairs"] == [
        [6, 6],
        [7, 7],
    ]
    rejected_screen, accepted_screen = receipt["candidate_screens"]
    assert not rejected_screen["passes_geometry_screen"]
    assert not rejected_screen["cn_distance_within_bounds"][0]
    assert accepted_screen["passes_geometry_screen"]
    assert receipt["selected_candidate"] == accepted_screen["candidate_index"] == 1
    assert receipt["recovered_within_0_2_nm"]
