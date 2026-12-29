"""Compare MDAnalysis source positions, retained graph rows and independent copies."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import NotWithThisFormError


@pytest.fixture(params=["topology", "universe", "view"])
def item(request, rich_universe):
    if request.param == "topology":
        return rich_universe._topology
    if request.param == "universe":
        return rich_universe
    return rich_universe.atoms[[3, 1, 2]]


def test_absent_and_empty_graph_have_distinct_observations(item, rich_universe):
    from MDAnalysis.core.topologyattrs import Bonds

    rich_universe.del_TopologyAttr("bonds")
    assert not msm.has_attribute(item, "n_bonds")
    assert msm.get(item, n_bonds=True, n_components=True) == [None, None]
    assert msm.get(item, element="atom", bonded_atoms=True) is None
    with pytest.raises(NotWithThisFormError):
        list(msm.Iterator(item, element="component", atom_index=True))
    with pytest.raises(NotWithThisFormError):
        msm.select(item, 'atom_name=="absent"', element="bond")
    native = msm.convert(item)
    assert native.chemical_states is None
    assert msm.get(native, n_groups=True) == 2
    if item is not rich_universe._topology:
        assert all(
            block.chemical_states is None for block in msm.Iterator(item, chunk=2)
        )

    rich_universe.add_TopologyAttr(Bonds([]))
    assert msm.has_attribute(item, "n_bonds")
    assert msm.get(item, n_bonds=True, connectivity_completeness=True) == [0, "partial"]
    assert msm.select(item, 'atom_name=="absent"', element="bond") == []
    assert msm.get(item, n_components=True) == msm.get(item, n_atoms=True)


def test_charges_without_bonds_are_preserved_without_derived_components(rich_universe):
    rich_universe.del_TopologyAttr("bonds")
    rich_universe.add_TopologyAttr("formalcharges", [0, 1, 0, -1])
    source = rich_universe.atoms[[3, 1, 2]]
    assert msm.get(source, element="atom", formal_charge=True) == [-1, 1, 0]
    assert msm.get(source, formal_charge=True) == [-1, 1, 0]
    assert msm.get(source[[0, 1, 0, 2]], formal_charge=True) == [-1, 1, -1, 0]
    native = msm.convert(source)
    assert msm.get(native, element="atom", formal_charge=True) == [1, 0, -1]
    assert msm.get(native, connectivity_completeness=True) == "unavailable"
    assert msm.get(native, element="atom", component_index=True) == [None] * 3


def test_local_selection_matches_atom_labels_and_retained_native_copy(rich_universe):
    group = rich_universe.atoms[[3, 1, 2]]
    expression = 'group_name == "L2" and atom_id == 13'
    assert msm.select(group, expression) == [0]
    assert msm.select(group, 'atom_name=="A3"', element="group") == [1]
    assert msm.select(group, 'group_name=="L2"', element="bond") == [1]
    assert msm.select(group, "name A3", syntax="MDAnalysis") == [0]
    assert msm.get(group, element="atom", selection=expression, atom_name=True) == [
        "A3"
    ]

    reader = rich_universe.trajectory
    reader[1]
    native = msm.convert(group, selection=expression, structure_indices=[2, 0])
    assert msm.get(native, element="atom", atom_id=True) == ["13"]
    np.testing.assert_allclose(
        puw.get_value(native.structures.coordinates, to_unit="angstrom"),
        reader.coordinate_array[[2, 0]][:, [3]],
    )
    assert reader.frame == 1
    # Independent native inventories use the retained parent order.
    blocks = list(msm.Iterator(group, structure_indices=[2, 0, 2], chunk=2))
    assert [block.structures.n_structures for block in blocks] == [2, 1]
    for block, frames in zip(blocks, [[2, 0], [2]], strict=True):
        assert msm.get(block, element="atom", atom_id=True) == ["11", "12", "13"]
        np.testing.assert_allclose(
            puw.get_value(block.structures.coordinates, to_unit="angstrom"),
            reader.coordinate_array[frames][:, [1, 2, 3]],
        )
    assert reader.frame == 1


def test_recorda_keeps_the_selected_occurrences(rich_universe, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    group = rich_universe.atoms[[3, 1, 3, 2]]
    result, receipt = msm.select(group, 'atom_name=="A3"', return_recorda=True)
    assert result == [0, 2]
    reopened = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    assert reopened.operations[0]["outputs"]["selection_evaluation_axis"] == {
        "indices": result
    }


def test_repeated_membership_and_neighbors_follow_local_positions(rich_universe):
    group = rich_universe.atoms[[3, 1, 3, 2]]
    assert msm.select(group, 'atom_name=="A3"') == [0, 2]
    assert msm.select(group, 'group_name=="L2"') == [0, 2, 3]
    assert msm.select(group, 'group_name=="L2"', element="bond") == [1]
    fields = dict(
        atom_index=True,
        atom_id=True,
        atom_name=True,
        atom_type=True,
        n_atoms=True,
        group_id=True,
        output_type="dictionary",
    )
    expected = {
        "atom_index": [[0, 2, 3], [1]],
        "atom_id": [["13", "13", "12"], ["11"]],
        "atom_name": [["A3", "A3", "A2"], ["A1"]],
        "atom_type": [["S", "S", "O"], ["N"]],
        "group_id": ["7", "7"],
        "n_atoms": [3, 1],
    }
    assert msm.get(group, element="group", selection=[1, 0], **fields) == expected
    assert list(
        msm.Iterator(group, element="group", selection=[1, 0], chunk=2, **fields)
    ) == [expected]
    for element in ("molecule", "chain", "entity", "component"):
        assert msm.get(group, element=element, atom_index=True) == [[0, 1, 2, 3]]

    query = dict(atom_index=True, bonded_atoms=True, bond_index=True)
    assert msm.get(group, element="atom", **query) == [
        [0, 1, 2, 3],
        [[3], [3], [3], [0, 1, 2]],
        [[1], [0], [1], [0, 1]],
    ]
    assert list(msm.Iterator(group, selection=[3, 0, 3], chunk=2, **query)) == [
        [[3, 0], [[0, 1, 2], [3]], [[0, 1], [1]]],
        [[3], [[0, 1, 2]], [[0, 1]]],
    ]
    # Repeating a parent cannot double the physical bond count or make an
    # arbitrary choice between two equally valid local endpoint positions.
    assert msm.get(group, n_bonds=True) == 2
    assert msm.get(group, element="bond", selection=[0], bonded_atom_pairs=True) == [
        [1, 3]
    ]
    with pytest.raises(NotWithThisFormError, match="repeated endpoint"):
        msm.get(group, element="bond", bonded_atom_pairs=True)
    with pytest.raises(NotWithThisFormError, match="repeated endpoint"):
        msm.Iterator(group, element="bond", bonded_atom_pairs=True)


def test_empty_view_keeps_an_empty_axis(rich_universe):
    source = rich_universe.atoms[[]]
    assert msm.select(source, 'group_name=="L2"') == []
    assert msm.get(source, n_atoms=True, n_bonds=True, n_structures=True) == [0, 0, 3]
    assert list(msm.Iterator(source, atom_name=True, group_index=True)) == []
    assert list(msm.Iterator(source, element="group", atom_index=True)) == []
    assert [
        block.shape for block in msm.Iterator(source, chunk=2, coordinates=True)
    ] == [(2, 0, 3), (1, 0, 3)]


def test_inventory_and_graph_queries_do_not_visit_frames(
    item, rich_universe, monkeypatch
):
    universe = rich_universe
    view = msm.get_form(item) == "MDAnalysis.AtomGroup"

    def forbid(index):
        pytest.fail(f"inventory read touched frame {index}")

    monkeypatch.setattr(universe.trajectory, "_read_frame", forbid)
    if item is not universe._topology:
        assert msm.get(item, n_atoms=True, n_bonds=True, n_structures=True) == [
            3 if view else 4,
            2 if view else 3,
            3,
        ]
    assert msm.select(item, 'group_name=="L2"', element="bond") == (
        [1] if view else [2]
    )
    pairs = [[1, 2], [2, 0]] if view else [[0, 1], [1, 2], [2, 3]]
    assert msm.get(item, element="bond", bonded_atom_pairs=True) == pairs
    assert list(
        msm.Iterator(
            item,
            element="bond",
            selection=[1, 0, 1],
            bond_index=True,
            bonded_atom_pairs=True,
            chunk=2,
        )
    ) == [[[1, 0], [pairs[1], pairs[0]]], [[1], [pairs[1]]]]
    assert list(msm.Iterator(item, element="component", atom_index=True)) == [
        [list(range(3 if view else 4))]
    ]
    assert list(
        msm.Iterator(item, selection='group_name=="L2"', bonded_atoms=True, chunk=2)
    ) == [[[2], [0, 1]] if view else [[1, 3], [2]]]


def test_unsupported_writes_do_not_edit_the_parent(item, rich_universe):
    reader = rich_universe.trajectory
    reader[1]
    coordinates = reader.coordinate_array.copy()
    names = rich_universe.atoms.names.copy()
    with pytest.raises(NotWithThisFormError, match="atom_name"):
        msm.set(item, element="atom", selection=[0], atom_name=["edited"])
    if item is not rich_universe._topology:
        with pytest.raises(NotWithThisFormError, match="coordinates"):
            msm.set(
                item,
                element="atom",
                selection=[0],
                structure_indices=[2],
                coordinates=puw.quantity(np.zeros((1, 1, 3)), "nm"),
            )
    assert reader.frame == 1
    np.testing.assert_array_equal(rich_universe.atoms.names, names)
    np.testing.assert_array_equal(reader.coordinate_array, coordinates)
