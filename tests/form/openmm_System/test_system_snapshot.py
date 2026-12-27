"""Compare static System snapshots and particle queries to OpenMM itself."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    ArgumentError,
    NotImplementedIteratorError,
    NotImplementedMethodError,
    NotWithThisFormError,
)

FORM = "openmm.System"
EDGES = {(FORM, FORM), (FORM, "openmm.Context")}
CELL_NM = np.array([[2.0, 0, 0], [0.12, 3.0, 0], [-0.21, 0.08, 4.0]])


@pytest.fixture
def system():
    mm = pytest.importorskip("openmm")
    item = mm.System()
    for mass in (12, 16, 1):
        item.addParticle(mass)
    item.addConstraint(1, 2, 0.102)
    terms = mm.HarmonicBondForce()
    terms.addBond(0, 1, 0.14, 500)
    terms.setForceGroup(4)
    item.addForce(terms)
    item.setDefaultPeriodicBoxVectors(*(mm.Vec3(*row) for row in CELL_NM))
    return item


@pytest.mark.parametrize("method", ["direct", "convert", "extract", "copy"])
def test_independent_snapshot_and_explicit_reuse(system, method):
    from openmm import XmlSerializer

    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    def run(**options):
        if method == "direct":
            return _execute_direct(FORM, FORM, system, **options)
        if method == "convert":
            return msm.convert(system, to_form=FORM, **options)
        return getattr(msm, method)(system, **options)

    original = XmlSerializer.serialize(system)
    snapshot = run()
    assert snapshot is not system
    assert XmlSerializer.serialize(snapshot) == original
    snapshot.setParticleMass(0, 13.0)
    snapshot.getForce(0).setBondParameters(0, 0, 1, 0.15, 100.0)
    snapshot.setConstraintParameters(0, 1, 2, 0.11)
    assert XmlSerializer.serialize(snapshot) != original
    assert XmlSerializer.serialize(system) == original
    if method != "copy":
        assert run(copy_if_all=False) is system
        with pytest.raises(NotImplementedMethodError):
            run(
                **({"atom_indices": [1]} if method == "direct" else {"selection": [1]}),
                copy_if_all=False,
            )
    assert XmlSerializer.serialize(system) == original


def test_particle_axes_and_default_box(system):
    from molsysmt.form import _dict_modules

    fields = {"n_atoms", "atom_index", "box"}
    assert {k for k, v in _dict_modules[FORM].attributes.items() if v} == fields
    assert all(msm.has_attribute(system, name) for name in fields)
    assert msm.get(system, n_atoms=True) == 3
    assert list(msm.get(system, atom_index=True)) == [0, 1, 2]
    with puw.context(standard_units=["angstrom", "ps", "radians"]):
        box = msm.get(system, box=True)
        np.testing.assert_allclose(puw.get_value(box), 10 * CELL_NM[None])
        result = msm.get(
            system,
            element="atom",
            selection=[2, 0, 2, 1],
            atom_index=True,
            n_atoms=True,
            box=True,
            output_type="dictionary",
        )
        assert list(result["atom_index"]) == [2, 0, 2, 1]
        assert result["n_atoms"] == 4
        np.testing.assert_allclose(
            puw.get_value(result["box"], to_unit="nm"), CELL_NM[None]
        )
    assert not system.usesPeriodicBoundaryConditions()


def test_default_box_is_a_single_record(system):
    repeated = msm.get(system, box=True, structure_indices=[0, 0])
    np.testing.assert_allclose(
        puw.get_value(repeated, to_unit="nm"), np.stack([CELL_NM, CELL_NM])
    )
    assert msm.get(system, box=True, structure_indices=[]).shape == (0, 3, 3)
    with pytest.raises(ArgumentError):
        msm.get(system, box=True, structure_indices=[1])


def test_public_read_only_and_traversal(system):
    from openmm import XmlSerializer

    before = XmlSerializer.serialize(system)
    with pytest.raises(NotWithThisFormError):
        msm.set(system, box=puw.quantity((2 * CELL_NM)[None], "nm"))
    assert XmlSerializer.serialize(system) == before
    rows = list(
        msm.Iterator(
            system, element="atom", atom_index=True, selection=[2, 0, 2, 1], chunk=3
        )
    )
    assert [list(row) for row in rows] == [[2, 0, 2], [1]]
    with pytest.raises(NotImplementedIteratorError, match="openmm.System"):
        list(msm.Iterator(system, box=True))
    with pytest.raises(NotWithThisFormError):
        list(msm.Iterator(system, coordinates=True))


@pytest.mark.parametrize("method", ["direct", "public"])
def test_context_uses_supplied_positions_in_particle_order(system, method):
    import openmm as mm

    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    before = mm.XmlSerializer.serialize(system)
    xyz = np.array([[[0.0, 0.0, 0.0], [1.6, 0.0, 0.0], [2.62, 0.0, 0.0]]])
    coordinates = puw.quantity(xyz.copy(), "angstrom")
    options = dict(
        platform="Reference",
        coordinates=coordinates,
        integrator=mm.VerletIntegrator(0.001),
    )
    if method == "direct":
        ctx = _execute_direct(FORM, "openmm.Context", system, **options)
    else:
        ctx = msm.convert(system, to_form="openmm.Context", **options)
    state = ctx.getState(getPositions=True, getEnergy=True)
    assert ctx.getPlatform().getName() == "Reference"
    assert mm.XmlSerializer.serialize(ctx.getSystem()) == before
    np.testing.assert_allclose(
        state.getPositions(asNumpy=True).value_in_unit(mm.unit.nanometer), xyz[0] * 0.1
    )
    np.testing.assert_allclose(
        state.getPeriodicBoxVectors(asNumpy=True).value_in_unit(mm.unit.nanometer),
        CELL_NM,
    )
    assert state.getPotentialEnergy().value_in_unit(
        mm.unit.kilojoule_per_mole
    ) == pytest.approx(0.5 * 500 * (0.16 - 0.14) ** 2)
    np.testing.assert_array_equal(puw.get_value(coordinates, to_unit="angstrom"), xyz)
    assert mm.XmlSerializer.serialize(system) == before


@pytest.mark.parametrize(
    "selection,shape",
    [
        ([1], None),
        ([1], (1, 1, 3)),
        ([2, 0, 1], (1, 3, 3)),
        ("all", (1, 2, 3)),
        ("all", (2, 3, 3)),
    ],
)
def test_invalid_context_input_does_not_consume_integrator(system, selection, shape):
    import openmm as mm

    integrator = mm.VerletIntegrator(0.001)
    coordinates = None if shape is None else puw.quantity(np.zeros(shape), "nm")
    with pytest.raises(
        (NotImplementedMethodError, ArgumentError),
        match="particles|coordinates|structures",
    ):
        msm.convert(
            system,
            to_form="openmm.Context",
            selection=selection,
            coordinates=coordinates,
            platform="Reference",
            integrator=integrator,
        )
    valid = msm.convert(
        system, to_form="openmm.Context", platform="Reference", integrator=integrator
    )
    assert valid.getSystem().getNumParticles() == 3


def test_recorda_distinguishes_copies_and_initialized_contexts(system, tmp_path):
    import openmm as mm

    recorda = pytest.importorskip("recorda")

    def receive(**kwargs):
        _, view = msm.convert(system, return_recorda=True, **kwargs)
        received = recorda.inspect_operation(view.journal_path, view.operation_id)
        assert view == received
        (leg,) = received.operations[0]["outputs"]["conversion_path"]
        return leg

    with recorda.session("system", path=tmp_path / "system.jsonl"):
        assert receive(to_form=FORM)["openmm_access"]["ownership"] == "independent_copy"
        assert (
            receive(to_form=FORM, copy_if_all=False)["openmm_access"]["ownership"]
            == "same_object"
        )
        for supplied in (False, True):
            xyz = puw.quantity(np.zeros((1, 3, 3)), "nm") if supplied else None
            result = receive(
                to_form="openmm.Context",
                coordinates=xyz,
                platform="Reference",
                integrator=mm.VerletIntegrator(0.001),
            )
            assert result["openmm_context"] == dict(
                openmm_version=mm.__version__,
                platform="Reference",
                integrator="VerletIntegrator",
                n_particles=3,
                particle_order="system",
                positions_supplied=supplied,
            )
