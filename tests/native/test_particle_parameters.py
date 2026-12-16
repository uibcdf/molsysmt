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


def _pairs():
    return _values() | dict(
        combining_rule="geometric",
        exceptions=dict(
            particle_pairs=[[1, 2], [2, 0]],
            charge_product=puw.quantity([0.0, -0.25], "elementary_charge**2"),
            sigma=puw.quantity([0.1, 0.25], "nm"),
            epsilon=puw.quantity([0.0, 0.75], "kJ/mol"),
        ),
    )


@pytest.mark.parametrize("kind", ["native", "parent", "typed"])
def test_rules_and_exceptions_are_one_detached_writable_value(kind):
    item = {
        "native": MolecularMechanics(),
        "parent": MolSys(n_atoms=2),
        "typed": _typed(MolecularMechanics()),
    }[kind]
    table = _pairs()
    msm.set(item, particle_parameters=table)
    table["exceptions"]["particle_pairs"][0].reverse()
    table["exceptions"]["sigma"][1] = puw.quantity(1.0, "nm")
    read = msm.get(item, particle_parameters=True)
    msm.set(item, particle_parameters=read)
    read["exceptions"]["particle_pairs"].fill(0)
    read["exceptions"]["sigma"][0] = puw.quantity(2.0, "nm")
    for obj in (item, msm.copy(item)):
        values = msm.get(obj, particle_parameters=True)
        assert values["combining_rule"] == "geometric"
        exc = values["exceptions"]
        np.testing.assert_array_equal(exc["particle_pairs"], [[1, 2], [2, 0]])
        np.testing.assert_array_equal(
            puw.get_value(exc["sigma"], to_unit="nm"), [0.1, 0.25]
        )
    msm.set(item, particle_parameters=_values())
    assert "exceptions" not in msm.get(item, particle_parameters=True)


@pytest.mark.parametrize(
    "change",
    [
        lambda t: t.pop("combining_rule"),
        lambda t: t.pop("exceptions"),
        lambda t: t.update(combining_rule="unknown"),
        lambda t: t.update(exceptions=None),
        lambda t: t["exceptions"].pop("charge_product"),
        lambda t: t["exceptions"].update(scale=0.5),
        lambda t: t["exceptions"].update(particle_pairs=[[1, 2], [2, 1]]),
        lambda t: t["exceptions"].update(particle_pairs=[[1, 2], [1, 2]]),
        lambda t: t["exceptions"].update(particle_pairs=[[1, 1], [0, 2]]),
        lambda t: t["exceptions"].update(particle_pairs=[[1, 3], [0, 2]]),
        lambda t: t["exceptions"].update(particle_pairs=[[1, -1], [0, 2]]),
        lambda t: t["exceptions"].update(particle_pairs=[[True, 2], [0, 2]]),
        lambda t: t["exceptions"].update(particle_pairs=[[1.0, 2.0], [0, 2]]),
        lambda t: t["exceptions"].update(particle_pairs=[[1, 2]]),
        lambda t: t["exceptions"].update(
            charge_product=puw.quantity([1, 2], "elementary_charge")
        ),
        lambda t: t["exceptions"].update(
            charge_product=puw.quantity([1, np.inf], "elementary_charge**2")
        ),
        lambda t: t["exceptions"].update(sigma=puw.quantity([1, -1], "nm")),
        lambda t: t["exceptions"].update(epsilon=puw.quantity([1, -1], "kJ/mol")),
        lambda t: t["exceptions"].update(epsilon=puw.quantity([1, np.nan], "kJ/mol")),
        lambda t: t["exceptions"].update(epsilon=[1.0, 2.0]),
    ],
)
def test_invalid_exception_replacement_is_atomic(change):
    domain = MolecularMechanics(particle_parameters=_values())
    table = _pairs()
    change(table)
    with pytest.raises(msm.ArgumentError):
        domain.set_parameters(rigid_water=True, particle_parameters=table)
    assert domain.rigid_water is None
    assert "combining_rule" not in domain.particle_parameters
    _check(domain)


def test_stored_exceptions_have_a_versioned_contract_and_bound_digest():
    parent = _source()
    msm.set(parent, particle_parameters=_pairs())
    parent.save_mechanical_parameters()
    typed = _typed(parent.molecular_mechanics)
    assert (
        typed.data["particle_parameters"]["schema"] == "molsysmt.particle_parameters@2"
    )
    for change in (
        lambda t: t.update(schema="molsysmt.particle_parameters@1"),
        lambda t: t["exceptions"]["units"].update(charge_product="elementary_charge"),
        lambda t: t["exceptions"].update(particle_pairs=np.array([[1, 2], [2, 1]])),
        lambda t: t["exceptions"].update(
            particle_pairs=np.array([[1.0, 2.0], [2.0, 0.0]])
        ),
        lambda t: t["exceptions"].update(epsilon=np.array([-1.0, 0.0])),
    ):
        bad = typed.copy()
        change(bad.data["particle_parameters"])
        with pytest.raises(ValueError):
            msm.convert(bad, to_form=NATIVE)
        with pytest.raises(ValueError):
            msm.molecular_mechanics.get_non_bonded_pair_parameters(bad)
    for field in (
        "combining_rule",
        "particle_pairs",
        "charge_product",
        "epsilon",
        "sigma",
    ):
        bad = typed.copy()
        table = bad.data["parameter_sets"][0]["parameters"]["particle_parameters"]
        if field == "combining_rule":
            table[field] = "lorentz-berthelot"
        elif field == "particle_pairs":
            table["exceptions"][field][0] = [2, 1]
        else:
            table["exceptions"][field][0] += 0.125
        with pytest.raises(ValueError, match="digest"):
            msm.convert(bad, to_form=NATIVE)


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


