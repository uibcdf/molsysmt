"""Verify the constructed model independently of what the recipe claims."""

import pytest

import molsysmt as msm
from molsysmt.native import MolecularMechanics

openmm = pytest.importorskip("openmm")


@pytest.fixture
def source():
    return msm.convert(msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"])


def _forces(system):
    return sorted(openmm.XmlSerializer.serialize(f) for f in system.getForces())


def test_reopened_parameter_sets_reproduce_both_explicit_openmm_systems(
    source, tmp_path
):
    for control in ("none", "hbonds"):
        msm.set(source, forcefield="AMBER14", constraints=control)
        source.save_mechanical_parameters(chemical_state=0)
    path = tmp_path / "two-models.h5msm"
    msm.convert(source, to_form=path)
    parent = msm.h5msm.read(path)
    for index, (control, expected) in enumerate([("none", 0), ("hbonds", 12)]):
        params = parent.get_mechanical_parameters(index)
        system = msm.convert([parent, params], to_form="openmm.System")
        direct = msm.convert(
            parent, to_form="openmm.System", forcefield="AMBER14", constraints=control
        )
        assert system.getNumParticles() == 22
        assert system.getNumConstraints() == expected
        assert openmm.XmlSerializer.serialize(system) == openmm.XmlSerializer.serialize(
            direct
        )
        assert msm.get(parent, constraints=True) == "hbonds"


@pytest.mark.parametrize("dictionary", [False, True])
@pytest.mark.parametrize("topology_first", [False, True])
@pytest.mark.parametrize("topology", [False, True])
def test_companion_matches_explicit_controls(
    source, dictionary, topology_first, topology
):
    if topology:
        source = msm.convert(source, to_form="openmm.Topology")
    options = dict(forcefield="AMBER14", implicit_solvent="OBC2", constraints="none")
    settings = options if dictionary else MolecularMechanics(**options)
    inputs = [source, settings] if topology_first else [settings, source]
    result = msm.convert(inputs, to_form="openmm.System")
    expected = msm.convert(source, to_form="openmm.System", **options)
    assert result.getNumParticles() == expected.getNumParticles() == 22
    assert result.getNumConstraints() == expected.getNumConstraints() == 0
    assert any(isinstance(f, openmm.CustomGBForce) for f in result.getForces())
    assert _forces(result) == _forces(expected)
    recipe = msm.molecular_mechanics.get_model_recipe(inputs)
    assert recipe["requested"]["constraints"] == {"origin": "stored", "value": "none"}
    assert recipe["effective"]["n_constraints"] == 0
    assert "CustomGBForce" in recipe["effective"]["provider_force_types"]
    assert msm.get(source, implicit_solvent=True) is None


@pytest.mark.parametrize("target", ["openmm.Context", "openmm.Simulation"])
def test_constructor_receives_all_nonbonded_controls(source, target):
    options = dict(
        implicit_solvent="OBC1",
        non_bonded_method="CutoffNonPeriodic",
        constraints="all bonds",
        switch_distance=msm.pyunitwizard.quantity(0.8, "nm"),
    )
    model = msm.convert([source, options], to_form=target, platform="Reference")
    context = model if target == "openmm.Context" else model.context
    result = context.getSystem()
    assert result.getNumConstraints() == 21
    assert _forces(result) == _forces(
        msm.convert(source, to_form="openmm.System", **options)
    )


def test_overlay_order_and_explicit_none_are_recorded(source, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    settings = MolecularMechanics(implicit_solvent="OBC2", constraints="none")
    source.molecular_mechanics.constraints = "hbonds"
    result, operation = msm.convert(
        [source, settings],
        to_form="openmm.System",
        implicit_solvent=None,
        return_recorda=True,
    )
    assert not any(isinstance(f, openmm.CustomGBForce) for f in result.getForces())
    assert result.getNumConstraints() == 0
    assert (
        msm.convert([settings, source], to_form="openmm.System").getNumConstraints()
        == 12
    )
    assert source.molecular_mechanics.constraints == "hbonds"
    assert settings.implicit_solvent == "OBC2"
    record = recorda.inspect_operation(operation.journal_path, operation.operation_id)
    observed = record.operations[0]["outputs"]["mechanics_composition"]
    assert observed["source_forms"] == [
        "molsysmt.MolSys",
        "molsysmt.MolecularMechanics",
    ]
    assert observed["carrier_index"] == 0
    assert observed["origins"]["constraints"] == "stored"
    assert observed["origins"]["implicit_solvent"] == "argument"


def test_unapplied_or_invalid_requests_fail_before_construction(source):
    with pytest.raises(msm.NotImplementedMethodError, match="formal_charge"):
        msm.convert([source, dict(formal_charge=[0] * 22)], to_form="openmm.System")
    with pytest.raises(msm.NotImplementedMethodError, match="partial_charge"):
        msm.convert([source, dict(partial_charge=[0.0] * 22)], to_form="openmm.System")
    with pytest.raises(msm.ArgumentError, match="implicit_solvent"):
        msm.convert([source, dict(implicit_solvent="missing")], to_form="openmm.System")
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(
            [openmm.System(), dict(constraints="none")], to_form="openmm.System"
        )
