"""Separate physical charge, empirical scores and provisional area conventions."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import StructuralInconsistencyError


def _read(view):
    import recorda

    return recorda.inspect_operation(view.journal_path, view.operation_id).operations[
        0
    ]["outputs"]


def _groups():
    builder = msm.MolSysBuilder()
    for name in ("ASN", "GLN", "ARG", "ASP"):
        builder.add_group(
            [builder.add_atom(atom_name="CA", atom_type="C")], group_name=name
        )
    return builder.build()


@pytest.mark.parametrize(
    "tool,definition,interpretation,unit_status",
    [
        ("get_charge", "collantes", "collantes_eci", "compatibility_wrapper"),
        ("get_charge", "physical_pH7", "reference_charge", "physical"),
        ("get_surface_area", "collantes", "collantes_isa", "provisional"),
    ],
)
def test_recorda_distinguishes_reference_semantics(
    tool, definition, interpretation, unit_status, tmp_path, monkeypatch
):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    fn = getattr(msm.physchem, tool)
    selected = [1, 0, 1, 3]
    original = _groups()
    expected = fn(original, definition=definition, selection=selected)
    actual, view = fn(
        original, definition=definition, selection=selected, return_recorda=True
    )
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(actual), msm.pyunitwizard.get_value(expected)
    )
    out = _read(view)
    assert out["property_axis"] == {"group_indices": selected}
    info = out["reference_property"]
    assert info["definition"] == definition
    assert info["interpretation"] == interpretation
    assert info["unit_status"] == unit_status
    assert info["aggregation"] == "lookup"
    if definition == "collantes":
        assert info["disputed_group_names"] == ["ASN", "GLN"]
        assert info["source_review"] == "pending_primary_table"


def test_eci_sum_keeps_legacy_values_and_identifies_the_effective_population(
    tmp_path, monkeypatch
):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    quantity, view = msm.physchem.get_charge(
        _groups(),
        element="system",
        selection=[0],
        definition="collantes",
        return_recorda=True,
    )
    assert msm.pyunitwizard.get_value(quantity, to_unit="e") == pytest.approx(
        1.36 + 1.31 + 1.69 + 1.25
    )
    report = _read(view)
    assert report["reference_property"]["aggregation"] == "sum"
    assert report["property_axis"] == {"group_indices": [0, 1, 2, 3]}


def _model(forces=1, charges=(0.23, -0.16574)):
    mm = pytest.importorskip("openmm")
    system = mm.System()
    for _ in range(2):
        system.addParticle(12.0)
    for _ in range(forces):
        force = mm.NonbondedForce()
        for q in charges:
            force.addParticle(q, 0.2, 0.1)
        system.addForce(force)
    return system


@pytest.mark.parametrize("element", ["atom", "system"])
@pytest.mark.parametrize(
    "options",
    [{"forces": 0}, {"forces": 2}, {"charges": [0.0]}, {"charges": [np.nan, 0.0]}],
)
def test_invalid_openmm_charge_inventories_raise(element, options):
    with pytest.raises(StructuralInconsistencyError):
        msm.physchem.get_charge(_model(**options), element=element, definition="OpenMM")


def test_base_charges_preserve_atom_order_repeats_and_round_after_aggregation(
    tmp_path, monkeypatch
):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    model = _model(charges=[0.23004, -0.16566])
    selection = [1, 0, 1]
    result, view = msm.physchem.get_charge(
        model,
        element="atom",
        selection=selection,
        definition="OpenMM",
        return_recorda=True,
    )
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(result, to_unit="e"), [-0.1657, 0.23, -0.1657]
    )
    report = _read(view)
    assert report["property_axis"] == {"atom_indices": selection}
    assert (
        report["reference_property"]["interpretation"] == "openmm_base_particle_charge"
    )
    assert report["reference_property"]["source_form"] == "openmm.System"
    assert report["reference_property"]["forcefield"] is None
    total = msm.physchem.get_charge(model, element="system", definition="OpenMM")
    assert msm.pyunitwizard.get_value(total, to_unit="e") == pytest.approx(0.0644)


def test_openmm_charges_preserve_aggregate_axes_and_use_the_supplied_water_model(
    tmp_path, monkeypatch
):
    pytest.importorskip("recorda")
    app = pytest.importorskip("openmm.app")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    topology = app.Topology()
    chain = topology.addChain()
    for _ in range(2):
        water = topology.addResidue("HOH", chain)
        oxygen = topology.addAtom("O", app.element.oxygen, water)
        for h in ("H1", "H2"):
            topology.addBond(oxygen, topology.addAtom(h, app.element.hydrogen, water))
    options = dict(definition="OpenMM", forcefield="AMBER14", water_model="TIP3P")
    atom_charges = msm.physchem.get_charge(
        topology, element="atom", selection=[4, 0, 4], **options
    )
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(atom_charges, to_unit="e"), [0.417, -0.834, 0.417]
    )
    result, view = msm.physchem.get_charge(
        topology, element="group", selection=[1, 0, 1], return_recorda=True, **options
    )
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(result, to_unit="e"), [0.0, 0.0, 0.0]
    )
    report = _read(view)
    assert report["property_axis"] == {"group_indices": [1, 0, 1]}
    assert report["reference_property"]["water_model"] == "TIP3P"
    assert report["reference_property"]["source_form"] == "openmm.Topology"


def test_recorda_output_policy_keeps_calculation_private(tmp_path):
    recorda = pytest.importorskip("recorda")
    policy = recorda.CapturePolicy(profiles=["physchem"], inputs=False, outputs=False)
    with recorda.session("lookup", path=tmp_path / "ref.jsonl", capture_policy=policy):
        result, view = msm.physchem.get_charge(
            _groups(), definition="collantes", return_recorda=True
        )
    assert len(result) == 4
    assert _read(view) == {}
