"""Check state selection, mapping and evidence for explicit ParmEd export."""

import re
from copy import deepcopy
from hashlib import sha256
from json import dumps

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    ArgumentError,
    NotCompatibleConversionError,
    StructuralInconsistencyError,
)

bridge = msm.third_party.parmed
build = bridge.build_structure_from_particle_parameters


@pytest.fixture
def mapped(capped_peptide_with_bond_orders, dry_pentalanine):
    source, order = capped_peptide_with_bond_orders("ALA ALA ALA ALA ALA")
    _, parm = dry_pentalanine
    table, report = bridge.get_particle_parameters(
        source, parm, match_terminal_caps=True, return_report=True
    )
    return source, order, table, report


def test_detached_table_exports_in_atom_order_without_attaching_it(
    mapped, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    source, order, table, reading = mapped
    (result, report), view = build(
        source, table, return_report=True, return_recorda=True
    )
    assert msm.get_form(result) == "parmed.Structure"
    assert result.coordinates is None and result.box is None
    assert source.molecular_mechanics.n_particles is None
    assert source.molecular_mechanics.n_parameter_sets == 0
    assert report["output_order"] == "atom"
    assert report["source"] == "particle_parameters"
    assert report["binding_status"] == "unbound" and "binding_sha256" not in report
    for field in (
        "chemical_graph_sha256",
        "particle_parameters_sha256",
        "chemical_state_index",
    ):
        assert report[field] == reading[field]
    assert (
        report["atom_to_particle_sha256"]
        == sha256(dumps(order.tolist(), separators=(",", ":")).encode()).hexdigest()
    )
    assert (
        report["n_14_carriers"]
        == sum(not d.ignore_end for d in result.dihedrals)
        == 141
    )
    assert report["n_adjustments"] == reading["n_exceptions"] == 310
    assert {"coordinates", "box", "atoms_ff", "amber_atom_type_definitions"} <= set(
        report["omitted_fields"]
    )
    assert all(a.type == "" for a in result.atoms)
    masses = puw.get_value(table["mass"], to_unit="Da")
    np.testing.assert_array_equal([a.mass for a in result.atoms], masses[order])
    result.atoms[0].mass = 5.0
    assert masses[order[0]] != 5.0
    journal = recorda.inspect_operation(view.journal_path, view.operation_id)
    (op,) = journal.operations
    assert op["outputs"]["particle_transfer"] == report
    assert "atom_to_particle" not in report and "charge" not in report


def test_explicit_state_without_reference_and_distinct_formal_charge(mapped):
    source, _, table, reading = mapped
    states = source.chemical_states
    other = states._append_state(deepcopy(states._states[0]))
    msm.set(source, chemical_state=other, selection=[0], formal_charge=[1])
    states._set_reference_index(None)
    with pytest.raises(StructuralInconsistencyError, match="reference"):
        build(source, table)
    first, report = build(source, table, chemical_state=0, return_report=True)
    second, changed = build(source, table, chemical_state=other, return_report=True)
    assert first.atoms[0].formal_charge != second.atoms[0].formal_charge == 1
    assert first.atoms[0].charge == second.atoms[0].charge
    assert reading["chemical_graph_sha256"] == report["chemical_graph_sha256"]
    assert changed["chemical_graph_sha256"] != report["chemical_graph_sha256"]
    assert changed["particle_parameters_sha256"] == report["particle_parameters_sha256"]
    assert changed["binding_status"] == "unbound"
    assert states.reference_chemical_state_index is None


def test_saved_state_survives_reopening_and_motion_with_other_working_values(
    mapped, tmp_path
):
    source, order, table, reading = mapped
    states = source.chemical_states
    other = states._append_state(deepcopy(states._states[0]))
    msm.set(source, chemical_state=other, selection=[0], formal_charge=[-1])
    msm.set(source, particle_parameters=table)
    source.save_mechanical_parameters(chemical_state=0)
    index = source.save_mechanical_parameters(chemical_state=other)
    table["mass"] += puw.quantity(0.25, "Da")
    msm.set(source, particle_parameters=table)
    path = tmp_path / "prepared.h5msm"
    msm.convert(source, to_form=path)
    reopened = msm.h5msm.read(path)
    msm.set(
        reopened, coordinates=reopened.structures.coordinates + puw.quantity(1, "nm")
    )
    _, binding = reopened.get_mechanical_parameters(index, return_report=True)
    result, report = build(reopened, parameter_set_index=index, return_report=True)
    assert report["binding_status"] == "matched"
    assert report["source"] == "saved_parameter_set"
    for key in (
        "chemical_state_index",
        "binding_sha256",
        "parameter_set_index",
        "atom_ids_sha256",
        "chemical_graph_sha256",
    ):
        assert report[key] == binding[key]
    assert report["chemical_state_index"] == other
    assert reopened.chemical_states.reference_chemical_state_index == 0
    assert result.atoms[0].formal_charge == -1
    assert report["particle_parameters_sha256"] == reading["particle_parameters_sha256"]
    working = msm.get(reopened, particle_parameters=True)
    np.testing.assert_allclose(
        [a.mass for a in result.atoms],
        puw.get_value(working["mass"], to_unit="Da")[order] - 0.25,
        rtol=1e-14,
        atol=0,
    )
    assert result.coordinates is None
    with pytest.raises(ArgumentError, match="exactly one"):
        build(reopened)
    with pytest.raises(ArgumentError, match="exactly one"):
        build(reopened, table, parameter_set_index=index)
    for state in (0, other, "reference"):
        with pytest.raises(ArgumentError, match="chemical_state"):
            build(reopened, parameter_set_index=index, chemical_state=state)


@pytest.mark.parametrize("capture", [True, False])
@pytest.mark.parametrize("case", ["stale", "orders", "torsions"])
def test_rejected_exports_preserve_binding_and_obey_capture_policy(
    mapped, tmp_path, capture, case
):
    recorda = pytest.importorskip("recorda")
    source, _, table, _ = mapped
    kwargs = dict(particle_parameters=table)
    exception = StructuralInconsistencyError
    if case == "stale":
        msm.set(source, particle_parameters=table)
        index = source.save_mechanical_parameters()
        _, binding = source.get_mechanical_parameters(index, return_report=True)
        msm.set(source, selection=[0], formal_charge=[-1])
        kwargs = dict(parameter_set_index=index)
    elif case == "orders":
        msm.set(source, element="bond", bond_order=[None] * 61)
        exception = NotCompatibleConversionError
    else:
        table["periodic_torsions"]["kind"][0] = "unknown"
    path = tmp_path / "rejected.jsonl"
    policy = recorda.CapturePolicy(profiles=["molecular_mechanics"], outputs=capture)
    with recorda.session("export", path=path, capture_policy=policy):
        with pytest.raises(exception) as failure:
            build(source, **kwargs, return_recorda=True)
    oid = re.search(r"operation_id=([0-9a-f-]+)", str(failure.value.__notes__))[1]
    journal = recorda.inspect_operation(path, oid)
    assert journal.status == "failed"
    (op,) = journal.operations
    if not capture:
        assert op["outputs"] == {}
        return
    assert set(op["outputs"]) == {"rejection"}
    facts = op["outputs"]["rejection"]
    if case == "stale":
        assert facts["reason"] == "changed_formal_charge"
        assert facts["binding_status"] == "stale"
        assert facts["binding_sha256"] == binding["binding_sha256"]
    elif case == "orders":
        assert facts["reason"] == "unsupported_inventory"
        assert "bond_order" in facts["fields"]
    else:
        assert facts["reason"] == "unsupported_terms"
        assert facts["family"] == "periodic_torsions"


def test_invalid_inputs_and_settings_only_set_cannot_supply_a_table(mapped):
    source, _, table, _ = mapped
    msm.set(source, forcefield="AMBER14")
    index = source.save_mechanical_parameters()
    msm.set(source, particle_parameters=table)
    with pytest.raises(
        StructuralInconsistencyError, match="missing_particle_parameters"
    ):
        build(source, parameter_set_index=index)
    for options in (
        dict(parameter_set_index=True),
        dict(parameter_set_index=-1),
        dict(parameter_set_index=index + 1),
        dict(particle_parameters=True),
        dict(particle_parameters=table, chemical_state="structure"),
        dict(particle_parameters=table, chemical_state=False),
    ):
        with pytest.raises(ArgumentError):
            build(source, **options)
    table["particle_to_atom"] = table["atom_to_particle"]
    with pytest.raises(ArgumentError, match="particle_to_atom"):
        build(source, table)
