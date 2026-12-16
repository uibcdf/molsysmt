"""Physical particle rows stay independent of the ordered chemical inventory."""

from copy import deepcopy

import h5py
import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    StructuralAttributeDropWarning,
    StructuralInconsistencyError,
    UnsupportedMechanicalControlError,
)
from molsysmt.native import MolecularMechanics, MolSys

DICT = "molsysmt.MolecularMechanicsDict"
NATIVE = "molsysmt.MolecularMechanics"
puw = msm.pyunitwizard


def _values():
    return dict(
        atom_to_particle=[2, 0],
        mass=puw.quantity([1.0, 0.0, 16.0], "Da"),
        charge=puw.quantity([0.4, -0.8, 0.4], "elementary_charge"),
        sigma=puw.quantity([0.0, 0.0, 3.0], "angstrom"),
        epsilon=puw.quantity([0.0, 0.0, 0.5], "kcal/mol"),
    )


def _source():
    system = MolSys(n_atoms=2)
    msm.set(system, atom_id=["A", "B"], formal_charge=[0, 0])
    msm.set(system, particle_parameters=_values())
    return system


def _typed(source):
    return msm.convert(source, to_form=DICT, format_version="1.0", strict=True)


def _check(item, order=(2, 0)):
    assert msm.get(item, n_atoms=True, n_particles=True) == [2, 3]
    block = msm.get(item, particle_parameters=True)
    np.testing.assert_array_equal(block["atom_to_particle"], order)
    np.testing.assert_array_equal(
        block["particle_to_atom"], [1, -1, 0] if order == (2, 0) else [0, -1, 1]
    )
    for key, unit, expected in [
        ("mass", "Da", [1.0, 0.0, 16.0]),
        ("charge", "elementary_charge", [0.4, -0.8, 0.4]),
        ("sigma", "nm", [0.0, 0.0, 0.3]),
        ("epsilon", "kJ/mol", [0.0, 0.0, 2.092]),
    ]:
        np.testing.assert_allclose(
            puw.get_value(block[key], to_unit=unit), expected, rtol=1e-14, atol=0.0
        )


@pytest.mark.parametrize("kind", ["native", "parent", "typed"])
def test_complete_map_and_detached_public_values(kind):
    item = {
        "native": MolecularMechanics(),
        "parent": MolSys(n_atoms=2),
        "typed": _typed(MolecularMechanics()),
    }[kind]
    assert not msm.has_attribute(item, "n_particles")
    values = _values()
    msm.set(item, particle_parameters=values)
    values["atom_to_particle"][0] = 1
    values["mass"][0] = puw.quantity(20.0, "Da")
    _check(item)
    read = msm.get(item, particle_parameters=True)
    msm.set(item, particle_parameters=read)
    read["particle_to_atom"].fill(0)
    read["atom_to_particle"].fill(0)
    read["mass"][0] = puw.quantity(24.0, "Da")
    _check(item)
    _check(msm.copy(item))
    msm.set(item, particle_parameters=None)
    assert msm.get(item, particle_parameters=True) is None
    assert msm.get(item, n_particles=True) is None


@pytest.mark.parametrize(
    "bad",
    [
        {"atom_to_particle": [1, 1]},
        {"atom_to_particle": [2, -1]},
        {"atom_to_particle": [1, 3]},
        {"atom_to_particle": [2]},
        {"atom_to_particle": [True, 0]},
        {"particle_to_atom": [1, 0, -1]},
        {"unknown": True},
        {"mass": [1.0, 0.0, 16.0]},
        {"mass": puw.quantity([1.0, -1.0, 16.0], "Da")},
        {"epsilon": puw.quantity([1.0, 0.0, -0.1], "kJ/mol")},
        {"epsilon": puw.quantity([1.0, 0.0, 0.1], "nm")},
        {"sigma": puw.quantity([1.0, 0.0, np.nan], "nm")},
        {"sigma": puw.quantity([1.0, -1.0, 0.0], "nm")},
        {"charge": puw.quantity([1.0, 0.0, np.inf], "elementary_charge")},
        {"charge": puw.quantity([1.0, 0.0], "elementary_charge")},
    ],
)
def test_reject_invalid_table_without_replacing_previous_values(bad):
    parent = _source()
    with pytest.raises(msm.ArgumentError):
        msm.set(parent, particle_parameters=_values() | bad)
    _check(parent)
    with pytest.raises(msm.ArgumentError):
        parent.molecular_mechanics.set_parameters(
            rigid_water=True, particle_parameters=_values() | bad
        )
    assert parent.molecular_mechanics.rigid_water is None
    _check(parent)


