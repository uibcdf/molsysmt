"""
Unit and regression test for the convert module of the molsysmt package.
"""

# Import package, test suite, and other packages as needed

import molsysmt as msm
from molsysmt import systems

# Whole systems (selection='all' and structure_indices='all')


def test_file_h5msm_to_molsysmt_MolSys():
    molsys = systems["T4 lysozyme L99A"]["t4_lysozyme_L99A.h5msm"]
    molsys = msm.convert(molsys, to_form="molsysmt.MolSys")
    assert "molsysmt.MolSys" == msm.get_form(molsys)


# Selection

## Multiple outputs
