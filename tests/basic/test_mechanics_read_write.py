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