def test_charge_domains_and_coupled_updates_stay_separate():
    system = _source()
    assert msm.get(system, partial_charge=True) is None
    msm.set(system, partial_charge=[0.25, -0.25])
    np.testing.assert_array_equal(msm.get(system, formal_charge=True), [0, 0])
    np.testing.assert_array_equal(msm.get(system, partial_charge=True), [0.25, -0.25])
    _check(system)
    with pytest.raises(msm.ArgumentError):
        MolecularMechanics().set_parameters(
            particle_parameters=_values(), partial_charge=[0, 0, 0]
        )
    with pytest.raises(msm.ArgumentError):
        MolecularMechanics().set_parameters(
            partial_charge=[0, 0, 0], particle_parameters=_values()
        )
    with pytest.raises(msm.ArgumentError):
        msm.set({"forcefield": "AMBER14"}, particle_parameters=_values())
    with pytest.raises(UnsupportedMechanicalControlError, match="particle_parameters"):
        msm.convert(_source(), to_form="openmm.System")


@pytest.mark.parametrize("saved_only", [True, False])
def test_dict_and_h5msm_preserve_binding_and_detect_modifications(tmp_path, saved_only):
    source = _source()
    index = source.save_mechanical_parameters()
    if saved_only:
        msm.set(source, particle_parameters=None)
    original = source.get_mechanical_parameters(index, return_report=True)[1]
    typed = _typed(source.molecular_mechanics)
    if not saved_only:
        _check(typed)
    path = tmp_path / "particles.h5msm"
    msm.convert(typed, to_form=path)
    with h5py.File(path) as f:
        assert f["molecular_mechanics"].attrs["schema_version"] == 3
    source.molecular_mechanics = msm.convert(_typed(path), to_form=NATIVE)
    msm.convert(source, to_form=tmp_path / "parent.h5msm")
    reopened = msm.h5msm.read(tmp_path / "parent.h5msm")
    if not saved_only:
        _check(tmp_path / "parent.h5msm")
    else:
        assert msm.get(reopened, n_particles=True) is None
    result, report = reopened.get_mechanical_parameters(index, return_report=True)
    assert report["binding_sha256"] == original["binding_sha256"]
    assert report["status"] == "matched"
    _check(result)
    msm.set(reopened, formal_charge=[1, -1])
    missing, report = reopened.get_mechanical_parameters(index, return_report=True)
    assert missing is None and report["reason"] == "changed_formal_charge"
    for field in ("mass", "charge", "sigma", "epsilon", "atom_to_particle"):
        corrupt = typed.copy()
        data = corrupt.data["parameter_sets"][0]["parameters"]["particle_parameters"]
        data[field][0] += 1 if field != "atom_to_particle" else -1
        with pytest.raises(ValueError, match="digest"):
            msm.convert(corrupt, to_form=NATIVE)
    with pytest.raises(ValueError, match="1.0"):
        msm.convert(source, to_form=tmp_path / "old.h5msm", format_version="0.6")
    assert not (tmp_path / "old.h5msm").exists()


def test_particles_only_legacy_guards_and_invalid_payload(tmp_path):
    domain = MolecularMechanics(particle_parameters=_values())
    typed = _typed(domain)
    for item in (domain, typed):
        assert "n_atoms=2" in repr(item) and "n_particles=3" in repr(item)
    _check(msm.convert(typed, to_form=NATIVE))
    path = tmp_path / "particles.h5msm"
    msm.convert(typed, to_form=path)
    _check(msm.convert(path, to_form=NATIVE))
    with h5py.File(path, "r+") as f:
        f["molecular_mechanics"].attrs["schema_version"] = 1
    with pytest.raises(ValueError):
        msm.convert(path, to_form=NATIVE)
    for mutate in (
        lambda block: block["units"].update(mass="nm"),
        lambda block: block.update(schema="unknown"),
        lambda block: block["atom_to_particle"].fill(0),
        lambda block: block.update(sigma=np.ones(3, dtype=np.float32)),
        lambda block: block["epsilon"].fill(-1),
    ):
        malformed = deepcopy(typed)
        mutate(malformed.data["particle_parameters"])
        with pytest.raises(ValueError):
            msm.convert(malformed, to_form=NATIVE)
    flat, report = msm.convert(domain, to_form=DICT, return_report=True)
    assert type(flat) is dict and "particle_parameters" not in flat
    assert {issue.attribute for issue in report.issues} == {"particle_parameters"}
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(domain, to_form=DICT, strict=True)


