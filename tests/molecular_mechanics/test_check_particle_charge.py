"""Compare a complete particle inventory with independent total-charge evidence."""

import json

import numpy as np
import pytest

import molsysmt as msm
from molsysmt.native import MolecularMechanics, MolSys
from tests.native.test_particle_parameters import _source, _typed

q = msm.pyunitwizard.quantity


def check(model, **kwargs):
    return msm.molecular_mechanics.check_particle_charge(
        model, charge_convention="formal", **kwargs
    )


def test_complete_inventory_survives_permutation_and_reopening(tmp_path):
    parent = _source()
    msm.set(parent, partial_charge=[2.0, 3.0])
    parent.save_mechanical_parameters()
    permuted = msm.permute_atoms(parent, [1, 0])
    path = tmp_path / "inventory.h5msm"
    msm.convert(permuted, to_form=path)
    for source in (parent, permuted, msm.h5msm.read(path)):
        for index in (None, 0):
            result = check(source, parameter_set_index=index)
            assert result["status"] == "consistent"
            assert result["total_charge_e"] == result["residual_e"] == 0.0
            assert result["expected_source"] == "formal_charge_inventory"
            assert result["n_particles"] == 3 and result["n_extra_particles"] == 1
            assert result["chemical_state_index"] == 0
            assert result["binding_status"] == (
                "working" if index is None else "matched"
            )
            json.dumps(result, allow_nan=False)


def test_missing_reference_or_table_is_distinct_from_disagreement():
    parent = _source()
    msm.set(parent, formal_charge=[1, None])
    parent.molecular_mechanics.formal_charge = [0, 0]
    for source in (
        parent,
        parent.molecular_mechanics,
        _typed(parent.molecular_mechanics),
    ):
        result = check(source)
        assert result["status"] == "unevaluated"
        assert result["reason"] == "missing_reference"
        assert result["total_charge_e"] == 0.0
        assert result["residual_e"] is None
        result = check(source, expected_total_charge=q(1.602176634e-19, "coulomb"))
        assert result["status"] == "mismatch"
        assert result["expected_source"] == "caller_declaration"
        assert result["residual_e"] == pytest.approx(-1.0)
    assert (
        check(MolecularMechanics(partial_charge=[0.0]))["reason"]
        == "missing_particle_parameters"
    )
    assert check(MolSys(n_atoms=2))["total_charge_e"] is None


def test_state_choice_and_earlier_binding_do_not_reassign_charges():
    parent = _source()
    parent.save_mechanical_parameters()
    other = parent.chemical_states.append_state()
    msm.set(parent, formal_charge=[1, 0], chemical_state=other)
    assert check(parent, chemical_state=other)["status"] == "mismatch"
    assert check(parent, parameter_set_index=0)["status"] == "consistent"
    msm.set(parent, formal_charge=[1, 0], chemical_state=0)
    stale = check(parent, parameter_set_index=0)
    assert stale["status"] == "unevaluated" and stale["binding_status"] == "stale"
    assert (
        stale["total_charge_e"] is None and stale["reason"] == "changed_formal_charge"
    )
    parent.save_mechanical_parameters(chemical_state=0)
    new = check(parent, parameter_set_index=1)
    assert new["binding_status"] == "matched" and new["status"] == "mismatch"
    assert new["residual_e"] == -1.0
    assert check(parent, expected_total_charge=0)["reason"] == "conflicting_references"


def test_effective_charge_requires_a_reference_in_the_same_convention():
    parent = _source()
    msm.set(parent, formal_charge=[1, 0])
    table = parent.molecular_mechanics.particle_parameters
    table["charge"] = q([0.25, 0.25, 0.25], "elementary_charge")
    msm.set(parent, particle_parameters=table)
    operation = msm.molecular_mechanics.check_particle_charge
    result = operation(parent, charge_convention="effective")
    assert result["reason"] == "missing_effective_reference"
    assert result["residual_e"] is None and result["formal_charge_e"] == 1.0
    result = operation(
        parent,
        charge_convention="effective",
        expected_total_charge=q(0.75, "elementary_charge"),
    )
    assert result["status"] == "consistent"
    assert result["expected_charge_e"] == 0.75
    assert check(parent)["residual_e"] == -0.25


