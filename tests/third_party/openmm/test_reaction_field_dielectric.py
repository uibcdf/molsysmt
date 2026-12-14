"""Measure the effect of only the reaction-field setting on independent models."""

from importlib import import_module

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

mm = pytest.importorskip("openmm")
build = msm.third_party.openmm.build_parameterized_system
KEY = "reaction_field_dielectric"
CUTOFF = dict(non_bonded_method="CutoffNonPeriodic", cutoff_distance="1 nm")


@pytest.fixture(scope="module")
def peptide():
    original = msm.build.build_peptide("AceAlaNme")
    return msm.permute_atoms(
        original,
        [
            *msm.select(original, 'atom_type != "H"'),
            *msm.select(original, 'atom_type == "H"'),
        ],
    )


def _nonbonded(system):
    (force,) = [f for f in system.getForces() if isinstance(f, mm.NonbondedForce)]
    return force


def _effective(model):
    recipe = msm.molecular_mechanics.get_model_recipe(model["system"])
    (settings,) = recipe["effective"]["nonbonded"]
    return settings[KEY]


def _context(system, xyz):
    context = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    context.setPositions(xyz)
    return context


def _energy(context):
    return (
        context.getState(getEnergy=True)
        .getPotentialEnergy()
        .value_in_unit(mm.unit.kilojoules_per_mole)
    )


def test_default_parity_explicit_change_and_independence(
    peptide, monkeypatch, tmp_path
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    baseline = build(peptide, {}, **CUTOFF)
    original = mm.XmlSerializer.serialize(baseline["system"])
    default = _effective(baseline)
    assert default == pytest.approx(78.3)
    assert baseline["report"][KEY] == dict(
        requested=None, effective=default, applicable=True
    )
    explicit = build(peptide, {}, **CUTOFF, reaction_field_dielectric=default)
    assert explicit["report"][KEY]["requested"] == default
    assert mm.XmlSerializer.serialize(explicit["system"]) == original
    xyz = puw.get_value(baseline["coordinates"], to_unit="nm")[0]
    context = _context(baseline["system"], xyz)
    initial = _energy(context)
    changed, view = build(
        peptide, {}, **CUTOFF, reaction_field_dielectric=1.0, return_recorda=True
    )
    assert _effective(changed) == 1.0
    facts = recorda.inspect_operation(view.journal_path, view.operation_id).operations[
        0
    ]["outputs"]["openmm_parameterization"]
    assert (
        changed["report"][KEY]
        == facts[KEY]
        == dict(requested=1.0, effective=1.0, applicable=True)
    )
    for name in ("source_to_output_atom_indices", "output_to_source_atom_indices"):
        np.testing.assert_array_equal(
            changed["report"]["atom_map"][name], baseline["report"]["atom_map"][name]
        )
    np.testing.assert_array_equal(
        puw.get_value(changed["coordinates"], to_unit="nm")[0], xyz
    )
    assert _energy(_context(changed["system"], xyz)) != pytest.approx(
        initial, abs=1.0e-7
    )
    assert _energy(context) == initial
    assert mm.XmlSerializer.serialize(baseline["system"]) == original
    # Restoring that single number must restore every serialized particle, exception and force.
    restored = mm.XmlSerializer.deserialize(
        mm.XmlSerializer.serialize(changed["system"])
    )
    _nonbonded(restored).setReactionFieldDielectric(default)
    assert mm.XmlSerializer.serialize(restored) == original


@pytest.mark.parametrize("charge", [-1.0, 0.0])
def test_isolated_pair_inside_cutoff(peptide, charge):
    def energy(dielectric):
        model = build(peptide, {}, **CUTOFF, reaction_field_dielectric=dielectric)
        force = mm.XmlSerializer.deserialize(
            mm.XmlSerializer.serialize(_nonbonded(model["system"]))
        )
        # Keep two non-exception particles at fixed distance and turn off all other interactions.
        last = force.getNumParticles() - 1
        for i in range(last + 1):
            force.setParticleParameters(
                i,
                1.0 if i == 0 else charge if i == last else 0.0,
                0.31,
                0.5 if i in (0, last) else 0.0,
            )
        for i in range(force.getNumExceptions()):
            a, b, *_ = force.getExceptionParameters(i)
            assert {a, b} != {0, last}
            force.setExceptionParameters(i, a, b, 0.0, 0.31, 0.0)
        system = mm.System()
        for _ in range(last + 1):
            system.addParticle(12.0)
        system.addForce(force)
        xyz = np.zeros((last + 1, 3))
        xyz[1:last, 1] = np.arange(1, last) * 2.0
        xyz[last, 0] = 0.5
        return _energy(_context(system, xyz))

    delta = energy(78.3) - energy(1.0)
    # ReferenceLJCoulombIxn, r=0.5 nm, cutoff=1 nm. The LJ contribution cancels.
    expected = (
        138.93545764438
        * charge
        * ((78.3 - 1) / (2 * 78.3 + 1) * 0.5**2 - 3 * 78.3 / (2 * 78.3 + 1) + 1)
    )
    assert delta == pytest.approx(expected, abs=1e-8)


def test_periodic_and_incompatible_recipes(peptide):
    boxed = msm.copy(peptide)
    msm.set(boxed, box=puw.quantity(np.eye(3)[None] * 4, "nm"))
    model = build(
        boxed, {}, non_bonded_method="CutoffPeriodic", reaction_field_dielectric=2
    )
    assert _effective(model) == 2
    assert build(peptide, {})["report"][KEY] == dict(
        requested=None, effective=None, applicable=False
    )
    for options in [
        {},
        {"non_bonded_method": "PME"},
        {**CUTOFF, "implicit_solvent": "OBC2"},
    ]:
        with pytest.raises(ArgumentError, match="reaction-field"):
            build(boxed, {}, reaction_field_dielectric=1.0, **options)


@pytest.mark.parametrize(
    "bad",
    [
        0,
        -1,
        True,
        np.bool_(True),
        np.nan,
        np.inf,
        "1.0",
        [1.0],
        puw.quantity(1.0, "nm"),
    ],
)
def test_invalid_values(peptide, bad):
    with pytest.raises(ArgumentError):
        build(peptide, {}, **CUTOFF, reaction_field_dielectric=bad)


@pytest.mark.parametrize("count", [0, 2])
def test_missing_or_ambiguous_force(peptide, monkeypatch, count):
    module = import_module("molsysmt.form.openmm_Topology.to_openmm_System")

    def stub(topology, **kwargs):
        system = mm.System()
        for _ in topology.atoms():
            system.addParticle(12.0)
        for _ in range(count):
            force = mm.NonbondedForce()
            force.setNonbondedMethod(force.CutoffNonPeriodic)
            system.addForce(force)
        return system

    monkeypatch.setattr(module, "_parameterize_topology", stub)
    with pytest.raises(ArgumentError, match="single standard"):
        build(peptide, {}, **CUTOFF, reaction_field_dielectric=1.0)


def test_ignored_setting_fails(peptide, monkeypatch):
    monkeypatch.setattr(
        mm.NonbondedForce, "setReactionFieldDielectric", lambda *args: None
    )
    with pytest.raises(StructuralInconsistencyError, match="did not apply"):
        build(peptide, {}, **CUTOFF, reaction_field_dielectric=1.0)
