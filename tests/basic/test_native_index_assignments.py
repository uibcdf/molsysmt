"""Distinguish positional indices from assignments of parent membership."""

import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError
from tests.native.test_topology_operations import build_minimal_chemical_molsys


@pytest.fixture(params=["MolSys", "MolSysDict", "Topology", "TopologyDict"])
def inventory(request):
    item = build_minimal_chemical_molsys()
    return msm.convert(item, to_form="molsysmt." + request.param)


@pytest.mark.parametrize("element", ["atom", "group", "molecule", "chain", "entity"])
def test_native_positions_reject_renumbering(inventory, element):
    key = f"{element}_index"
    before = msm.get(inventory, element=element, **{key: True})
    msm.set(inventory, element=element, selection=[0], **{key: [0]})
    with pytest.raises(ArgumentError, match="position"):
        msm.set(inventory, element=element, selection=[0], **{key: [1]})
    assert msm.get(inventory, element=element, **{key: True}) == before


def test_assign_chain_through_groups(inventory):
    msm.set(inventory, element="group", selection=[1, 0], chain_index=[0, 1])
    assert msm.get(inventory, element="atom", chain_index=True) == [1, 1, 0, 0]
    with pytest.raises(ArgumentError):
        msm.set(inventory, element="group", selection=[1, 0], chain_index=[1, 17])
    assert msm.get(inventory, element="atom", chain_index=True) == [1, 1, 0, 0]


@pytest.mark.parametrize("form", ["molsysmt.MolSys", "molsysmt.MolSysDict"])
def test_assign_component_through_groups(form):
    item = msm.convert(build_minimal_chemical_molsys(), to_form=form)
    before = msm.get(item, element="atom", molecule_index=True)
    with pytest.raises(ArgumentError, match="position"):
        msm.set(item, element="component", selection=[0], component_index=[1])
    msm.set(
        item,
        element="group",
        selection=[1, 0],
        component_index=[0, 1],
        chemical_state=0,
    )
    assert msm.get(item, element="atom", component_index=True) == [1, 1, 0, 0]
    assert msm.get(item, element="atom", molecule_index=True) == before


@pytest.mark.parametrize("field", ["chain_index", "component_index"])
def test_no_implicit_choice_when_projecting_to_atoms(field):
    item = build_minimal_chemical_molsys()
    before = msm.get(item, element="atom", **{field: True})
    with pytest.raises(ArgumentError):
        msm.set(item, element="group", selection=[0, 0], **{field: [0, 1]})
    assert msm.get(item, element="atom", **{field: True}) == before