@pytest.mark.parametrize("saved_only", [False, True])
@pytest.mark.parametrize(
    "field,values",
    [
        ("partial_charge", [1, 0, -1]),
        ("formal_charge", [1, 0, -1]),
        ("atom_ff_type", ["A", "B", "C"]),
    ],
)
def test_direct_atom_edit_respects_existing_mechanical_axis(saved_only, field, values):
    parent = _source()
    model = parent.molecular_mechanics
    if saved_only:
        parent.save_mechanical_parameters()
        model.particle_parameters = None
    with pytest.raises(msm.ArgumentError):
        setattr(model, field, values)
    assert model.atoms_ff is None
    _check(parent.get_mechanical_parameters(0) if saved_only else parent)


@pytest.mark.parametrize("inventory", ["working", "saved", "both"])
@pytest.mark.parametrize("target", ["parent", "file"])
def test_subset_discloses_only_lost_inventory_before_writing(
    tmp_path, inventory, target
):
    parent = _source()
    expected = set()
    if inventory != "working":
        parent.save_mechanical_parameters()
        expected.add("parameter_sets")
    if inventory == "saved":
        parent.molecular_mechanics.particle_parameters = None
    else:
        expected.add("particle_parameters")
    destination = "molsysmt.MolSys" if target == "parent" else tmp_path / "subset.h5msm"
    options = dict(to_form=destination, selection=[0])
    preflight = msm.get_conversion_report(parent, **options)
    assert preflight.is_lossy
    assert {issue.attribute for issue in preflight.issues} == expected
    assert all(issue.scope == "molecular_mechanics" for issue in preflight.issues)
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(parent, strict=True, **options)
    if target == "file":
        assert not destination.exists()
        destination.write_bytes(b"untouched")
        with pytest.raises(msm.NotCompatibleConversionError):
            msm.convert(parent, strict=True, **options)
        assert destination.read_bytes() == b"untouched"
        destination.unlink()
    with pytest.warns(StructuralAttributeDropWarning):
        result, report = msm.convert(parent, return_report=True, **options)
    assert report == preflight
    if target == "file":
        result = msm.h5msm.read(result)
    assert msm.get(result, n_atoms=True) == 1
    assert result.molecular_mechanics.n_particles is None
    assert result.molecular_mechanics.n_parameter_sets == 0
    if inventory != "working":
        _check(parent.get_mechanical_parameters(0))
    if inventory != "saved":
        _check(parent)


def test_complete_parent_selection_preserves_inventory_on_both_paths(tmp_path):
    parent = _source()
    parent.save_mechanical_parameters()
    for target in ["molsysmt.MolSys", tmp_path / "complete.h5msm"]:
        result, report = msm.convert(
            parent, selection=[1, 0], to_form=target, strict=True, return_report=True
        )
        assert not report.is_lossy
        if target != "molsysmt.MolSys":
            result = msm.h5msm.read(result)
        _check(result)
        _check(result.get_mechanical_parameters(0))


@pytest.mark.parametrize("kind", ["companion", "domains", "reopened"])
def test_preflight_and_execution_agree_on_assembled_inventory(kind, tmp_path):
    parent = _source()
    parent.save_mechanical_parameters()
    if kind == "domains":
        source = [
            parent.topology,
            parent.chemical_states,
            parent.structures,
            parent.molecular_mechanics,
        ]
    elif kind == "companion":
        source = [MolSys(n_atoms=2), _typed(parent.molecular_mechanics)]
    else:
        source = tmp_path / "source.h5msm"
        msm.convert(parent, to_form=source)
    targets = ["molsysmt.MolSys", tmp_path / "selected.h5msm"]
    reports = msm.get_conversion_report(source, to_form=targets, selection=[0])
    for target, report in zip(targets, reports, strict=True):
        assert {issue.attribute for issue in report.issues} == {
            "particle_parameters",
            "parameter_sets",
        }
        with pytest.warns(StructuralAttributeDropWarning):
            _, actual = msm.convert(
                source, to_form=target, selection=[0], return_report=True
            )
        assert actual == report
    _check(parent)


def test_recorda_reopens_actual_inventory_loss_and_extraction_warning(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    parent = _source()
    parent.save_mechanical_parameters()
    with pytest.warns(StructuralAttributeDropWarning) as warnings:
        (result, report), receipt = msm.convert(
            parent, selection=[0], return_report=True, return_recorda=True
        )
    warning = str(warnings[0].message)
    assert "particle_parameters" in warning and "attribute_policy" not in warning
    assert "concatenation" not in warning
    assert result.molecular_mechanics.n_particles is None
    view = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    facts = view.operations[0]["outputs"]["mechanical_inventory_drop"]
    assert set(facts["fields"]) == {issue.attribute for issue in report.issues}
    assert facts["n_particles"] == 3
    assert facts["n_parameter_sets"] == 1


def test_molsysdict_preflight_rejects_a_particle_table_without_saved_sets():
    parent = _source()
    target = "molsysmt.MolSysDict"
    report = msm.get_conversion_report(parent, to_form=target)
    assert report.is_lossy
    assert [issue.attribute for issue in report.issues] == ["particle_parameters"]
    with pytest.raises(msm.NotCompatibleConversionError, match="particle_parameters"):
        msm.convert(parent, to_form=target, strict=True)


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
