"""Live control keeps all other terms and the physical state unchanged."""

import json

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt.native import Structures
from molsysmt.third_party.openmm import forces

mm = pytest.importorskip("openmm")
app = pytest.importorskip("openmm.app")

build = forces.build_position_restraint
update = forces.set_restraint_scale
q = puw.quantity
MAP = [3, 0, 1, 4, 2]


def _source():
    return Structures(
        coordinates=q(np.array([np.ones((5, 3)), np.zeros((5, 3))]), "nm")
    )


def _pin(
    name="head",
    normal=(0, 0, 2),
    selection=(0,),
    group=1,
    k="200 kJ/mol/nm**2",
    **kwargs,
):
    return build(
        _source(),
        5,
        k,
        name,
        selection=selection,
        normal_vector=normal,
        pbc=True,
        atom_to_particle=MAP,
        force_group=group,
        structure_index=1,
        return_report=True,
        **kwargs,
    )


def _torsion(**kwargs):
    return forces.build_dihedral_restraint(
        _source(),
        5,
        [[0, 1, 2, 3], [1, 2, 3, 4]],
        q([15.0, -120.0], "deg"),
        potential="wrapped_harmonic",
        half_widths=q([0.0, 2.5], "deg"),
        stiffness="20 kJ/mol/rad**2",
        atom_to_particle=MAP,
        pbc=True,
        force_group=4,
        return_report=True,
        scale_parameter="torsions",
        **kwargs,
    )


def _live(*restraints, simulation=False):
    system = mm.System()
    for _ in range(5):
        system.addParticle(12.0)
    for item in restraints:
        system.addForce(item["force"])
    # Independent, unrelated physical term.
    spring = mm.HarmonicBondForce()
    spring.addBond(0, 4, 0.05, 80)
    spring.setForceGroup(5)
    system.addForce(spring)
    args = (
        system,
        mm.VerletIntegrator(0.001),
        mm.Platform.getPlatformByName("Reference"),
    )
    live = app.Simulation(app.Topology(), *args) if simulation else mm.Context(*args)
    ctx = live.context if simulation else live
    ctx.setPeriodicBoxVectors([2, 0, 0], [0, 2, 0], [0, 0, 2])
    ctx.setPositions(
        [
            [0.2, 0, 0],
            [0.04, 0.11, 0.02],
            [0.02, 0.01, 0.1],
            [0.15, 0, 1.9],
            [0.08, 0.22, 0.07],
        ]
    )
    ctx.setVelocities(np.arange(15).reshape(5, 3) / 20)
    ctx.setTime(1.25)
    ctx.setStepCount(32)
    return live, ctx


def _observables(ctx):
    energy, force = [], []
    for group in range(1, 6):
        state = ctx.getState(energy=True, forces=True, groups={group})
        energy.append(
            state.getPotentialEnergy().value_in_unit(mm.unit.kilojoule_per_mole)
        )
        force.append(
            state.getForces(asNumpy=True).value_in_unit(
                mm.unit.kilojoule_per_mole / mm.unit.nanometer
            )
        )
    return np.array(energy), np.array(force)


def _physical(ctx):
    state = ctx.getState(positions=True, velocities=True)
    return [
        state.getPositions(asNumpy=True),
        state.getVelocities(asNumpy=True),
        state.getPeriodicBoxVectors(asNumpy=True),
        state.getTime(),
        state.getStepCount(),
    ]


