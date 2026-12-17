"""Check native mechanics queries and edits on the same public attributes."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt.native import MolecularMechanics, MolSys
from tests.basic.get.test_mechanical_query_flags import SETTINGS

VECTORS = {
    "formal_charge": [1, 0, -1],
    "partial_charge": [0.25, 0.0, -0.25],
    "atom_ff_type": ["C", "O", "N"],
}


def _source(form):
    if form == "parent":
        return MolSys(n_atoms=3)
    if form == "native":
        return MolecularMechanics()
    if form == "typed":
        return msm.convert(
            MolecularMechanics(),
            to_form="molsysmt.MolecularMechanicsDict",
            format_version="1.0",
        )
    return {"forcefield": None}


@pytest.mark.parametrize("form", ["parent", "native", "dict", "typed"])
@pytest.mark.parametrize("name,value", (SETTINGS | VECTORS).items())
def test_read_back_each_editable_field(form, name, value):
    source = _source(form)
    msm.set(source, **{name: value})
    result = msm.get(source, **{name: True})
    if name in VECTORS:
        np.testing.assert_array_equal(result, value)
    elif msm.pyunitwizard.is_quantity(value):
        assert msm.pyunitwizard.are_close(result, value)
    else:
        assert result == value
    if name in SETTINGS:
        msm.set(source, **{name: None})
        assert msm.get(source, **{name: True}) is None


@pytest.mark.parametrize("form", ["parent", "native", "dict", "typed"])
def test_partial_edit_uses_explicit_positions_and_validates_dimensions(form):
    source = _source(form)
    msm.set(source, partial_charge=[0, 0, 0])
    msm.set(source, selection=[2, 0], partial_charge=[0.25, -0.25])
    np.testing.assert_array_equal(
        msm.get(source, partial_charge=True), [-0.25, 0, 0.25]
    )
    msm.set(source, hydrogen_mass="3 Da")
    with pytest.raises(msm.ArgumentError):
        msm.set(source, hydrogen_mass="3 nm")
    assert msm.pyunitwizard.are_close(
        msm.get(source, hydrogen_mass=True), SETTINGS["hydrogen_mass"]
    )


@pytest.mark.parametrize("form", ["native", "dict", "typed"])
def test_mechanics_formal_charge_requires_an_axis_before_a_partial_edit(form):
    source = _source(form)
    with pytest.raises(msm.ArgumentError, match="atom axis"):
        msm.set(source, selection=[1], formal_charge=[1])
    msm.set(source, formal_charge=[0, 0, 0])
    msm.set(source, selection=[2, 0], formal_charge=[1, -1])
    np.testing.assert_array_equal(msm.get(source, formal_charge=True), [-1, 0, 1])


def test_complementary_native_domains_share_one_axis_with_a_mechanics_dictionary():
    source = MolSys(n_atoms=3)
    msm.set(source, formal_charge=[0, 1, -1])
    parameters = {"partial_charge": [0.5, 0.0, -0.5]}
    merged = msm.convert(
        [source.topology, source.chemical_states, source.structures, parameters]
    )
    np.testing.assert_array_equal(msm.get(merged, formal_charge=True), [0, 1, -1])
    np.testing.assert_array_equal(
        msm.get(merged, partial_charge=True), parameters["partial_charge"]
    )


def test_parent_uses_chemical_formal_charge_even_with_a_separate_mechanics_column(
    tmp_path,
):
    source = MolSys(n_atoms=3)
    msm.set(source, formal_charge=[0, 1, -1])
    msm.set(source, partial_charge=[0.5, 0.0, -0.5])
    msm.set(source.molecular_mechanics, formal_charge=[0, 0, 0])
    path = tmp_path / "two-domains.h5msm"
    msm.convert(source, to_form=path)
    saved = msm.h5msm.read(path)
    for item in (source, saved):
        np.testing.assert_array_equal(msm.get(item, formal_charge=True), [0, 1, -1])
        np.testing.assert_array_equal(
            msm.get(item.molecular_mechanics, formal_charge=True), [0, 0, 0]
        )
        np.testing.assert_array_equal(
            msm.get(item, partial_charge=True), [0.5, 0.0, -0.5]
        )
        msm.set(item, partial_charge=[0.4, 0.1, -0.5])
        np.testing.assert_array_equal(msm.get(item, formal_charge=True), [0, 1, -1])


@pytest.mark.parametrize("form", ["native", "dict", "typed"])
@pytest.mark.parametrize("first", [True, False])
def test_companion_axis_checked_before_reads_edits_and_selections(form, first):
    system = MolSys(n_atoms=3)
    parameters = _source(form)
    msm.set(parameters, partial_charge=[0.1, -0.1])
    parts = [parameters, system] if first else [system, parameters]
    for action in (
        lambda: msm.get(parts, partial_charge=True),
        lambda: msm.get(parts, selection=[0], partial_charge=True),
        lambda: msm.set(parts, selection=[0], partial_charge=[0.2]),
        lambda: msm.convert(parts, selection=[0]),
    ):
        with pytest.raises(msm.StructuralInconsistencyError):
            action()
    np.testing.assert_array_equal(msm.get(parameters, partial_charge=True), [0.1, -0.1])


@pytest.mark.parametrize("form", ["native", "dict", "typed"])
@pytest.mark.parametrize("element", [None, "atom"])
def test_first_companion_column_uses_the_whole_parent_axis(form, element):
    system, parameters = MolSys(n_atoms=3), _source(form)
    parts = (system, parameters)
    with pytest.raises(msm.ArgumentError):
        msm.set(parts, element=element, partial_charge=[0.1, -0.1])
    assert not msm.has_attribute(parameters, "partial_charge")
    msm.set(
        parts,
        element=element,
        selection=[2, 0],
        partial_charge=msm.pyunitwizard.quantity([0.25, -0.25], "elementary_charge"),
    )
    assert msm.get(parameters, n_atoms=True) == 3
    np.testing.assert_array_equal(
        msm.get(parts, selection=[0, 2], partial_charge=True), [-0.25, 0.25]
    )
    assert msm.get(system, partial_charge=True) is None
    charges = msm.get(parameters, partial_charge=True)
    if form == "dict":
        assert charges[1] is None
    else:
        assert charges.dtype == np.float64 and np.isnan(charges[1])


@pytest.mark.parametrize("form", ["native", "dict", "typed"])
@pytest.mark.parametrize("first", [True, False])
def test_chemical_state_owns_formal_charge_alongside_mechanics(form, first):
    system, parameters = MolSys(n_atoms=3), _source(form)
    parts = [parameters, system] if first else [system, parameters]
    msm.set(parameters, formal_charge=[2, 0, -2])
    assert msm.where_is_attribute(parts, "formal_charge")[0] is system
    assert not msm.has_attribute(parts, "formal_charge")
    assert "formal_charge" not in msm.get_attributes(parts)
    assert msm.get(parts, formal_charge=True) is None
    msm.set(parts, formal_charge=[1, 0, -1])
    assert msm.has_attribute(parts, "formal_charge")
    assert "formal_charge" in msm.get_attributes(parts)
    np.testing.assert_array_equal(msm.get(parts, formal_charge=True), [1, 0, -1])
    np.testing.assert_array_equal(msm.get(system, formal_charge=True), [1, 0, -1])
    np.testing.assert_array_equal(msm.get(parameters, formal_charge=True), [2, 0, -2])


@pytest.mark.parametrize("form", ["native", "typed"])
def test_first_particle_table_uses_parent_atom_count_not_particle_count(form):
    parent, parameters = MolSys(n_atoms=3), _source(form)
    q = msm.pyunitwizard.quantity
    table = dict(
        atom_to_particle=[1, 0],
        mass=q([12, 1, 1, 0], "Da"),
        charge=q([0, 0, 0, 0], "elementary_charge"),
        sigma=q([0] * 4, "nm"),
        epsilon=q([0] * 4, "kJ/mol"),
    )
    with pytest.raises(msm.ArgumentError):
        msm.set([parent, parameters], particle_parameters=table)
    assert not msm.has_attribute(parameters, "particle_parameters")
    table["atom_to_particle"] = [1, 0, 2]
    msm.set([parent, parameters], particle_parameters=table)
    assert msm.get(parameters, n_atoms=True) == 3
    assert msm.get(parameters, n_particles=True) == 4
    assert not msm.has_attribute(parent, "particle_parameters")


def test_equal_length_columns_are_positional_but_saved_sets_check_order():
    source = MolSys(n_atoms=3)
    msm.set(
        source,
        atom_id=["A", "B", "C"],
        formal_charge=[1, 0, -1],
        partial_charge=[0.5, 0, -0.5],
    )
    saved = source.copy()
    saved.save_mechanical_parameters()
    companion = saved.molecular_mechanics
    order = [2, 0, 1]
    moved = msm.permute_atoms(source, order)
    mismatched = msm.convert([moved, companion])
    np.testing.assert_array_equal(
        msm.get(mismatched, partial_charge=True), [0.5, 0, -0.5]
    )
    snapshot, check = mismatched.get_mechanical_parameters(0, return_report=True)
    assert snapshot is None and check["status"] == "stale"
    aligned = msm.permute_atoms(msm.convert([source, companion]), order)
    assert list(msm.get(aligned, element="atom", atom_id=True)) == ["C", "A", "B"]
    snapshot, check = aligned.get_mechanical_parameters(0, return_report=True)
    assert check["status"] == "matched"
    np.testing.assert_array_equal(snapshot.partial_charge, [-0.5, 0.5, 0])
    np.testing.assert_array_equal(
        msm.get(aligned, partial_charge=True), snapshot.partial_charge
    )


def test_conflicting_flat_mechanics_columns_fail_even_on_scalar_read():
    bad = {"partial_charge": [1, 0, -1], "atom_ff_type": ["CT", "CT"]}
    with pytest.raises(msm.StructuralInconsistencyError):
        msm.get([MolSys(n_atoms=3), bad], n_atoms=True)
