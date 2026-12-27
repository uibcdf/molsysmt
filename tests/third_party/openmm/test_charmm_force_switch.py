"""Cross-check switched CHARMM36 forces with direct forces and integrated energies."""

from copy import deepcopy

import numpy as np
import pytest
from scipy.integrate import quad

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

mm = pytest.importorskip("openmm")
app = pytest.importorskip("openmm.app")
unit = mm.unit

adapter = msm.third_party.openmm
OPTIONS = dict(
    forcefield="CHARMM36",
    water_model="TIP3P",
    non_bonded_method="PME",
    cutoff_distance="1.2 nm",
    rigid_water=True,
)
SWITCH = dict(lennard_jones_switch="charmm_force", switch_distance="10 angstrom")


@pytest.fixture(scope="module")
def prepared():
    top = app.Topology()
    chain = top.addChain("A")
    residue = top.addResidue("BUTA", chain)
    cs = [top.addAtom(f"C{i}", app.element.carbon, residue) for i in range(1, 5)]
    for a, b in zip(cs[:-1], cs[1:], strict=True):
        top.addBond(a, b)
    for i, (carbon, n) in enumerate(zip(cs, [3, 2, 2, 3], strict=True), 1):
        for j in range(1, n + 1):
            h = top.addAtom(f"H{i}{j}", app.element.hydrogen, residue)
            top.addBond(carbon, h)
    for name, element in [
        ("POT", app.element.potassium),
        ("CLA", app.element.chlorine),
        ("POT", app.element.potassium),
    ]:
        top.addAtom(name, element, top.addResidue(name, chain))
    top.setUnitCellDimensions(mm.Vec3(5, 5, 5) * unit.nanometer)
    x = msm.convert(top)
    coords = msm.pyunitwizard.quantity(
        np.random.default_rng(85).uniform(0, 3, (1, 17, 3)), "nm"
    )
    msm.set(x, coordinates=coords)
    msm.set(x, box=msm.pyunitwizard.quantity(np.eye(3)[None] * 5, "nm"))
    return x


@pytest.fixture(scope="module")
def models(prepared):
    baseline = adapter.build_parameterized_system(prepared, {0: "BUTA"}, **OPTIONS)
    changed = adapter.build_parameterized_system(
        prepared, {0: "BUTA"}, **OPTIONS, **SWITCH
    )
    return baseline, changed


def _forces(model):
    return {f.getName(): f for f in model["system"].getForces()}


def _radial_force(r, sigma, epsilon):
    # Independent CHARMM force taper. The production code evaluates a potential.
    if r >= 1.2:
        return 0.0

    def taper(n):
        return 1.0 if r <= 1 else (1.2**n - r**n) / (1.2**n - 1)

    return (
        24
        * epsilon
        / r
        * (2 * (sigma / r) ** 12 * taper(6) - (sigma / r) ** 6 * taper(3))
    )


def _radial_check(force, pair, sigma, epsilon):
    system = mm.System()
    for _ in range(17):
        system.addParticle(12)
    system.setDefaultPeriodicBoxVectors(*np.diag([5.0, 5.0, 5.0]))
    system.addForce(force)
    ctx = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    xyz = np.random.default_rng(87).uniform(0, 3, (17, 3))
    a, b = pair
    xyz[a] = 0
    for r in [0.4, 0.9, 0.999999, 1.0, 1.000001, 1.1, 1.199999, 1.2, 1.200001, 1.4]:
        xyz[b] = [r, 0, 0]
        ctx.setPositions(xyz)
        state = ctx.getState(energy=True, forces=True)
        measured = state.getPotentialEnergy().value_in_unit(unit.kilojoule_per_mole)
        forces = state.getForces(asNumpy=True).value_in_unit(
            unit.kilojoule_per_mole / unit.nanometer
        )
        expected = np.zeros_like(xyz)
        expected[b, 0] = _radial_force(r, sigma, epsilon)
        expected[a, 0] = -expected[b, 0]
        integral = (
            0
            if r >= 1.2
            else quad(
                _radial_force,
                r,
                1.2,
                args=(sigma, epsilon),
                points=[1.0] if r < 1 else [],
                epsabs=1e-14,
            )[0]
        )
        assert measured == pytest.approx(integral, abs=1e-12, rel=1e-11)
        np.testing.assert_allclose(forces, expected, atol=1e-11, rtol=1e-11)


@pytest.mark.parametrize(
    "pair,sigma,epsilon",
    [
        # The independent XML constants are POT/POT and the explicit POT/CLA NBFIX override.
        ((14, 16), 0.3142645228240047, 0.364008),
        ((14, 15), 0.3635757668730725, 0.477963424),
        ((0, 1), 1.0, 0.0),  # bonded
        ((0, 3), 1.0, 0.0),  # 1-4 excluded from regular pairs
    ],
)
def test_regular_pairs_and_exclusions(models, pair, sigma, epsilon):
    force = deepcopy(_forces(models[1])["LennardJones"])
    force.addInteractionGroup({pair[0]}, {pair[1]})
    _radial_check(force, pair, sigma, epsilon)