@pytest.mark.parametrize("simulation", [False, True])
def test_independent_controls_and_checkpoint(simulation):
    items = [
        _pin(),
        _pin("protein", None, [1], 2, k="100 kJ/mol/nm**2"),
        _pin("second_plane", [3, 0, 0], [0], 3, k="0.5 kJ/mol/angstrom**2"),
        _torsion(),
    ]
    for item in items:
        json.dumps(item["report"], allow_nan=False)
    live, ctx = _live(*items, simulation=simulation)
    base_energy, base_force = _observables(ctx)
    assert base_energy[:3] == pytest.approx([1.0, 2.0, 0.5625])
    assert np.all(base_energy > 0) and np.isfinite(base_force).all()
    np.testing.assert_allclose(base_force[0, 3], [0, 0, 20])
    np.testing.assert_allclose(base_force[2, 3], [-7.5, 0, 0])
    checkpoint = ctx.createCheckpoint()
    physical = _physical(ctx)
    system_xml = mm.XmlSerializer.serialize(ctx.getSystem())
    for index, item in enumerate(items):
        previous = 1.0
        for level in (0.25, 0.0, 1.0):
            out = update(live, item, q(level, "dimensionless"))
            assert out["previous_scale"] == previous and out["scale"] == level
            assert out["force_index"] == index and out["force_group"] == index + 1
            assert ctx.getParameter(out["scale_parameter"]) == level
            previous = level
            actual_energy, actual_force = _observables(ctx)
            factors = np.ones(5)
            factors[index] = level
            np.testing.assert_allclose(actual_energy, base_energy * factors, atol=1e-13)
            np.testing.assert_allclose(
                actual_force, base_force * factors[:, None, None], atol=1e-12
            )
    for original, current in zip(physical, _physical(ctx), strict=True):
        assert np.all(original == current)
    assert mm.XmlSerializer.serialize(ctx.getSystem()) == system_xml
    for item in items:
        update(ctx, item, 0)
    ctx.loadCheckpoint(checkpoint)
    np.testing.assert_array_equal(_observables(ctx)[0], base_energy)
    np.testing.assert_array_equal(_observables(ctx)[1], base_force)


def test_position_report_keeps_ordered_anchors_and_units():
    xyz = np.arange(30.0).reshape(2, 5, 3)
    src = Structures(coordinates=q(xyz, "angstrom"))
    result = build(
        src,
        6,
        "1 kcal/mol/angstrom**2",
        "pins",
        selection=[3, 1],
        structure_index=1,
        atom_to_particle=[-1, 3, 1, 5, 2],
        return_report=True,
    )
    data = result["report"]
    assert data["force_constant_kj_mol_nm2"] == pytest.approx(418.4)
    assert data["source_atom_indices"] == [3, 1] and data["particle_indices"] == [5, 3]
    np.testing.assert_allclose(data["reference_positions_nm"], xyz[1, [3, 1]] / 10)
    assert not data["pbc"] and data["normal_vector"] is None
    for term, particle in enumerate([5, 3]):
        i, values = result["force"].getParticleParameters(term)
        assert i == particle
        np.testing.assert_allclose(values[:3], xyz[1, [3, 1][term]] / 10)


def test_wrong_system_force_and_changed_last_term_do_not_write():
    plane, torsion = _pin(), _torsion()
    _, ctx = _live(plane, torsion)
    foreign = _pin()
    other, _ = _live(foreign)
    for wrong in (
        foreign,
        dict(force=torsion["force"], report=plane["report"]),
        {},
        {"force": None, "report": plane["report"]},
    ):
        with pytest.raises(msm.ArgumentError):
            update(ctx, wrong, 0.1)
    assert other.getParameter("msm_scale_head") == 1
    force = torsion["force"]
    *indices, parameters = force.getTorsionParameters(1)
    force.setTorsionParameters(1, *indices, [*parameters[:2], 17])
    with pytest.raises(msm.ArgumentError, match="terms"):
        update(ctx, torsion, 0.5)
    assert dict(ctx.getParameters()) == {
        "msm_scale_head": 1.0,
        "msm_scale_torsions": 1.0,
    }


def test_refuse_shared_parameter_and_invalid_scales():
    first = _pin()
    second = _pin(group=2, selection=[1])
    _, ctx = _live(first, second)
    with pytest.raises(msm.ArgumentError, match="shares"):
        update(ctx, first, 0)
    assert ctx.getParameter("msm_scale_head") == 1
    unique = _pin("single")
    _, ctx = _live(unique)
    for scale in (-1.0, q(1.0, "nm"), q(0.2, "rad"), np.nan, np.inf, False, [1.0]):
        with pytest.raises(msm.ArgumentError):
            update(ctx, unique, scale)
        assert ctx.getParameter("msm_scale_single") == 1


