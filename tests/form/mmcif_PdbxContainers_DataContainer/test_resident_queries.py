"""Receive the complete declared surface of a parsed container on its native axes."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt.form import _dict_modules

from .test_declared_covalent_links import source_with_link
from .test_primary_occupancy import _container
from .test_structure_ids import source_with_labels

FIELDS = {
    "atom": (
        "atom_id",
        "atom_name",
        "atom_index",
        "atom_type",
        "isotope",
        "formal_charge",
        "occupancy",
        "b_factor",
        "alternate_location",
        "coordinates",
        "velocities",
        "bonded_atoms",
        "inner_bonded_atoms",
    ),
    "group": ("group_index", "group_id", "group_type", "group_name"),
    "chain": ("chain_index", "chain_id", "chain_type", "chain_name"),
    "entity": ("entity_index", "entity_id", "entity_type", "entity_name"),
    "component": (
        "component_index",
        "component_id",
        "component_type",
        "component_name",
    ),
    "molecule": ("molecule_index", "molecule_id", "molecule_type", "molecule_name"),
    "bond": (
        "bond_index",
        "bond_type",
        "bond_order",
        "bond_is_aromatic",
        "bond_is_conjugated",
        "bond_evidence",
    ),
    "system": (
        "n_atoms",
        "n_components",
        "n_chains",
        "n_bonds",
        "n_inner_bonds",
        "n_molecules",
        "n_entities",
        "n_groups",
        "n_structures",
        "n_ions",
        "n_waters",
        "n_saccharides",
        "n_small_molecules",
        "n_proteins",
        "n_peptides",
        "n_amino_acids",
        "n_nucleotides",
        "n_dnas",
        "n_rnas",
        "n_polysaccharides",
        "n_lipids",
        "n_bioassemblies",
        "bioassembly",
        "inner_bond_index",
        "bonded_atom_pairs",
        "inner_bonded_atom_pairs",
        "connectivity_completeness",
        "box",
        "box_lengths",
        "box_volume",
        "box_angles",
        "box_shape",
        "structure_index",
        "structure_id",
        "time",
    ),
}


def test_inventory():
    adapter = _dict_modules["mmcif.PdbxContainers.DataContainer"]
    assert {key for group in FIELDS.values() for key in group} == {
        key for key, value in adapter.attributes.items() if value
    }


@pytest.mark.parametrize("element,names", FIELDS.items())
def test_individual_and_grouped_queries(element, names):
    source = source_with_link()
    sites = source.getObj("atom_site")
    sites.setValue("0", "pdbx_formal_charge", 0)
    sites.setValue("0", "occupancy", 0)
    sites.setValue("?", "B_iso_or_equiv", 0)
    native = msm.convert(source)
    grouped = msm.get(
        source, element=element, output_type="dictionary", **dict.fromkeys(names, True)
    )
    for name in names:
        assert msm.has_attribute(source, name, include_none=True)
        assert msm.has_attribute(source, name) == msm.has_attribute(native, name), name
        reference = msm.get(native, element=element, **{name: True})
        separate = msm.get(source, element=element, **{name: True})
        for result in (separate, grouped[name]):
            if puw.is_quantity(reference):
                result = puw.get_value(result, to_unit=puw.get_unit(reference))
                np.testing.assert_allclose(
                    result, puw.get_value(reference), err_msg=name
                )
            else:
                np.testing.assert_equal(result, reference, err_msg=name)


def test_availability_and_inference_policy():
    source = _container([[0.0, 1.0]], omit_occupancy=True)
    for field in (
        "time",
        "velocities",
        "box",
        "occupancy",
        "formal_charge",
        "alternate_location",
        "bioassembly",
    ):
        assert not msm.has_attribute(source, field), field
        assert msm.get(source, **{field: True}) is None
    for policy in (True, False):
        expected = msm.get(
            msm.convert(source, get_missing_bonds=policy),
            connectivity_completeness=True,
        )
        assert (
            msm.get(source, connectivity_completeness=True, get_missing_bonds=policy)
            == expected
        )
        assert msm.get(
            source,
            n_bonds=True,
            connectivity_completeness=True,
            get_missing_bonds=policy,
        ) == [0, expected]


def test_assigned_formal_charge_does_not_create_mechanical_charges():
    source = source_with_link()
    source.getObj("atom_site").setValue("1", "pdbx_formal_charge", 0)
    provider = _dict_modules[msm.get_form(source)]
    assert msm.get(source, formal_charge=True)[0] == 1
    assert not msm.has_attribute(source, "partial_charge")
    assert msm.get(source, partial_charge=True) is None
    assert provider.get_partial_charge_from_atom(source, indices=[0]) is None
    assert source.getObj("atom_site").getValue("pdbx_formal_charge", 0) == "1"


def test_selected_atom_fields_and_identifiers_are_aligned():
    source = source_with_labels(["017", "2", "51"])
    sites = source.getObj("atom_site")
    sites.setValue("D", "type_symbol", 0)
    sites.setValue("D", "type_symbol", 2)
    sites.setValue("D", "type_symbol", 4)
    data = msm.get(
        source,
        selection=[1, 0, 1],
        atom_id=True,
        isotope=True,
        structure_id=True,
        occupancy=True,
        coordinates=True,
        structure_indices=[2, 0],
        output_type="dictionary",
    )
    assert data["atom_id"] == ["4", "3", "4"]
    assert data["isotope"] == [None, 2, None]
    assert list(data["structure_id"]) == ["51", "2"]
    np.testing.assert_allclose(
        puw.get_value(data["coordinates"], to_unit="angstrom")[:, :, 0],
        [[31, 30, 31], [21, 20, 21]],
    )
    np.testing.assert_allclose(data["occupancy"], [[1, 0.8, 1]] * 2)


def test_mixed_query_decodes_once_and_respects_later_edits(monkeypatch):
    from importlib import import_module

    reader = import_module(
        "molsysmt.form.mmcif_PdbxContainers_DataContainer.to_molsysmt_MolSys"
    )
    read = reader.to_molsysmt_MolSys
    calls = []

    def checked(*args, **kwargs):
        calls.append(kwargs["get_missing_bonds"])
        return read(*args, **kwargs)

    monkeypatch.setattr(reader, "to_molsysmt_MolSys", checked)
    source = source_with_link()
    requests = {
        "element": "atom",
        "atom_id": True,
        "coordinates": True,
        "structure_id": True,
        "n_groups": True,
    }
    first = msm.get(
        source, output_type="dictionary", get_missing_bonds=False, **requests
    )
    source.getObj("atom_site").setValue("22", "Cartn_x", 0)
    second = msm.get(source, output_type="dictionary", **requests)
    assert calls == [False, True]
    assert first["atom_id"] == second["atom_id"] == ["1", "2"]
    assert list(first["structure_id"]) == ["1"]
    assert puw.get_value(first["coordinates"], to_unit="angstrom")[0, 0, 0] == 10
    assert puw.get_value(second["coordinates"], to_unit="angstrom")[0, 0, 0] == 22
