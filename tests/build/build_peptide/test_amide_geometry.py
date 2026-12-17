"""Test local amide geometry and distinguish native construction from LEaP."""

import importlib
import shutil
from hashlib import sha256

import numpy as np
import pytest

import molsysmt as msm


def unit(vector):
    return vector / np.linalg.norm(vector)


@pytest.mark.parametrize(
    "sequence",
    ["AceAlaNme", "ACEGLYVALNME", "GAS", "ACEPROGLYNME", "ACEALANHE", "AP", "PP"],
)
def test_template_amides_are_planar_and_trans(sequence):
    peptide = msm.build.build_peptide(sequence)
    xyz = msm.pyunitwizard.get_value(peptide.structures.coordinates, to_unit="nm")[0]
    groups = peptide.topology.groups.group_name.tolist()
    atoms = [
        {row.atom_name: xyz[row.Index] for row in frame.itertuples()}
        for _, frame in peptide.topology.atoms.groupby("group_index")
    ]
    checked = 0
    for index, (left, right) in enumerate(zip(atoms, atoms[1:]), 1):
        nitrogen = right["N"]
        axis = unit(left["C"] - nitrogen)
        alpha = left["CH3" if groups[index - 1] == "ACE" else "CA"]
        if groups[index] == "PRO":
            names = ["CA", "CD"]
        elif groups[index] == "NHE":
            names = ["HN1", "HN2"]
        else:
            names = ["C" if groups[index] == "NME" else "CA", "H"]
        directions = [unit(right[name] - nitrogen) for name in names]
        normal = unit(np.cross(alpha - left["C"], axis))
        np.testing.assert_allclose(directions @ normal, 0, atol=1e-10, rtol=0)
        angles = np.rad2deg(np.arccos(directions @ axis))
        # Proline's narrower CA–N–CD ring angle leaves more space for each C–N–C.
        if groups[index] == "PRO":
            assert np.all((angles > 121) & (angles < 125)), angles
        else:
            assert np.all((angles > 118) & (angles < 123)), angles
        if groups[index] != "NHE":
            # Opposite projections of the two carbon substituents imply trans omega.
            transverse = unit(np.cross(normal, axis))
            assert ((alpha - left["C"]) @ transverse) * (directions[0] @ transverse) < 0
        checked += 1
    assert checked == len(groups) - 1 > 0


@pytest.mark.parametrize("engine", ["MolSysMT", "LEaP"])
def test_construction_receipt_identifies_geometry(engine, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    if engine == "LEaP" and shutil.which("tleap") is None:
        pytest.skip("Amber LEaP is required for the external construction receipt.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    molsys, view = msm.build.build_peptide(
        "AceAlaNme", engine=engine, return_recorda=True
    )
    journal = recorda.inspect_operation(view.journal_path, view.operation_id)
    facts = journal.operations[0]["outputs"]["peptide_construction"]
    xyz = msm.pyunitwizard.get_value(molsys.structures.coordinates, to_unit="nm")
    assert (
        facts["coordinates_nm_sha256"]
        == sha256(xyz.astype("<f8").tobytes()).hexdigest()
    )
    assert facts["engine"] == engine and facts["minimized"] is False
    assert (facts["n_groups"], facts["n_atoms"], facts["n_bonds"]) == (3, 22, 21)
    if engine == "MolSysMT":
        assert facts["junction_counts"] == {"planar_amide": 2}
        assert facts["template_id"].startswith("dataset:molsysmt-peptide-builder:")
        assert facts["n_unlinked_neighbors"] == 0
        assert facts["minimum_nonbonded_heavy_distance_nm"] > 0.2
        assert (
            0.12
            < facts["minimum_nonbonded_distance_nm"]
            < facts["minimum_nonbonded_heavy_distance_nm"]
        )
    else:
        assert facts["recipe"] == "leaprc.protein.ff14SB"
        assert "junction_counts" not in facts


def test_missing_templates_cannot_claim_planar_placement(monkeypatch, tmp_path):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    module = importlib.import_module("molsysmt.build.build_peptide")
    monkeypatch.setattr(module, "_get_peptide_builder_templates", lambda: {})
    with pytest.warns(UserWarning) as caught:
        _, view = msm.build.build_peptide("AG", return_recorda=True)
    assert any("fallback topology" in str(w.message) for w in caught)
    facts = view.operations[0]["outputs"]["peptide_construction"]
    assert facts["junction_counts"] == {"steric_search": 1}
    assert facts["template_id"] is None
    if facts["minimum_nonbonded_heavy_distance_nm"] < 0.12:
        assert any("close heavy-atom contacts" in str(w.message) for w in caught)
