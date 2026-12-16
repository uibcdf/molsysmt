"""Check native heavy-atom repair without requiring an external peptide builder."""

import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    StructuralAttributeDropWarning,
    UnassessedResidueWarning,
)


def test_add_hydrogens_molsysmt_MolSys_1():
    molsys = msm.build.build_peptide("AceHisThrNme")
    molsys = msm.remove(molsys, selection='atom_name in ["NE2", "CD2", "OG1"]')
    missing_heavy_atoms = msm.build.get_missing_heavy_atoms(molsys)
    with pytest.warns((UnassessedResidueWarning, StructuralAttributeDropWarning)):
        molsys = msm.build.add_missing_heavy_atoms(molsys)
    n_atoms = msm.get(
        molsys,
        element="atom",
        selection='atom_name in ["NE2", "CD2", "OG1"]',
        n_atoms=True,
    )

    assert {k: set(v) for k, v in missing_heavy_atoms.items()} == {
        1: {"NE2", "CD2"},
        2: {"OG1"},
    }
    assert n_atoms == 1
    assert msm.build.get_missing_heavy_atoms(molsys) == {1: ["CD2", "NE2"]}
