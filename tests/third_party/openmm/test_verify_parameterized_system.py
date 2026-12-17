"""Independent source and model mutations at the #740 / #748 boundary."""

import json
from copy import deepcopy

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw

mm = pytest.importorskip("openmm")
build = msm.third_party.openmm.build_parameterized_system
verify = msm.third_party.openmm.verify_parameterized_system
OPTIONS = dict(
    non_bonded_method="CutoffNonPeriodic",
    cutoff_distance="1 nm",
    constraints=None,
    rigid_water=False,
    remove_cm_motion=False,
)


@pytest.fixture(scope="module")
def original():
    s = msm.build.build_peptide("AceAlaNme")
    order = [*msm.select(s, 'atom_type != "H"'), *msm.select(s, 'atom_type == "H"')]
    source = msm.permute_atoms(s, order)
    return source, build(source, {}, **OPTIONS)


def test_native_permutation_matches_energy_axes_and_recorda(
    original, monkeypatch, tmp_path
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source, _ = original
    model, construction = build(source, {}, return_recorda=True, **OPTIONS)
    assert model["report"]["particle_order"] == "group_index"
    identity = model["report"]["identity"]
    assert (
        construction.operations[0]["outputs"]["openmm_parameterization"]["identity"]
        == identity
    )
    report, view = verify(source, model, return_recorda=True)
    assert report["status"] == "verified" and report["reason"] is None
    assert report["expected"] == report["observed"]
    assert report["structure_index"] == report["chemical_state_index"] == 0
    assert report["changed_fields"] == []
    assert json.loads(json.dumps(report, allow_nan=False)) == report
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    assert view.operations[0]["outputs"]["parameterization_verification"] == report
    cross = msm.molecular_mechanics.get_non_bonded_partition_energies(
        model, [0, 1], [2, 3]
    )
    assert cross["status"] == "evaluated"
    for key in ("atom_map_sha256", "coordinates_nm_sha256", "system_sha256"):
        assert report["observed"][key] == cross[key]
    report["expected"].clear()
    assert verify(source, model)["status"] == "verified"


def test_system_substitution_and_independent_recipe_change():
    source = msm.build.build_peptide("AceAlaNme")
    model = build(source, {}, **OPTIONS)
    other = build(source, {}, **OPTIONS, reaction_field_dielectric=20.0)
    assert verify(source, model)["status"] == "verified"
    assert verify(source, other)["status"] == "verified"
    stale = dict(model, system=other["system"])
    assert stale["report"]["reaction_field_dielectric"]["effective"] == pytest.approx(
        78.3
    )
    check = verify(source, stale)
    assert check["status"] == "mismatch" and check["reason"] == "changed_system"
    assert check["changed_fields"] == ["system_sha256"]
    model["report"]["reaction_field_dielectric"]["effective"] = 20.0
    assert verify(source, model)["changed_fields"] == ["recipe_sha256"]


def test_replica_geometry_and_indexed_source(original):
    source, model = original
    moved = source.copy()
    moved.structures.set_coordinates(
        value=source.structures.get_coordinates() + puw.quantity(0.2, "nm")
    )
    check = verify(moved, model)
    assert check["changed_fields"] == ["source_coordinates_nm_sha256"]
    replica = build(moved, {}, **OPTIONS)
    assert verify(moved, replica)["status"] == "verified"
    a, b = (m["report"]["identity"] for m in (model, replica))
    for k in ("chemistry_sha256", "system_sha256", "recipe_sha256", "atom_map_sha256"):
        assert a[k] == b[k]
    assert a["coordinates_nm_sha256"] != b["coordinates_nm_sha256"]
    changed = dict(model, coordinates=replica["coordinates"])
    assert verify(source, changed)["changed_fields"] == ["coordinates_nm_sha256"]
    assert verify(moved, changed)["status"] == "mismatch"

    ensemble = msm.concatenate_structures([source, moved])
    with puw.context(standard_units=["angstrom", "ps"]):
        selected = build(ensemble, {}, structure_indices=1, **OPTIONS)
    assert verify(ensemble, selected)["status"] == "verified"
    selected["report"]["structure_index"] = 0
    assert "scope_sha256" in verify(ensemble, selected)["changed_fields"]


@pytest.mark.parametrize(
    "key",
    ["formal_charge", "bond", "atom_id", "group_name", "bond_order"],
)
def test_independent_source_chemistry_changes(original, key):
    source, model = original
    changed = source.copy()
    if key == "bond":
        changed.chemical_states.remove_bonds([0])
    elif key == "group_name":
        changed.topology.groups.loc[1, "group_name"] = "OTHER"
    elif key == "atom_id":
        changed.topology.atoms.loc[0, "atom_id"] = "X"
    elif key == "formal_charge":
        msm.set(changed, selection=[0], formal_charge=[1])
    elif key == "bond_order":
        msm.set(changed, element="bond", selection=[0], bond_order=[2])
    check = verify(changed, model)
    assert check["status"] == "mismatch" and check["changed_fields"] == [
        "chemistry_sha256"
    ]
    assert verify(source, model)["status"] == "verified"


@pytest.mark.parametrize(
    "field", ["partial_charge", "atom_ff_type", "particle_parameters"]
)
def test_working_values_have_independent_evidence(original, field):
    source, model = original
    changed = source.copy()
    n = changed.topology.n_atoms
    if field == "particle_parameters":
        value = dict(
            atom_to_particle=np.arange(n),
            mass=puw.quantity(np.ones(n), "Da"),
            charge=puw.quantity(np.zeros(n), "elementary_charge"),
            sigma=puw.quantity(np.zeros(n), "nm"),
            epsilon=puw.quantity(np.zeros(n), "kJ/mol"),
        )
    elif field == "partial_charge":
        value = np.ones(n)
    else:
        value = ["CT"] * n
    msm.set(changed, **{field: value})
    check = verify(changed, model)
    assert check["status"] == "verified"
    assert check["observed"] == check["expected"]
    stored = check["stored_parameters"]
    assert stored["changed"]
    assert stored["construction_sha256"] == model["report"]["stored_parameters_sha256"]
    assert stored["current_sha256"] != stored["construction_sha256"]
    assert not verify(source, model)["stored_parameters"]["changed"]
    # A concurrent state edit must still fail verification.
    msm.set(changed, selection=[0], formal_charge=[1])
    check = verify(changed, model)
    assert check["status"] == "mismatch" and check["changed_fields"] == [
        "chemistry_sha256"
    ]
    assert check["stored_parameters"] == stored


@pytest.mark.parametrize(
    "key",
    [
        "source_to_output_atom_indices",
        "output_to_source_atom_indices",
        "source_to_representative_atom_indices",
        "output_atom_ids",
        "source_atom_names",
    ],
)
def test_mutation_of_each_immediate_map_axis(original, key):
    source, model = original
    altered = dict(model, report=deepcopy(model["report"]))
    values = altered["report"]["atom_map"][key]
    i = next(i for i in range(1, len(values)) if values[i] != values[0])
    values[0], values[i] = values[i], values[0]
    check = verify(source, altered)
    assert (
        check["status"] == "mismatch"
        and "immediate_map_sha256" in check["changed_fields"]
    )


def test_exported_residue_and_system_particle_mutations(original):
    source, model = original
    changed = dict(model, topology=deepcopy(model["topology"]))
    next(changed["topology"].residues()).name = "OTHER"
    assert verify(source, changed)["changed_fields"] == ["topology_sha256"]
    changed = dict(model, system=deepcopy(model["system"]))
    changed["system"].setParticleMass(0, 2.5)
    assert verify(source, changed)["changed_fields"] == ["system_sha256"]


def test_missing_or_invalid_evidence_and_invalid_units(original):
    source, model = original
    missing = dict(model, report=dict(model["report"]))
    del missing["report"]["stored_parameters_sha256"]
    check = verify(source, missing)
    assert check["status"] == "verified" and check["stored_parameters"] is None
    previous = dict(model, report=deepcopy(model["report"]))
    previous["report"]["identity"]["schema"] = (
        "molsysmt.openmm_parameterization_identity@1"
    )
    assert verify(source, previous)["reason"] == "invalid_identity"
    legacy = dict(model, report=dict(model["report"]))
    del legacy["report"]["identity"]
    assert verify(source, legacy)["reason"] == "missing_identity"
    legacy["report"]["identity"] = {}
    assert verify(source, legacy)["reason"] == "invalid_identity"
    for coords in (
        None,
        np.zeros((1, 22, 3)),
        puw.quantity(np.zeros((1, 22, 3)), "ps"),
        puw.quantity(np.full((1, 22, 3), np.nan), "nm"),
    ):
        check = verify(source, dict(model, coordinates=coords))
        assert check["status"] == "unevaluated" and check["observed"] is None
        json.dumps(check, allow_nan=False)


def test_state_and_structure_association_are_checked(original):
    source, _ = original
    ensemble = msm.concatenate_structures([source, source.copy()])
    states = ensemble.chemical_states
    state = states.append_state()
    endpoints = states.get_bonds(chemical_state=0)[
        ["atom1_index", "atom2_index"]
    ].to_numpy(dtype=int)
    states.add_bonds(endpoints, chemical_state=state)
    msm.set(ensemble, structure_chemical_state_index=[0, state])
    model = build(
        ensemble, {}, structure_indices=1, chemical_state="structure", **OPTIONS
    )
    report = verify(ensemble, model)
    assert report["status"] == "verified" and report["chemical_state_index"] == state
    msm.set(ensemble, structure_chemical_state_index=[0, 0])
    assert verify(ensemble, model)["changed_fields"] == ["scope_sha256"]
    msm.set(ensemble, structure_chemical_state_index=[0, state])
    states.remove_bonds([0], chemical_state=0)
    assert verify(ensemble, model)["status"] == "verified"
    states.remove_bonds([0], chemical_state=state)
    assert verify(ensemble, model)["changed_fields"] == ["chemistry_sha256"]


def test_coordinate_digest_in_physical_units(original):
    source, _ = original
    source = source.copy()
    # Every multiple of 0.5 nm has an exact round trip through angstroms here.
    xyz = np.arange(3 * source.topology.n_atoms, dtype=float).reshape(1, -1, 3) * 0.5
    source.structures.set_coordinates(value=puw.quantity(xyz, "nm"))
    model = build(source, {}, **OPTIONS)
    coords = puw.get_value(model["coordinates"], to_unit="nm")
    model["coordinates"] = puw.quantity(coords * 10, "angstrom")
    assert verify(source, model)["status"] == "verified"
    model["coordinates"] = puw.quantity(coords, "angstrom")
    assert verify(source, model)["changed_fields"] == ["coordinates_nm_sha256"]
    model["report"]["cutoff_distance"] = puw.quantity(1, "ps")
    assert verify(source, model)["status"] == "unevaluated"
