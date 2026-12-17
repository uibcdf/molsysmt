"""Guard the reduction of XML 12–6 tables to ordinary particle parameters."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt.third_party.openmm._particle_transfer import read_table

mm = pytest.importorskip("openmm")
value = msm.pyunitwizard.get_value


def _model(change=None):
    system = mm.System()
    nb = mm.NonbondedForce()
    lj = mm.CustomNonbondedForce("acoef(type1,type2)/r^12-bcoef(type1,type2)/r^6;")
    lj.addPerParticleParameter("type")
    # Unlike particles have mixed sigma 0.3 nm and epsilon 0.5 kJ/mol.
    for t in (1, 0, 1, 0):
        system.addParticle(12.0)
        nb.addParticle(0, 1, 0)
        lj.addParticle([t])
    nb.addException(1, 0, -0.01, 0.4, 0.01)
    lj.addExclusion(0, 2 if change == "exclusion" else 1)
    sigma = np.array([0.2, 0.3, 0.3, 0.4])
    epsilon = np.array([0.25, 0.5, 0.5, 1.0])
    a, b = 4 * epsilon * sigma**12, 4 * epsilon * sigma**6
    if change == "cross":
        a[1:3] *= 1.001
    elif change == "asymmetric":
        b[2] += 1e-6
    elif change == "repulsion_only":
        b[0] = 0
    elif change == "tiny_cross":
        a[:3] = b[:3] = 0
        a[1:3] = 1e-30
    elif change == "type":
        lj.setParticleParameters(1, [0.5])
    elif change == "double_count":
        nb.setParticleParameters(2, 0, 0.1, 0.2)
    elif change == "expression":
        lj.setEnergyFunction(lj.getEnergyFunction().replace("r^12", "r^10"))
    elif change == "subset":
        lj.addInteractionGroup({0}, {3})
    elif change == "cutoff":
        lj.setNonbondedMethod(lj.CutoffNonPeriodic)
    lj.addTabulatedFunction("bcoef", mm.Discrete2DFunction(2, 2, b))
    lj.addTabulatedFunction("acoef", mm.Discrete2DFunction(2, 2, a))
    system.addForce(nb)
    system.addForce(lj)
    return system


def test_recover_both_types_and_keep_the_independent_exception():
    original = _model()
    table, source = read_table(original, np.arange(4))
    assert source["tabulated_lj"]["n_types"] == 2
    assert source["tabulated_lj"]["n_inactive_types"] == 0
    np.testing.assert_allclose(
        value(table["sigma"], to_unit="nm"), [0.4, 0.2] * 2, atol=1e-15, rtol=0
    )
    np.testing.assert_allclose(
        value(table["epsilon"], to_unit="kJ/mol"), [1, 0.25] * 2, atol=1e-15, rtol=0
    )
    rebuilt = msm.third_party.openmm.build_system_from_particle_parameters(
        table, non_bonded_method="no cutoff"
    )
    nb = next(f for f in rebuilt.getForces() if isinstance(f, mm.NonbondedForce))
    assert nb.getExceptionParameters(0) == original.getForce(0).getExceptionParameters(
        0
    )


@pytest.mark.parametrize(
    "change",
    [
        "cross",
        "asymmetric",
        "repulsion_only",
        "tiny_cross",
        "type",
        "exclusion",
        "double_count",
        "expression",
        "subset",
        "cutoff",
    ],
)
def test_reject_partial_or_incompatible_pair_tables(change):
    with pytest.raises(StructuralInconsistencyError) as error:
        read_table(_model(change), np.arange(4))
    assert error.value.extra["transfer_reason"] == "unsupported_lj_table"


@pytest.mark.parametrize("change", ["custom", "global", "cmap"])
def test_reject_active_torsion_forces_and_global_parameters(change):
    model = _model()
    if change == "cmap":
        force = mm.CMAPTorsionForce()
        force.addMap(2, [0, 1, 2, 3])
        force.addTorsion(0, 0, 1, 2, 3, 1, 2, 3, 0)
    else:
        force = mm.CustomTorsionForce("theta^2")
        if change == "global":
            force.addGlobalParameter("scale", 1)
        else:
            force.addTorsion(0, 1, 2, 3, [])
    model.addForce(force)
    with pytest.raises(StructuralInconsistencyError) as error:
        read_table(model, np.arange(4))
    assert error.value.extra["transfer_reason"] == "unsupported_force"