@pytest.mark.parametrize(
    "change",
    [
        dict(scale_parameter="k;other"),
        dict(scale_parameter=None),
        dict(force_constant="1 nm"),
        dict(force_constant="-1 kJ/mol/nm**2"),
        dict(normal_vector=[0, 0, 0]),
        dict(normal_vector=[0, np.inf, 1]),
        dict(normal_vector=q([1, 0, 0], "nm")),
        dict(structure_index=2),
        dict(selection=[1, 1]),
        dict(selection=[False, 1]),
        dict(atom_to_particle=[0, 1, 1, 3, 4]),
        dict(atom_to_particle=[-1, 1, 2, 3, 4]),
        dict(atom_to_particle=[0, 1, 2, 3, 5]),
        dict(atom_to_particle=[0, 1]),
    ],
)
def test_invalid_position_control(change):
    params = dict(
        scale_parameter="head", force_constant="100 kJ/mol/nm**2", selection=[0]
    )
    params.update(change)
    with pytest.raises(msm.ArgumentError):
        build(_source(), 5, **params)


def test_restraint_recorda_reopens_accepted_and_rejected_calls(tmp_path):
    recorda = pytest.importorskip("recorda")
    path = tmp_path / "events"
    with recorda.session("restraints", path=path):
        plane, pview = _pin(return_recorda=True)
        torsion, tview = _torsion(return_recorda=True)
        _, ctx = _live(plane, torsion)
        result, view = update(ctx, plane, 0.25, return_recorda=True)
        with pytest.raises(msm.ArgumentError):
            update(ctx, _pin("other"), 0.0, return_recorda=True)

    def inspect(ref, key):
        return recorda.inspect_operation(path, ref.operation_id).operations[0][
            "outputs"
        ][key]

    assert inspect(pview, "position_restraint")["particle_indices"] == [3]
    assert (
        inspect(tview, "dihedral_restraint")["scale_parameter"] == "msm_scale_torsions"
    )
    assert inspect(view, "restraint_scale")["force_sha256"] == result["force_sha256"]
    assert inspect(view, "restraint_scale")["scale"] == 0.25


def test_failure_after_engine_write_restores_live_scale(monkeypatch):
    plane = _pin()
    _, ctx = _live(plane)
    update(ctx, plane, 0.75)
    original = mm.Context.setParameter

    def write_then_raise(self, name, value):
        original(self, name, value)
        if value == 0.25:
            raise RuntimeError("Test interruption after writing")

    monkeypatch.setattr(mm.Context, "setParameter", write_then_raise)
    with pytest.raises(RuntimeError, match="Test interruption"):
        update(ctx, plane, 0.25)
    assert ctx.getParameter("msm_scale_head") == 0.75


def test_reject_unscaled_force_and_bound_recorda_output(tmp_path):
    recorda = pytest.importorskip("recorda")
    unscaled = forces.build_dihedral_restraint(
        _source(), 5, [[0, 1, 2, 3]], "60 degrees", "2 kJ/mol", return_report=True
    )
    _, ctx = _live(unscaled)
    with pytest.raises(msm.ArgumentError, match="scale"):
        update(ctx, unscaled, 2)
    with pytest.raises(msm.ArgumentError):
        forces.build_dihedral_restraint(
            _source(),
            5,
            [[0, 1, 2, 3]],
            "60 degrees",
            "2 kJ/mol",
            scale_parameter="head",
        )
    source = Structures(coordinates=q(np.zeros((1, 33, 3)), "nm"))
    with recorda.session("many", path=tmp_path / "many"):
        result, view = build(
            source,
            33,
            "20 kJ/mol/nm**2",
            "large",
            return_recorda=True,
            return_report=True,
        )
    facts = view.operations[0]["outputs"]["position_restraint"]
    assert len(result["report"]["particle_indices"]) == 33
    assert facts["n_terms"] == 33 and not facts["terms_included"]
    assert len(facts["source_indices_sha256"]) == 64
    assert "reference_positions_nm" not in facts
