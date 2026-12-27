"""Check the two-particle trajectory used in the public unwrapping tutorial."""

import numpy as np

import molsysmt as msm


def test_lj_unwrap_recovers_displacements():
    item = msm.systems["two LJ particles"]["traj_two_lj_particles.h5msm"]
    molsys = msm.convert(item, to_form="molsysmt.StructuresDict")
    wrapped = msm.pbc.wrap_to_pbc(molsys)
    unwrapped = msm.pbc.unwrap(wrapped)
    original, recovered = (
        msm.pyunitwizard.get_value(system["coordinates"], to_unit="nm")
        for system in (molsys, unwrapped)
    )
    # Unwrapping retains the initial image of each particle.
    assert original.shape == (20000, 2, 3)
    np.testing.assert_allclose(
        recovered - recovered[:1], original - original[:1], atol=1e-12
    )