def test_permute_compose_merge_and_extract_whole_particle_tables():
    parent = _source()
    parent.save_mechanical_parameters()
    other = msm.permute_atoms(parent, [1, 0])
    _check(other, (0, 2))
    _check(other.get_mechanical_parameters(0), (0, 2))
    _check(msm.permute_atoms(other, [1, 0]).get_mechanical_parameters(0))
    _check(parent)
    with pytest.warns(StructuralAttributeDropWarning, match="particle_parameters"):
        subset = msm.extract(parent, selection=[0])
    assert msm.get(subset, n_particles=True) is None
    with pytest.warns(StructuralAttributeDropWarning, match="particle_parameters"):
        merged = msm.merge([parent, parent])
    assert msm.get(merged, n_particles=True) is None
    with pytest.raises(StructuralInconsistencyError):
        parent.copy().add(parent, attribute_policy="strict")
    settings = MolecularMechanics(forcefield="AMBER14")
    composed = msm.convert([settings, parent])
    _check(composed)
    assert settings.n_particles is None
    with pytest.raises(StructuralInconsistencyError, match="Two particle"):
        msm.convert([parent, _typed(parent.molecular_mechanics)])
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(
            parent.molecular_mechanics,
            to_form=DICT,
            selection=[1],
            format_version="1.0",
            strict=True,
        )


def test_recorda_identifies_particles_without_embedding_the_arrays(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    mm = MolecularMechanics()
    _, receipt = mm.set_parameters(particle_parameters=_values(), return_recorda=True)
    reopened = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    evidence = reopened.operations[0]["outputs"]["mechanics_update"]["settings"][
        "particle_parameters"
    ]
    assert set(evidence) == {
        "n_particles",
        "n_extra_particles",
        "particle_parameters_sha256",
    }
    assert evidence["n_particles"] == 3 and evidence["n_extra_particles"] == 1
    for kwargs, loss in [({}, True), ({"format_version": "1.0"}, False)]:
        out, receipt = msm.convert(mm, to_form=DICT, return_recorda=True, **kwargs)
        reopened = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
        projection = reopened.operations[0]["outputs"]["conversion_path"][-1][
            "mechanics_projection"
        ]
        assert (
            projection["source_particles"] == evidence
            and projection["omitted_particles"] is loss
        )
        if not loss:
            _check(out)


def test_partial_update_and_unmapped_structure_export_are_rejected():
    parent = _source()
    with pytest.raises(msm.ArgumentError, match="full atom axis"):
        msm.set(parent, selection=[0], particle_parameters=None)
    _check(parent)
    pytest.importorskip("parmed")
    with pytest.raises(msm.NotCompatibleConversionError, match="particle table"):
        msm.convert(parent, to_form="parmed.Structure")


def test_openmm_reference_nonbonded_energy_and_forces_after_interchange(tmp_path):
    """Compare the four stored vectors against an independently specified System."""
    mm = pytest.importorskip("openmm")
    from openmm import unit

    def evaluate(rows):
        engine = mm.System()
        force = mm.NonbondedForce()
        force.setNonbondedMethod(force.NoCutoff)
        for mass, charge, sigma, epsilon in rows:
            engine.addParticle(float(mass))
            force.addParticle(float(charge), float(sigma), float(epsilon))
        engine.addForce(force)
        context = mm.Context(
            engine,
            mm.VerletIntegrator(0.001),
            mm.Platform.getPlatformByName("Reference"),
        )
        context.setPositions([[0, 0, 0], [0.25, 0.1, 0], [0.4, 0, 0]])
        state = context.getState(getEnergy=True, getForces=True)
        return state.getPotentialEnergy().value_in_unit(
            unit.kilojoule_per_mole
        ), state.getForces(asNumpy=True).value_in_unit(
            unit.kilojoule_per_mole / unit.nanometer
        )

    values = _values()
    values["sigma"] = puw.quantity([2.5, 0.0, 3.0], "angstrom")
    values["epsilon"] = puw.quantity([0.125, 0.0, 0.5], "kcal/mol")
    system = MolSys(n_atoms=2)
    msm.set(system, particle_parameters=values)
    system.save_mechanical_parameters()
    path = tmp_path / "system.h5msm"
    msm.convert(system, to_form=path)
    native = msm.h5msm.read(path).get_mechanical_parameters(0)
    restored = msm.convert(_typed(native), to_form=NATIVE)
    block = msm.get(restored, particle_parameters=True)
    observed = evaluate(
        zip(
            *(
                puw.get_value(block[name], to_unit=unit_name)
                for name, unit_name in (
                    ("mass", "Da"),
                    ("charge", "elementary_charge"),
                    ("sigma", "nm"),
                    ("epsilon", "kJ/mol"),
                )
            ),
            strict=True,
        )
    )
    expected = evaluate(
        [(1.0, 0.4, 0.25, 0.523), (0.0, -0.8, 0.0, 0.0), (16.0, 0.4, 0.3, 2.092)]
    )
    assert observed[0] == pytest.approx(expected[0], abs=1e-10)
    np.testing.assert_allclose(observed[1], expected[1], atol=1e-10, rtol=0)