@pytest.mark.parametrize("mapping", [[0], [1, 1], [2, 3]])
def test_wrong_map_cannot_establish_zero_charge(mapping):
    typed = _typed(_source().molecular_mechanics)
    typed.data["particle_parameters"]["atom_to_particle"] = np.array(
        mapping, dtype=np.int64
    )
    result = check(typed, expected_total_charge=0)
    assert result["status"] == "invalid"
    assert result["total_charge_e"] is None and result["residual_e"] is None


def test_explicit_absolute_tolerance_and_recorda(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    parent = _source()
    table = parent.molecular_mechanics.particle_parameters
    table["charge"] = q([0.25, -0.5, 0.25001], "elementary_charge")
    msm.set(parent, particle_parameters=table)
    assert check(parent)["status"] == "mismatch"
    result, receipt = check(
        parent, charge_tolerance=q(2e-5, "elementary_charge"), return_recorda=True
    )
    assert result["status"] == "consistent"
    assert result["residual_e"] == pytest.approx(1e-5)
    (operation,) = recorda.inspect_operation(
        receipt.journal_path, receipt.operation_id
    ).operations
    assert operation["outputs"]["particle_charge"] == result
    assert len(result["particle_parameters_sha256"]) == 64
    assert "atom_to_particle" not in result


@pytest.mark.parametrize("reference,status", [(None, "unevaluated"), (1, "mismatch")])
def test_journal_distinguishes_missing_evidence_from_a_mismatch(
    tmp_path, monkeypatch, reference, status
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    model = _source().molecular_mechanics
    result, receipt = check(model, expected_total_charge=reference, return_recorda=True)
    (operation,) = recorda.inspect_operation(
        receipt.journal_path, receipt.operation_id
    ).operations
    assert result["status"] == status
    assert operation["outputs"]["particle_charge"] == result


def test_explicit_scope_and_convention_are_required():
    operation = msm.molecular_mechanics.check_particle_charge
    for model, options in [
        (_source(), {"charge_convention": "automatic"}),
        (_source().molecular_mechanics, {"chemical_state": "reference"}),
        (_source().molecular_mechanics, {"parameter_set_index": 0}),
        ({"partial_charge": [0.0]}, {}),
    ]:
        with pytest.raises(msm.ArgumentError):
            operation(model, **({"charge_convention": "formal"} | options))


def test_tolerance_boundary_and_native_units_are_independent_of_output_policy():
    molsys = _source()
    values = molsys.molecular_mechanics.particle_parameters
    values["charge"] = q([0.5, -0.75, 0.375], "elementary_charge")
    msm.set(molsys, particle_parameters=values)
    with msm.pyunitwizard.context(standard_units=["coulomb", "angstrom"]):
        result = check(molsys, charge_tolerance=0.125)
        assert result["status"] == "consistent"
        assert result["tolerance_e"] == result["residual_e"] == 0.125
        assert check(molsys, charge_tolerance=0)["status"] == "mismatch"


@pytest.mark.parametrize(
    "options",
    [
        {"charge_tolerance": -1.0},
        {"charge_tolerance": np.inf},
        {"charge_tolerance": True},
        {"charge_tolerance": q(np.array(True), "coulomb")},
        {"charge_tolerance": q(np.ma.array(0.1, mask=True), "coulomb")},
        {"charge_tolerance": q(0.1, "nm")},
        {"expected_total_charge": 0.5},
        {"expected_total_charge": q(np.array(True), "coulomb")},
        {"expected_total_charge": q(np.ma.array(0.1, mask=True), "coulomb")},
        {"expected_total_charge": q(0.0, "nm")},
        {"chemical_state": "structure"},
        {"parameter_set_index": True},
        {"parameter_set_index": 0, "chemical_state": 0},
    ],
)
def test_bad_scope_or_dimension_is_an_argument_error(options):
    with pytest.raises(msm.ArgumentError):
        check(_source(), **options)
