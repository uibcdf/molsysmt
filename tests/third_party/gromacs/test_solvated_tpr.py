"""Qualify compiled occurrences and rigid-water targets against GROMACS."""

import subprocess

import numpy as np
import pytest

import molsysmt as msm
from devtools.scripts.replay_gromacs_cpu_reference_20261220 import _MDP, _write_g96
from molsysmt import pyunitwizard as puw
from tests.third_party.gromacs.test_prepare_tpr import gmx as gmx

_WATER_OH = 0.09572
_WATER_HH = 0.15139006545247014
_TOP_START = """[ defaults ]
1 2 no 1 1
[ atomtypes ]
C 6 12.011 0 A 0.34 0.3
OW 8 15.999 0 A 0.315075 0.635968
HW 1 1.008 0 A 0 0
CL 17 35.45 0 A 0.44 0.42
[ moleculetype ]
SOLUTE 0
[ atoms ]
1 C 1 LIG C1 1 0.7 12.011
2 C 1 LIG C2 2 0.3 12.011
[ bonds ]
1 2 1 0.15 200000
[ exclusions ]
1 2
[ moleculetype ]
WATER 0
[ atoms ]
1 OW 1 SOL O 1 -0.834 15.999
2 HW 1 SOL H1 2 0.417 1.008
3 HW 1 SOL H2 3 0.417 1.008
"""
_TOP_END = """[ exclusions ]
1 2 3
2 3
[ moleculetype ]
CHLORIDE 0
[ atoms ]
1 CL 1 CL CL 1 -1 35.45
[ system ]
Mapped water control
[ molecules ]
SOLUTE 1
WATER 2
CHLORIDE 1
"""


def _compile_fixture(tmp_path, gmx, rigid):
    if rigid:
        water = f"[ settles ]\n1 1 {_WATER_OH} {_WATER_HH}\n"
    else:
        water = "[ bonds ]\n1 2 1 0.09572 450000\n1 3 1 0.09572 450000\n[ angles ]\n2 1 3 1 104.52 400\n"
    top = tmp_path / "original.top"
    top.write_text(_TOP_START + water + _TOP_END)
    mdp = tmp_path / "original.mdp"
    mdp.write_text(_MDP)
    theta = np.deg2rad(104.52)
    local = np.array(
        [
            [0, 0, 0],
            [_WATER_OH, 0, 0],
            [np.cos(theta) * _WATER_OH, np.sin(theta) * _WATER_OH, 0],
        ]
    )
    xyz = np.r_[
        [[0.75, 0.75, 0.75], [0.90, 0.75, 0.75]],
        local + [1.30, 1.00, 0.75],
        local + [0.80, 1.30, 0.85],
        [[1.55, 1.30, 0.90]],
    ]
    names = (
        [(1, "LIG", atom) for atom in ("C1", "C2")]
        + [(group, "SOL", name) for group in (2, 3) for name in ("O", "H1", "H2")]
        + [(4, "CL", "CL")]
    )
    snapshot = tmp_path / "original.g96"
    _write_g96(snapshot, xyz, names, 4.0)
    tpr = tmp_path / "original.tpr"
    subprocess.run(
        [
            gmx,
            "grompp",
            "-f",
            mdp.name,
            "-p",
            top.name,
            "-c",
            snapshot.name,
            "-o",
            tpr.name,
            "-maxwarn",
            "0",
        ],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        timeout=25,
    )
    return tpr, mdp


