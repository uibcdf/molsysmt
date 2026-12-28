"""Check six constructors against the retained TIP3P water and its source cell."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    ArgumentError,
    NotCompatibleConversionError,
    NotImplementedMethodError,
)
from molsysmt.form import _dict_modules, load_converter

NATIVE, TOPOLOGY = "molsysmt.MolSys", "openmm.Topology"
SYSTEM, CONTEXT, SIMULATION = "openmm.System", "openmm.Context", "openmm.Simulation"
EDGES = {
    (source, target)
    for source in (NATIVE, TOPOLOGY)
    for target in (SYSTEM, CONTEXT, SIMULATION)
}
SELECTION = [5, 3, 4, 3]
CELL = np.array([[2.0, 0, 0], [0.2, 2.5, 0], [0.1, -0.1, 3.0]])
XYZ = np.array([[0.0, 0, 0], [0.09572, 0, 0], [-0.0239987, 0.0926627, 0]] * 2)
XYZ[3:] += [1, 1.2, 0.5]


@pytest.fixture
def waters():
    mm = pytest.importorskip("openmm")
    from openmm import app, unit

    top = app.Topology()
    for i, label in enumerate(("A", "B")):
        group = top.addResidue("HOH", top.addChain(label), str(11 + i))
        oxygen = top.addAtom("O", app.element.oxygen, group)
        for name in ("H1", "H2"):
            top.addBond(oxygen, top.addAtom(name, app.element.hydrogen, group))
    top.setPeriodicBoxVectors(tuple(mm.Vec3(*row) for row in CELL) * unit.nanometer)
    native = msm.convert(app.Modeller(top, XYZ.copy() * unit.nanometer), to_form=NATIVE)
    yield {TOPOLOGY: top, NATIVE: native}
    assert [atom.name for atom in top.atoms()] == ["O", "H1", "H2"] * 2
    np.testing.assert_array_equal(
        top.getPeriodicBoxVectors().value_in_unit(unit.nanometer), CELL
    )
    np.testing.assert_array_equal(
        puw.get_value(native.structures.coordinates, to_unit="nm"), XYZ[None]
    )
    assert native.topology.n_atoms == 6
    assert native.chemical_states.reference_chemical_state_index == 0


def _construct(item, target, *, public=True, selection=SELECTION, **kwargs):
    source = msm.get_form(item)
    if target != SYSTEM:
        kwargs.setdefault("platform", "Reference")
        if source == TOPOLOGY:
            kwargs.setdefault("coordinates", puw.quantity(XYZ[None] * 10, "angstrom"))
    kwargs.setdefault("water_model", "TIP3P")
    if public:
        return msm.convert(item, to_form=target, selection=selection, **kwargs)
    module = _dict_modules[source]
    adapter = load_converter(module, module._convert_to[target])
    return adapter(item, atom_indices=selection, **kwargs)


def _check_particles(system):
    import openmm as mm
    from openmm import unit as u

    assert system.getNumParticles() == system.getNumConstraints() == 3
    np.testing.assert_allclose(
        [system.getParticleMass(i).value_in_unit(u.dalton) for i in range(3)],
        [15.999, 1.008, 1.008],
        atol=0.001,
    )
    (nb,) = [f for f in system.getForces() if isinstance(f, mm.NonbondedForce)]
    parameters = [nb.getParticleParameters(i) for i in range(3)]
    np.testing.assert_allclose(
        [q.value_in_unit(u.elementary_charge) for q, _, _ in parameters],
        [-0.834, 0.417, 0.417],
    )
    assert parameters[0][1].value_in_unit(u.nanometer) == pytest.approx(0.31507524)
    np.testing.assert_allclose(
        [e.value_in_unit(u.kilojoule_per_mole) for _, _, e in parameters],
        [0.635968, 0, 0],
    )
    assert nb.getNumExceptions() == 3
    assert nb.getNonbondedMethod() == nb.NoCutoff
    np.testing.assert_allclose(
        [v.value_in_unit(u.nanometer) for v in system.getDefaultPeriodicBoxVectors()],
        CELL,
    )


@pytest.mark.parametrize("source,target", sorted(EDGES))
@pytest.mark.parametrize("public", [False, True])
def test_construct(waters, source, target, public):
    from openmm import unit as u

    settings = {}
    if target != SYSTEM:
        settings["temperature"] = "289 K"
        if target == SIMULATION:
            settings.update(collisions_rate="1.7/ps", integration_timestep="3 fs")
        else:
            settings.update(friction="1.7/ps", time_step="3 fs")
    result = _construct(waters[source], target, public=public, **settings)
    assert msm.get_form(result) == target
    if target == SYSTEM:
        _check_particles(result)
        return
    if target == SIMULATION:
        assert [
            (a.name, a.residue.id, a.residue.chain.id) for a in result.topology.atoms()
        ] == [(name, "12", "B") for name in ("O", "H1", "H2")]
    context = result.context if target == SIMULATION else result
    _check_particles(context.getSystem())
    assert context.getPlatform().getName() == "Reference"
    integrator = context.getIntegrator()
    assert integrator.getTemperature().value_in_unit(u.kelvin) == 289
    assert integrator.getFriction().value_in_unit(u.picosecond**-1) == pytest.approx(
        1.7
    )
    assert integrator.getStepSize().value_in_unit(u.picosecond) == pytest.approx(0.003)
    state = context.getState(getPositions=True)
    np.testing.assert_allclose(
        state.getPositions(asNumpy=True).value_in_unit(u.nanometer), XYZ[3:]
    )
    np.testing.assert_allclose(
        state.getPeriodicBoxVectors(asNumpy=True).value_in_unit(u.nanometer), CELL
    )
    context.setPositions(np.zeros((3, 3)) * u.nanometer)


@pytest.mark.parametrize("source,target", sorted(EDGES))
def test_reopen_construction(waters, source, target, tmp_path):
    recorda = pytest.importorskip("recorda")
    with recorda.session("construction", path=tmp_path / "construction.jsonl"):
        _, view = _construct(waters[source], target, return_recorda=True)
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    assert view == reopened
    (leg,) = reopened.operations[0]["outputs"]["conversion_path"]
    assert leg["openmm_inventory"]["source_atom_indices"] == [3, 4, 5]
    model = leg["openmm_parameterization"]
    assert model["n_particles"] == model["n_constraints"] == 3
    assert model["water_model"] == "TIP3P"
    if source == NATIVE:
        assert leg["chemical_state_projection"]["chemical_state_index"] == 0
    if target != SYSTEM:
        runtime = "openmm_context" if target == CONTEXT else "openmm_simulation"
        assert leg[runtime]["platform"] == "Reference"
        assert leg[runtime]["positions_supplied"] is True
        assert leg["openmm_integrator"] == {
            "integrator": "LangevinIntegrator",
            "temperature_K": 0.0,
            "friction_per_ps": 1.0,
            "time_step_ps": 0.001 if target == CONTEXT else 0.002,
        }


@pytest.mark.parametrize("public", [False, True])
def test_context_can_wait_for_positions_and_uses_configured_bath(
    waters, public, monkeypatch
):
    from openmm import unit

    monkeypatch.setitem(msm.configure.default_attribute, "temperature", "257 K")
    ctx = _construct(waters[TOPOLOGY], CONTEXT, coordinates=None, public=public)
    assert ctx.getIntegrator().getTemperature().value_in_unit(unit.kelvin) == 257
    msm.set(ctx, coordinates=puw.quantity(XYZ[None, 3:], "nm"))
    np.testing.assert_allclose(
        puw.get_value(msm.get(ctx, coordinates=True), to_unit="nm"), XYZ[None, 3:]
    )


def test_simulation_owns_full_topology_and_uses_first_companion(waters):
    from openmm import unit

    top = waters[TOPOLOGY]
    result = _construct(
        top,
        SIMULATION,
        selection="all",
        coordinates=puw.quantity(np.stack([XYZ + 0.1, XYZ]), "nm"),
    )
    assert result.topology is not top
    next(result.topology.atoms()).name = "changed"
    result.topology.setPeriodicBoxVectors(CELL * 2 * unit.nanometer)
    np.testing.assert_allclose(
        puw.get_value(msm.get(result, coordinates=True), to_unit="nm"), XYZ[None] + 0.1
    )


def test_first_selected_structure_supplies_coordinates_and_box(waters, tmp_path):
    recorda = pytest.importorskip("recorda")
    native = waters[NATIVE].copy()
    from molsysmt.native import Structures

    native.structures = Structures(
        coordinates=puw.quantity(np.stack([XYZ, XYZ + 0.2]), "nm"),
        box=puw.quantity(np.stack([CELL, CELL * 2]), "nm"),
    )
    with recorda.session("initial", path=tmp_path / "initial.jsonl"):
        result, view = _construct(
            native, SIMULATION, structure_indices=[1, 0, 1], return_recorda=True
        )
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["openmm_initial_pose"] == {"source": NATIVE, "structure_index": 1}
    np.testing.assert_allclose(
        puw.get_value(msm.get(result, coordinates=True), to_unit="nm"),
        XYZ[None, 3:] + 0.2,
    )
    np.testing.assert_allclose(
        puw.get_value(msm.get(result, box=True), to_unit="nm"), CELL[None] * 2
    )


@pytest.mark.parametrize("target", [CONTEXT, SIMULATION])
def test_gathered_companion_and_missing_atoms(waters, target):
    top = waters[TOPOLOGY]
    result = _construct(top, target, coordinates=puw.quantity(XYZ[None, 3:], "nm"))
    np.testing.assert_allclose(
        puw.get_value(msm.get(result, coordinates=True), to_unit="nm"), XYZ[None, 3:]
    )
    with pytest.raises(ArgumentError, match="retained atom"):
        _construct(top, target, coordinates=puw.quantity(XYZ[None, :2], "nm"))


def test_no_pose_is_not_a_simulation_and_two_poses_are_not_a_context(waters):
    with pytest.raises(NotCompatibleConversionError, match="coordinates"):
        _construct(waters[TOPOLOGY], SIMULATION, coordinates=None)
    with pytest.raises(ArgumentError, match="structure"):
        _construct(waters[NATIVE], SIMULATION, structure_indices=[])
    with pytest.raises(NotImplementedMethodError, match="multiple"):
        _construct(
            waters[TOPOLOGY],
            CONTEXT,
            coordinates=puw.quantity(np.stack([XYZ, XYZ]), "nm"),
        )


@pytest.mark.parametrize("with_box", [True, False])
@pytest.mark.parametrize("method", [None, "CutoffNonPeriodic"])
def test_cell_does_not_select_a_cutoff(waters, with_box, method):
    import openmm as mm

    top = msm.copy(waters[TOPOLOGY])
    if not with_box:
        msm.set(top, box=None)
        assert top.getPeriodicBoxVectors() is None
        assert not msm.has_attribute(top, "box")
    for public in (True, False):
        options = {} if method is None else {"non_bonded_method": method}
        system = _construct(top, SYSTEM, public=public, **options)
        (nb,) = [f for f in system.getForces() if isinstance(f, mm.NonbondedForce)]
        assert nb.getNonbondedMethod() == (
            nb.NoCutoff if method is None else nb.CutoffNonPeriodic
        )


def test_topology_cell_is_one_record_independent_of_inventory(waters):
    from molsysmt._private.smonitor import (
        NotImplementedIteratorError,
        NotWithThisFormError,
    )

    top = msm.copy(waters[TOPOLOGY])
    np.testing.assert_allclose(
        puw.get_value(msm.get(top, structure_indices=[0, 0], box=True), to_unit="nm"),
        np.stack([CELL, CELL]),
    )
    assert msm.get(top, structure_indices=[], box=True).shape == (0, 3, 3)
    with pytest.raises(ArgumentError):
        msm.get(top, structure_indices=[1], box=True)
    for rows in ([], [1], [0, 0]):
        with pytest.raises(ArgumentError):
            msm.set(top, structure_indices=rows, box=None)
    np.testing.assert_allclose(
        puw.get_value(msm.get(top, box=True), to_unit="nm"), CELL[None]
    )
    msm.set(top, structure_indices=[0], box=puw.quantity(CELL[None] * 20, "angstrom"))
    np.testing.assert_allclose(
        puw.get_value(msm.get(top, box=True), to_unit="nm"), CELL[None] * 2
    )
    with pytest.raises(NotImplementedIteratorError, match="openmm.Topology"):
        list(msm.Iterator(top, box=True))
    with pytest.raises(NotWithThisFormError):
        list(msm.Iterator(top, coordinates=True))


@pytest.mark.parametrize("target", [CONTEXT, SIMULATION])
def test_thermal_setting_is_snapshotted_with_the_pose(waters, target):
    from openmm import unit

    obj = _construct(waters[NATIVE], target, temperature="281 kelvin")
    ctx = obj if target == CONTEXT else obj.context
    iterator = msm.Iterator(
        obj, structure_indices=[0, 0], chunk=2, temperature=True, time=True
    )
    ctx.getIntegrator().setTemperature(276 * unit.kelvin)
    temperature, time = next(iterator)
    np.testing.assert_allclose(puw.get_value(temperature, to_unit="K"), [281.0, 281.0])
    np.testing.assert_allclose(puw.get_value(time, to_unit="ps"), [0.0, 0.0])
    np.testing.assert_allclose(
        puw.get_value(msm.get(obj, temperature=True), to_unit="K"), [276.0]
    )


@pytest.mark.parametrize("source,target", sorted(EDGES))
def test_construction_preflight_describes_the_destination(waters, source, target):
    opts = {}
    if source == TOPOLOGY and target == SIMULATION:
        opts["coordinates"] = puw.quantity(np.stack([XYZ, XYZ + 0.1]), "nm")
    _, report = _construct(waters[source], target, return_report=True, **opts)
    assert not report.is_exhaustive
    lost = {(issue.attribute, issue.scope) for issue in report.issues}
    for name in ("atom_name", "atom_id", "atom_type"):
        assert ((name, "topology") in lost) == (target != SIMULATION)
    assert (("coordinates", "structures") in lost) == (
        (source == NATIVE and target == SYSTEM)
        or (source == TOPOLOGY and target == SIMULATION)
    )
    assert ("box", "structures") not in lost
    if source == TOPOLOGY and target == SIMULATION:
        _, single = _construct(waters[source], target, return_report=True, strict=True)
        assert not single.is_lossy


def test_native_preflight_differentiates_stored_observations_and_first_pose(waters):
    from molsysmt.native import Structures

    obj = waters[NATIVE].copy()
    obj.structures = Structures(
        coordinates=puw.quantity(np.stack([XYZ, XYZ + 0.1]), "nm"),
        velocities=puw.quantity(np.stack([XYZ, XYZ + 0.1]), "nm/ps"),
        time=puw.quantity([0.0, 5.0], "ps"),
        box=puw.quantity(np.stack([CELL, CELL * 2]), "nm"),
    )
    for rows in ([1], [1, 0]):
        audit = msm.get_conversion_report(
            obj, to_form=SIMULATION, structure_indices=rows
        )
        dropped = {i.attribute for i in audit.issues if i.scope == "structures"}
        assert {"time", "velocities"} <= dropped
        assert ("coordinates" in dropped) == (len(rows) > 1)
        assert ("box" in dropped) == (len(rows) > 1)
        _, actual = _construct(
            obj, SIMULATION, selection="all", structure_indices=rows, return_report=True
        )
        assert audit == actual


def test_strict_construction_rejects_before_parameters_or_context(
    waters, monkeypatch, tmp_path
):
    import re

    from openmm import app

    recorda = pytest.importorskip("recorda")

    def unexpected(*args, **kwargs):
        pytest.fail("Parameterization started before strict preflight.")

    monkeypatch.setattr(app.ForceField, "createSystem", unexpected)
    path = tmp_path / "strict.jsonl"
    with recorda.session("strict", path=path):
        with pytest.raises(NotCompatibleConversionError, match="atom_name") as caught:
            _construct(waters[TOPOLOGY], CONTEXT, strict=True, return_recorda=True)
        oid = re.search(r"operation_id=([0-9a-f-]+)", str(caught.value.__notes__))[1]
    reopened = recorda.inspect_operation(path, oid)
    assert reopened.status == "failed"
    rejection = reopened.operations[0]["outputs"]["rejection"]
    assert rejection["reason"] == "strict_loss"
    assert rejection["target"] == CONTEXT
    assert rejection["source"] == TOPOLOGY
    assert set(rejection["fields"]) == {"atom_id", "atom_name", "atom_type"}


def test_state_validation_precedes_first_structure_projection(waters):
    from molsysmt.native import Structures

    obj = waters[NATIVE].copy()
    obj.structures = Structures(
        coordinates=puw.quantity(np.stack([XYZ, XYZ + 0.1]), "nm")
    )
    other = obj.chemical_states.append_state()
    msm.set(obj, structure_chemical_state_index=[0, other])
    with pytest.raises(
        msm.StructuralInconsistencyError, match="multiple chemical states"
    ):
        _construct(
            obj, SIMULATION, structure_indices=[0, 1], chemical_state="structure"
        )
    assert obj.chemical_states.reference_chemical_state_index == 0


def test_empty_system_rejected_before_creating_context(waters):
    import openmm as mm

    with pytest.raises(ArgumentError, match="at least one particle"):
        msm.convert(mm.System(), to_form=CONTEXT, platform="Reference")


def test_reopen_simulation_edit_preserves_the_live_axis(waters, tmp_path):
    recorda = pytest.importorskip("recorda")
    with recorda.session("edited", path=tmp_path / "edited.jsonl"):
        (simulation, report), built = _construct(
            waters[NATIVE],
            SIMULATION,
            return_report=True,
            return_recorda=True,
        )
        result, changed = msm.set(
            simulation,
            selection=[2, 0],
            structure_indices=[0],
            coordinates=puw.quantity(XYZ[None, [0, 1]], "nm"),
            return_recorda=True,
        )
    assert result is None
    creation = recorda.inspect_operation(built.journal_path, built.operation_id)
    preflight = creation.operations[0]["outputs"]["openmm_preflight"]
    assert preflight["fields"] == sorted({issue.attribute for issue in report.issues})
    edit = recorda.inspect_operation(changed.journal_path, changed.operation_id)
    outputs = edit.operations[0]["outputs"]
    assert outputs["selected_elements"] == {"atom": [2, 0]}
    assert outputs["structures"] == {"structure_indices": [0]}
    assert outputs["assignments"]["fields"]["coordinates"] == {
        "form": SIMULATION,
        "element": "atom",
    }
    np.testing.assert_allclose(
        puw.get_value(msm.get(simulation, coordinates=True), to_unit="nm"),
        XYZ[None, [1, 4, 0]],
    )
