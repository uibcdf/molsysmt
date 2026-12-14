"""Check the experimental TMol bridge and the archived, mixed-outcome controls."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from benchmarks import tmol_refinement as pilot


def test_projection_keeps_native_precision_on_a_scrambled_axis():
    system = msm.convert(msm.systems["Met-enkephalin"]["met_enkephalin.pdb"])
    native = pilot._xyz(system).copy()
    back = np.arange(len(native))[::-1]
    mobile = np.array([1, 5])
    initial = (native[back] * 10).astype(np.float32)
    final = initial.copy()
    final[np.isin(back, mobile), 0] += 1
    candidate = pilot._project(system, initial, final, back, mobile)
    expected = native.copy()
    expected[mobile] = final[np.argsort(back)[mobile]].astype(float) / 10
    np.testing.assert_array_equal(pilot._xyz(candidate), expected)
    np.testing.assert_array_equal(pilot._xyz(system), native)

    final[0, 1] += 0.001
    with pytest.raises(AssertionError):
        pilot._project(system, initial, final, back, mobile)
    with pytest.raises(AssertionError):
        pilot._project(system, initial, initial, np.roll(back, 1), mobile)
    with pytest.raises(AssertionError):
        pilot._project(system, initial, initial, back.clip(min=1), mobile)


def test_atom_round_trip_checks_labels_hydrogen_parent_and_positions():
    structure = pytest.importorskip("biotite.structure")
    a = structure.AtomArray(3)
    a.atom_name = np.array(["N", "H1", "CA"])
    a.element = np.array(["N", "H", "C"])
    a.coord = np.eye(3)
    a.bonds = structure.BondList(3, np.array([[0, 1], [0, 2]]))
    pilot._verify_export(a, a[[2, 0, 1]])
    changed = a.copy()
    changed.bonds = structure.BondList(3, np.array([[2, 1], [0, 2]]))
    with pytest.raises(ValueError, match="connectivity"):
        pilot._verify_export(a, changed)
    shifted = a.copy()
    shifted.coord[1, 0] += 0.01
    with pytest.raises(AssertionError):
        pilot._verify_export(a, shifted)
    duplicate = a.copy()
    duplicate.atom_name[1] = "N"
    duplicate.element[1] = "N"
    with pytest.raises(ValueError, match="Duplicate"):
        pilot._verify_export(duplicate, duplicate)


def test_pilot_receipts_distinguish_geometry_and_convergence():
    data = json.loads(
        (Path(__file__).parents[1] / "data/tmol_refinement_20261214.json").read_text()
    )
    for case in data["cases"].values():
        sha = case.pop("recorda_verified_sha256")
        assert (
            hashlib.sha256(
                json.dumps(case, sort_keys=True, allow_nan=False).encode()
            ).hexdigest()
            == sha
        )
        forward, back = (
            np.asarray(case["native_to_pose"]),
            np.asarray(case["pose_to_native"]),
        )
        np.testing.assert_array_equal(back[forward], np.arange(case["n_atoms"]))
        assert not np.array_equal(forward, np.arange(len(forward)))
        assert case["n_fixed"] + len(set(case["mobile_atom_indices"])) == len(back)
        endpoints = case["endpoints"]
        assert endpoints["tmol"]["beta2016"] < endpoints["initial"]["beta2016"]
        assert case["tmol_stop_reason"] is None
        for point in endpoints.values():
            assert point["gradient_within_tolerance"] == (
                point["mobile_max_abs_gradient_per_angstrom"]
                <= data["policy"]["optimizer"]["gradtol"]
            )
    loop = data["cases"]["1vii"]["endpoints"]
    direct = loop["openmm_1000"]
    combined = loop["tmol_then_openmm_1000"]
    assert direct["openmm_converged"] and not direct["passes_geometry_screen"]
    assert direct["ca_scalar_triple_product_nm3"][1] < 0
    assert combined["openmm_converged"] and combined["passes_geometry_screen"]
    assert combined["ca_scalar_triple_product_nm3"][1] > 0
    assert direct["potential_kj_mol"] < combined["potential_kj_mol"]
    assert (
        combined["held_out_backbone_rmsd_nm"]
        < loop["initial"]["held_out_backbone_rmsd_nm"]
    )


def test_terminal_alias_requires_all_three_hydrogens_on_the_same_nitrogen():
    pytest.importorskip("biotite.structure")
    pytest.importorskip("openmm")
    system, *_ = pilot._peptide()
    array, order, aliases = pilot._array(system)
    (alias,) = aliases
    native = alias["atom_index"]
    assert system.topology.atoms.atom_name.iloc[native] == "H"
    assert array.atom_name[np.argsort(order)[native]] == "H1"
    missing = msm.extract(system, selection='atom_name!="H3"')
    with pytest.raises(ValueError, match="Unverified"):
        pilot._array(missing)
