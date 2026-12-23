"""Test the legacy build route against the bundled structure."""

import molsysmt as msm


def test_get_disulfide_bonds():
    molsys = msm.convert(msm.systems["PETase"]["5xjh.pdb"])

    dsbonds1 = msm.build.get_disulfide_bonds(molsys, max_bond_length="2.05 angstroms")
    dsbonds2 = msm.build.get_disulfide_bonds(molsys, max_bond_length=None)

    assert [[1782, 1907]] == dsbonds1
    assert [[1782, 1907]] == dsbonds2