@pytest.mark.parametrize("rigid", [False, True], ids=["flexible", "settle"])
def test_solvated_tpr_roundtrip_preserves_copy_axes_and_parameters(
    tmp_path, gmx, rigid
):
    source, mdp = _compile_fixture(tmp_path, gmx, rigid)
    provider = msm.third_party.gromacs
    imported = provider.import_tpr_parameters(source)
    summary = imported["report"]
    assert summary["n_molecule_types"] == 3
    assert summary["n_molecule_occurrences"] == 4
    assert summary["n_ordinary_exclusions"] == 7
    assert summary["n_settle_terms"] == (2 if rigid else 0)
    molsys = imported["molecular_system"]
    original_table = msm.get(molsys, particle_parameters=True)
    np.testing.assert_array_equal(
        original_table["exceptions"]["particle_pairs"],
        [[0, 1], [2, 3], [2, 4], [3, 4], [5, 6], [5, 7], [6, 7]],
    )
    np.testing.assert_allclose(
        puw.get_value(original_table["charge"], to_unit="elementary_charge"),
        [0.7, 0.3, -0.834, 0.417, 0.417, -0.834, 0.417, 0.417, -1.0],
        rtol=2e-7,
    )
    constraints = original_table["distance_constraints"]
    if rigid:
        np.testing.assert_array_equal(
            constraints["particle_indices"],
            [[2, 3], [2, 4], [3, 4], [5, 6], [5, 7], [6, 7]],
        )
        np.testing.assert_allclose(
            puw.get_value(constraints["distance"], to_unit="nm"),
            [_WATER_OH, _WATER_OH, _WATER_HH] * 2,
            rtol=2e-7,
            atol=0,
        )
    else:
        assert len(constraints["particle_indices"]) == 0
        np.testing.assert_array_equal(
            original_table["harmonic_angles"]["particle_indices"],
            [[3, 2, 4], [6, 5, 7]],
        )

    chosen = np.array([8, 4, 1, 6, 0, 3, 7, 2, 5])
    permuted = msm.permute_atoms(molsys, chosen)
    filename = tmp_path / "stored.h5msm"
    msm.convert(permuted, to_form=filename)
    reopened = msm.convert(filename)
    stored = msm.get(reopened, particle_parameters=True)
    np.testing.assert_array_equal(stored["atom_to_particle"], chosen)
    rebuilt_file = tmp_path / "rebuilt.tpr"
    rebuilt = provider.prepare_tpr(reopened, rebuilt_file, mdp, stored, executable=gmx)
    proof = rebuilt["report"]["topology_export"]
    assert proof["n_molecule_types"] == summary["n_molecule_types"]
    assert proof["n_settle_terms"] == summary["n_settle_terms"]
    atom_indices = rebuilt["atom_map"]["output_to_source_atom_indices"]
    np.testing.assert_array_equal(
        rebuilt["atom_map"]["source_to_output_atom_indices"][atom_indices], np.arange(9)
    )
    mapping = rebuilt["occurrence_map"]
    for element in ("group", "molecule"):
        np.testing.assert_array_equal(
            mapping[f"source_to_output_{element}_indices"][
                mapping[f"output_to_source_{element}_indices"]
            ],
            np.arange(4),
        )
    initial = provider.evaluate_tpr(source, executable=gmx)
    current = provider.evaluate_tpr(rebuilt_file, executable=gmx)
    np.testing.assert_allclose(
        puw.get_value(current["forces"], to_unit="kJ/mol/nm"),
        puw.get_value(initial["forces"], to_unit="kJ/mol/nm")[chosen[atom_indices]],
        atol=2e-5,
        rtol=3e-7,
    )
    assert puw.get_value(
        current["potential_energy"], to_unit="kJ/mol"
    ) == pytest.approx(
        puw.get_value(initial["potential_energy"], to_unit="kJ/mol"), abs=2e-6, rel=3e-7
    )


def test_gromacs_deduplicates_by_parameters_and_rejects_inter_molecule_overrides(
    tmp_path, gmx, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    source, mdp = _compile_fixture(tmp_path, gmx, rigid=True)
    provider = msm.third_party.gromacs
    molsys = provider.import_tpr_parameters(source)["molecular_system"]
    table = msm.get(molsys, particle_parameters=True)
    charges = puw.get_value(table["charge"], to_unit="elementary_charge").copy()
    charges[[5, 6, 7]] += [-0.02, 0.01, 0.01]
    table["charge"] = puw.quantity(charges, "elementary_charge")
    out = tmp_path / "different_water.tpr"
    prepared, view = provider.prepare_tpr(
        molsys, out, mdp, table, executable=gmx, return_recorda=True
    )
    assert prepared["report"]["topology_export"]["n_molecule_types"] == 4
    journal = recorda.inspect_operation(view.journal_path, view.operation_id)
    result = journal.operations[0]["outputs"]
    assert result["gromacs_tpr_occurrences"] == {
        name: indices.tolist() for name, indices in prepared["occurrence_map"].items()
    }
    assert result["gromacs_tpr_preparation"]["topology_export"]["n_settle_terms"] == 2

    exceptions = table["exceptions"]
    exceptions["particle_pairs"] = np.r_[exceptions["particle_pairs"], [[2, 5]]]
    for field, unit in (
        ("charge_product", "elementary_charge**2"),
        ("sigma", "nm"),
        ("epsilon", "kJ/mol"),
    ):
        exceptions[field] = puw.quantity(
            np.r_[puw.get_value(exceptions[field], to_unit=unit), 0.0], unit
        )
    invalid = tmp_path / "unsupported.tpr"
    with pytest.raises(msm.StructuralInconsistencyError, match="within each molecule"):
        provider.prepare_tpr(molsys, invalid, mdp, table, executable=gmx)
    assert not invalid.exists()
