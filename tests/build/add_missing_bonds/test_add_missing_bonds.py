"""
Unit and regression test for the is solvate module of the molsysmt package on molsysmt MolSys molecular
systems.
"""

# Import package, test suite, and other packages as needed

import molsysmt as msm
from molsysmt import systems


def test_add_missing_bonds_molsysmt_MolSys_1():

    molsys = msm.convert(systems["T4 lysozyme L99A"]["t4_lysozyme_L99A.h5msm"])
    n_bonds_before = msm.get(molsys, n_bonds=True)
    molsys.chemical_states.remove_bonds("all", skip_digestion=True)
    msm.build.add_missing_bonds(molsys, in_place=True)
    n_bonds_after = msm.get(molsys, n_bonds=True)

    assert n_bonds_before == n_bonds_after


def test_add_missing_bonds_molsysmt_MolSys_2():

    molsys = msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"]
    molsys = msm.convert(molsys)
    bonded_atom_pairs = msm.get(molsys, bonded_atom_pairs=True)
    molsys.chemical_states.remove_bonds("all", skip_digestion=True)
    msm.build.add_missing_bonds(molsys, in_place=True)
    new_bonded_atom_pairs = msm.get(molsys, bonded_atom_pairs=True)

    assert new_bonded_atom_pairs == bonded_atom_pairs


def test_add_missing_bonds_molsysmt_MolSys_with_selection():

    molsys = msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"]
    molsys = msm.convert(molsys)
    molsys.chemical_states.remove_bonds("all", skip_digestion=True)

    new_molsys = msm.build.add_missing_bonds(
        molsys, selection="group_index==1", in_place=False
    )
    bonded_atom_pairs = msm.get(new_molsys, bonded_atom_pairs=True)

    assert msm.get(new_molsys, n_bonds=True) == 9
    assert [list(map(int, pair)) for pair in bonded_atom_pairs] == [
        [6, 7],
        [6, 8],
        [8, 9],
        [8, 10],
        [8, 14],
        [10, 11],
        [10, 12],
        [10, 13],
        [14, 15],
    ]
