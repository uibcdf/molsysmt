"""Analytic checks for a mapped charge sum with a charged extra site."""

import pytest

import molsysmt as msm
from molsysmt.native import MolSys


@pytest.mark.parametrize(
    "extra_e, expected_total_e, expected_residual_e, status",
    [(-0.25, 1.0, 0.0, "consistent"), (-0.375, 0.875, -0.125, "mismatch")],
)
def test_two_mapped_atoms_and_extra_site(
    extra_e, expected_total_e, expected_residual_e, status, float64_kernel_atol
):
    # The two mapped charges are 3/4 e and 1/2 e. The independent
    # chemical inventory requires +1 e, leaving -1/4 e for the extra site.
    molsys = MolSys(n_atoms=2)
    msm.set(molsys, formal_charge=[1, 0], partial_charge=[1.0, 0.0])
    q = msm.pyunitwizard.quantity
    msm.set(
        molsys,
        particle_parameters={
            "atom_to_particle": [2, 0],
            "mass": q([1.0, 0.0, 16.0], "Da"),
            "charge": q([0.5, extra_e, 0.75], "elementary_charge"),
            "sigma": q([0.0, 0.0, 0.3], "nm"),
            "epsilon": q([0.0, 0.0, 0.5], "kJ/mol"),
        },
    )
    report = msm.molecular_mechanics.check_particle_charge(
        molsys, charge_convention="formal", charge_tolerance=float64_kernel_atol
    )
    assert report["status"] == status
    assert report["total_charge_e"] == pytest.approx(
        expected_total_e, abs=float64_kernel_atol, rel=0
    )
    assert report["expected_charge_e"] == 1.0
    assert report["residual_e"] == pytest.approx(
        expected_residual_e, abs=float64_kernel_atol, rel=0
    )