def test_special_override_and_outer_cutoff(models):
    original = _forces(models[0])["LennardJones14"]
    force = deepcopy(_forces(models[1])["LennardJones14"])
    found = []
    for i in range(original.getNumBonds()):
        a, b, (sigma, epsilon) = original.getBondParameters(i)
        if {a, b} == {0, 3}:
            found.append(((a, b), sigma, epsilon))
        else:
            force.setBondParameters(i, a, b, [sigma, 0.0])
    ((pair, sigma, epsilon),) = found
    assert epsilon > 0 and sigma > 0
    _radial_check(force, pair, sigma, epsilon)


def test_only_the_two_lj_expressions_change(prepared, models):
    baseline, switched = models
    for model in models:
        assert (
            adapter.verify_parameterized_system(prepared, model)["status"] == "verified"
        )
    assert "lennard_jones_switch" not in baseline["report"]
    facts = switched["report"]["lennard_jones_switch"]
    assert facts["switch_distance_nm"] == pytest.approx(1)
    assert facts["cutoff_distance_nm"] == 1.2
    assert not facts["dispersion_correction"] and not facts["long_range_correction"]
    assert facts["n_exclusions"] == 64 and facts["n_special_pairs"] == 27
    for key in ("source_to_output_atom_indices", "output_to_source_atom_indices"):
        np.testing.assert_array_equal(
            baseline["report"]["atom_map"][key], switched["report"]["atom_map"][key]
        )
    # All electrostatics, exclusions, override tables, LJ14 pairs, masses, maps,
    # constraints and the box must agree after restoring only those expressions.
    restored = deepcopy(switched["system"])
    for f in restored.getForces():
        if f.getName() in ("LennardJones", "LennardJones14"):
            previous = _forces(baseline)[f.getName()].getEnergyFunction()
            assert f.getEnergyFunction() != previous
            f.setEnergyFunction(previous)
    assert mm.XmlSerializer.serialize(restored) == mm.XmlSerializer.serialize(
        baseline["system"]
    )
    for name in ("LennardJones", "LennardJones14"):
        mutated = dict(switched, system=deepcopy(switched["system"]))
        _forces(mutated)[name].setEnergyFunction("0")
        assert (
            adapter.verify_parameterized_system(prepared, mutated)["reason"]
            == "changed_system"
        )
    mutated = dict(switched, report=deepcopy(switched["report"]))
    mutated["report"]["lennard_jones_switch"]["switch_distance_nm"] = 0.9
    assert (
        adapter.verify_parameterized_system(prepared, mutated)["reason"]
        == "changed_recipe"
    )


def test_recorda_and_unbonded_ions(prepared, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    ions = msm.extract(prepared, selection=[14, 15])
    model, receipt = adapter.build_parameterized_system(
        ions, {}, **OPTIONS, **SWITCH, return_recorda=True
    )
    facts = model["report"]["lennard_jones_switch"]
    assert facts["special_force"] is None and facts["n_special_pairs"] == 0
    view = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    assert (
        view.operations[0]["outputs"]["openmm_parameterization"]["lennard_jones_switch"]
        == facts
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"switch_distance": None},
        {"switch_distance": "-1 nm"},
        {"switch_distance": "0 nm"},
        {"switch_distance": "1.2 nm"},
        {"switch_distance": "1.3 nm"},
        {"switch_distance": "1 ps"},
        {"switch_distance": msm.pyunitwizard.quantity([1.0], "nm")},
        {"switch_distance": msm.pyunitwizard.quantity(np.nan, "nm")},
        {"cutoff_distance": None},
        {"cutoff_distance": "1 nm"},
        {"water_model": "TIP5P"},
        {"forcefield": "AMBER14"},
        {"non_bonded_method": "CutoffPeriodic"},
        {"parameter_files": ["untrusted.xml"]},
        {"lennard_jones_switch": None},
        {"lennard_jones_switch": "other"},
        {"lennard_jones_switch": True},
    ],
)
def test_reject_ambiguous_options(prepared, changes):
    with pytest.raises(ArgumentError):
        adapter.build_parameterized_system(
            prepared, {0: "BUTA"}, **(OPTIONS | SWITCH | changes)
        )


def test_reject_mixed_lj_layout_before_any_edits(models):
    from molsysmt.third_party.openmm._charmm_switch import apply_force_switch

    system = deepcopy(models[0]["system"])
    standard = next(f for f in system.getForces() if isinstance(f, mm.NonbondedForce))
    q, sigma, _ = standard.getParticleParameters(0)
    standard.setParticleParameters(0, q, sigma, 0.1)
    before = mm.XmlSerializer.serialize(system)
    with pytest.raises(StructuralInconsistencyError, match="electrostatic"):
        apply_force_switch(system, (1.0, 1.2))
    assert mm.XmlSerializer.serialize(system) == before
