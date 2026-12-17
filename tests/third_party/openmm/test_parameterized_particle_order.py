"""Verify mapped OpenMM export and inverse projection on independent axes."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw

openmm = pytest.importorskip("openmm")
build = msm.third_party.openmm.build_parameterized_system
RECIPE = dict(
    forcefield="AMBER14",
    implicit_solvent=None,
    non_bonded_method="CutoffNonPeriodic",
    cutoff_distance="1 nm",
    constraints=None,
    rigid_water=False,
    remove_cm_motion=False,
)


def _xyz(source):
    return puw.get_value(source.structures.coordinates, to_unit="nm")


def _energy(model):
    context = msm.convert(
        model["system"],
        to_form="openmm.Context",
        coordinates=model["coordinates"],
        platform="Reference",
    )
    return (
        context.getState(getEnergy=True)
        .getPotentialEnergy()
        .value_in_unit(openmm.unit.kilojoule_per_mole)
    )


@pytest.fixture
def interleaved():
    original = msm.build.build_peptide("AceAlaNme")
    heavy = msm.select(original, 'atom_type != "H"')
    hydrogens = msm.select(original, 'atom_type == "H"')
    stage = msm.permute_atoms(original, [*heavy, *hydrogens], return_report=True)
    source = stage["molecular_system"]
    order = np.concatenate(msm.get(source, element="group", atom_index=True))
    assert not np.array_equal(order, np.argsort(order))
    return source, order, original, stage["report"]


def test_particle_order_coordinates_bonds_and_energy(interleaved):
    source, order, original, stage = interleaved
    before = _xyz(source).copy()
    inventory = source.topology.atoms.copy()
    bonds = source.chemical_states.get_bonds().copy()
    model = build(source, {1: "ALA"}, atom_maps=[stage], **RECIPE)
    report = model["report"]
    direct = report["atom_map"]
    inverse = direct["output_to_source_atom_indices"]
    forward = direct["source_to_output_atom_indices"]
    assert report["particle_order"] == "group_index"
    assert report["group_templates"] == {1: "ALA"}
    assert report["n_mapped_bonds"] == len(bonds)
    assert not len(report["omitted_atom_indices"])
    np.testing.assert_array_equal(inverse, order)
    np.testing.assert_array_equal(forward, np.argsort(order))
    np.testing.assert_array_equal(
        direct["output_atom_ids"], inventory.atom_id.iloc[order]
    )
    np.testing.assert_array_equal(direct["source_atom_ids"], inventory.atom_id)
    positions = puw.get_value(model["coordinates"], to_unit="nm")
    np.testing.assert_array_equal(positions[:, forward], before)
    composed = report["source_atom_map"]
    np.testing.assert_array_equal(
        positions[:, composed["source_to_output_atom_indices"]], _xyz(original)
    )
    topology = model["topology"]
    assert [a.id for a in topology.atoms()] == inventory.atom_id.iloc[order].tolist()
    assert [a.residue.index for a in topology.atoms()] == inventory.group_index.iloc[
        order
    ].tolist()
    assert {
        tuple(sorted((inverse[i.index], inverse[j.index]))) for i, j in topology.bonds()
    } == {tuple(sorted((b.atom1_index, b.atom2_index))) for b in bonds.itertuples()}
    manual = build(msm.permute_atoms(source, order), {1: "ALA"}, **RECIPE)
    assert manual["report"]["particle_order"] == "identity"
    for key in ("source_to_output_atom_indices", "output_to_source_atom_indices"):
        np.testing.assert_array_equal(
            manual["report"]["atom_map"][key], np.arange(len(order))
        )
    assert _energy(model) == _energy(manual)
    assert _energy(model) == pytest.approx(
        _energy(build(original, {}, **RECIPE)), abs=1e-8, rel=1e-12
    )
    np.testing.assert_array_equal(_xyz(source), before)
    assert source.topology.atoms.equals(inventory)
    assert source.chemical_states.get_bonds().equals(bonds)


def test_selected_structure_state_and_display_units(interleaved):
    source, order, _, _ = interleaved
    other = source.copy()
    other.structures.set_coordinates(value=puw.quantity(_xyz(source) + 0.3, "nm"))
    ensemble = msm.concatenate_structures([source, other])
    states = ensemble.chemical_states
    state = states.append_state()
    pairs = states.get_bonds(chemical_state=0)[["atom1_index", "atom2_index"]].to_numpy(
        dtype=int
    )
    states.add_bonds(pairs, chemical_state=state)
    msm.set(ensemble, structure_chemical_state_index=[0, state])
    with puw.context(standard_units=["angstrom", "ps"]):
        model = build(
            ensemble, {}, structure_indices=1, chemical_state="structure", **RECIPE
        )
    assert model["report"]["structure_index"] == 1
    assert model["report"]["chemical_state_index"] == state
    assert model["report"]["n_mapped_bonds"] == len(pairs)
    np.testing.assert_allclose(
        puw.get_value(model["coordinates"], to_unit="nm"),
        _xyz(other)[:, order],
        rtol=1e-15,
        atol=0,
    )
    assert ensemble.structures.n_structures == 2


@pytest.mark.parametrize("all_atoms", [False, True])
def test_minimize_on_source_axis(interleaved, all_atoms):
    source, order, _, _ = interleaved
    before = _xyz(source).copy()
    grouped = msm.permute_atoms(source, order)
    forward = np.argsort(order)
    moved = np.flatnonzero(forward != np.arange(len(order)))
    mobile = np.arange(len(order)) if all_atoms else moved[[2, 0]]
    fixed = np.setdiff1d(np.arange(len(order)), mobile)
    minimize = msm.molecular_mechanics.potential_energy_minimization
    options = dict(platform="Reference", max_iterations=3, return_report=True)
    result = minimize(
        source,
        prepared_model=build(source, {}, **RECIPE),
        mobile_selection="all" if all_atoms else mobile,
        **options,
    )
    expected = minimize(
        grouped,
        prepared_model=build(grouped, {}, **RECIPE),
        mobile_selection="all" if all_atoms else forward[mobile],
        **options,
    )
    after = _xyz(result["molecular_system"])
    assert np.any(after[:, mobile] != before[:, mobile])
    np.testing.assert_array_equal(
        result["report"]["mobile_particle_indices"], forward[mobile]
    )
    np.testing.assert_array_equal(after[:, fixed], before[:, fixed])
    np.testing.assert_array_equal(after, _xyz(expected["molecular_system"])[:, forward])
    np.testing.assert_array_equal(_xyz(source), before)


def test_mapped_export_rejects_split_group():
    source = msm.merge([msm.build.build_peptide("AceAlaNme") for _ in range(2)])
    source.topology.atoms.loc[1, "chain_index"] = 1
    with pytest.raises(msm.StructuralInconsistencyError, match="single chain"):
        build(source, {}, **RECIPE)


def test_export_rejects_incomplete_inventory(interleaved):
    source = interleaved[0]
    source.topology.atoms.loc[0, "group_index"] = None
    with pytest.raises(msm.StructuralInconsistencyError, match="declared group"):
        build(source, {}, **RECIPE)


def test_export_refuses_missing_bond(interleaved, monkeypatch):
    source = interleaved[0]
    monkeypatch.setattr(openmm.app.Topology, "addBond", lambda *args, **kwargs: None)
    with pytest.raises(msm.StructuralInconsistencyError, match="mapped bonds"):
        build(source, {}, **RECIPE)


def test_recorda_captures_verified_export_axes(interleaved, monkeypatch, tmp_path):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source, order, _, stage = interleaved
    model, view = build(source, {}, atom_maps=[stage], **RECIPE, return_recorda=True)
    outputs = view.operations[0]["outputs"]
    assert outputs["particle_axes"]["output_to_source_atom_indices"] == order.tolist()
    assert (
        outputs["particle_axes"]["source_to_output_atom_indices"]
        == np.argsort(order).tolist()
    )
    facts = outputs["openmm_parameterization"]
    assert facts["source_atom_map_sha256"] == model["report"]["source_atom_map_sha256"]
    assert facts["source_atom_map_sha256"] != facts["identity"]["atom_map_sha256"]
    assert facts["particle_order"] == "group_index"
    assert facts["n_omitted_atoms"] == 0
    assert facts["n_mapped_bonds"] == model["topology"].getNumBonds()
