"""Check graph projections, arbitrary provider keys and positional atom queries."""

import networkx as nx
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, NotWithThisFormError

EDGES = {
    (source, "networkx.Graph")
    for source in (
        "networkx.Graph",
        "openmm.Topology",
        "molsysmt.Topology",
        "molsysmt.MolSys",
    )
}


def graph():
    item = nx.Graph()
    item.add_node("N", atom_name="A", atom_id=15)
    item.add_node((3, 1), atom_name="B", atom_id="007")
    item.add_node(0, atom_name="C")
    item.add_edge(0, (3, 1), bond_id="beta")
    item.add_edge("N", (3, 1), bond_id=17)
    return item


@pytest.mark.parametrize("origin, target", sorted(EDGES))
def test_direct_and_public_graph(origin, target, builder_pdb_molsys):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    for direct in (False, True):
        if origin == "networkx.Graph":
            item, options = graph(), {}
        else:
            if origin == "openmm.Topology":
                pytest.importorskip("openmm")
            item = msm.convert(builder_pdb_molsys, to_form=origin)
            options = {"atom_indices" if direct else "selection": [3, 2, 1]}
        result = (
            _execute_direct(origin, target, item, **options)
            if direct
            else msm.convert(item, to_form=target, **options)
        )
        assert msm.get_form(result) == target
        if origin == target:
            assert result is not item
            assert list(result.nodes(data=True)) == list(graph().nodes(data=True))
            assert list(result.edges(data=True)) == list(graph().edges(data=True))
            result.nodes["N"]["atom_name"] = "changed"
            assert item.nodes["N"]["atom_name"] == "A"
            continue
        assert list(result) == [0, 1, 2]
        assert msm.get(result, element="atom", atom_name=True) == ["CA", "C", "O"]
        expected_pairs = [] if origin == "molsysmt.Topology" else [[0, 1]]
        assert msm.get(result, bonded_atom_pairs=True) == expected_pairs
        assert msm.get(item, n_atoms=True) == 4


def test_graph_keys_never_supply_atom_indices_or_ids():
    item = graph()
    assert msm.get(item, element="atom", atom_index=True) == [0, 1, 2]
    assert msm.get(item, element="atom", selection=[2, 1, 0, 2], atom_id=True) == [
        None,
        "007",
        "15",
        None,
    ]
    assert msm.get(item, element="atom", selection=[2, 1], bonded_atoms=True) == [
        [1],
        [2, 0],
    ]
    assert msm.get(item, element="atom", selection=[1, 2], bond_index=True) == [
        [0, 1],
        [1],
    ]
    assert msm.get(item, element="bond", selection=[1, 0], bond_id=True) == [
        "beta",
        "17",
    ]
    assert msm.get(item, element="bond", selection=[1, 0], bonded_atom_pairs=True) == [
        [1, 2],
        [0, 1],
    ]
    assert msm.get(item, bonded_atoms=True) == [0, 1, 2]
    assert msm.get(item, bonded_atom_pairs=True) == [[0, 1], [1, 2]]
    assert not msm.has_attribute(item, "formal_charge")
    assert not msm.has_attribute(item, "coordinates")


def test_label_assignment_and_atom_snapshot():
    item = graph()
    iterator = msm.Iterator(
        item,
        element="atom",
        atom_index=True,
        atom_name=True,
        selection=[2, 0, 2],
        chunk=2,
        output_type="dictionary",
    )
    msm.set(item, selection=[2, 0], atom_name=["D", "E"], atom_id=[23, 59])
    assert list(iterator) == [
        {"atom_index": [2, 0], "atom_name": ["C", "A"]},
        {"atom_index": [2], "atom_name": ["C"]},
    ]
    assert msm.get(item, element="atom", atom_id=True) == ["59", "007", "23"]
    assert msm.get(item, element="atom", atom_name=True) == ["E", "B", "D"]
    assert list(item) == list(graph())
    assert list(item.edges) == list(graph().edges)
    with pytest.raises(NotWithThisFormError):
        msm.set(item, element="bond", bond_id=["x", "y"])
    with pytest.raises(ArgumentError):
        msm.set(item, selection=[0, 0], atom_name=["X", "Y"])
    with pytest.raises(ArgumentError):
        msm.set(item, atom_name=["X", "Y"])
    assert item.nodes["N"]["atom_name"] == "E"


def test_graph_metadata_can_be_initialized():
    item = nx.path_graph(["b", "a"])
    msm.set(item, atom_id=["2", "1"], atom_name=["Br", "C"])
    assert list(item) == ["b", "a"]
    assert list(msm.Iterator(item, atom_name=True, start=1)) == [["C"]]


def test_selected_counts_and_stored_node_charges():
    item = graph()
    assert msm.get(item, formal_charge=True) is None
    item.nodes["N"]["formal_charge"] = 0
    item.nodes[(3, 1)]["formal_charge"] = -1
    assert msm.get(item, formal_charge=True) == [0, -1, None]
    assert msm.get(item, element="atom", n_atoms=True) == 3
    assert msm.get(
        item,
        element="atom",
        selection=[2, 1, 2, 0],
        n_atoms=True,
        n_bonds=True,
        formal_charge=True,
        output_type="dictionary",
    ) == {"n_atoms": 4, "n_bonds": [1, 2, 1, 1], "formal_charge": [None, -1, None, 0]}
    assert list(msm.Iterator(item, selection=[2], formal_charge=True)) == [[None]]
    assert list(msm.Iterator(item, selection=[2, 1, 2], n_bonds=True, chunk=2)) == [
        [1, 2],
        [1],
    ]
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(item, element="atom", n_atoms=True)


def test_count_incident_edges_once_including_loops_and_parallel_edges():
    item = nx.MultiGraph()
    item.add_nodes_from(["alone", 8, 4])
    item.add_edges_from([(8, 8), (8, 4), (8, 4)])
    assert msm.get(item, element="atom", bond_index=True) == [[], [0, 1, 2], [1, 2]]
    assert msm.get(item, element="atom", n_bonds=True) == [0, 3, 2]
    assert msm.get(item, n_bonds=True) == 3


def test_bond_cursor_snapshots_edge_positions_and_labels():
    from molsysmt.form.networkx_Graph import TopologyIterator

    item = graph()
    assert list(TopologyIterator(item, element="bond", indices=[1, 0, 1])) == [
        [1],
        [0],
        [1],
    ]
    cursor = msm.Iterator(
        item,
        element="bond",
        selection=[1, 0, 1],
        bond_index=True,
        bond_id=True,
        bonded_atom_pairs=True,
        output_type="dictionary",
        chunk=2,
    )
    del item.edges[0, (3, 1)]["bond_id"]
    assert list(msm.Iterator(item, element="bond", selection=[1], bond_id=True)) == [
        [None]
    ]
    item.remove_node("N")
    assert list(cursor) == [
        {
            "bond_index": [1, 0],
            "bond_id": ["beta", "17"],
            "bonded_atom_pairs": [[1, 2], [0, 1]],
        },
        {"bond_index": [1], "bond_id": ["beta"], "bonded_atom_pairs": [[1, 2]]},
    ]
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(item, element="bond", bonded_atoms=True)


def test_openmm_graph_uses_only_declared_bonds_and_records_counts(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    app = pytest.importorskip("openmm.app")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    source = app.Topology()
    group = source.addResidue("HOH", source.addChain("A"), id="5")
    for name, symbol in [("O", "O"), ("H1", "H"), ("H2", "H")]:
        source.addAtom(name, app.Element.getBySymbol(symbol), group)
    result, view = msm.convert(source, to_form="networkx.Graph", return_recorda=True)
    assert list(result.edges) == []
    operation = recorda.inspect_operation(view.journal_path, view.operation_id)
    leg = operation.operations[0]["outputs"]["conversion_path"][-1]
    assert leg["attribute_graph"]["n_atoms"] == 3
    assert leg["attribute_graph"]["n_bonds"] == 0


def test_incident_edges_and_unsupported_hierarchy():
    item = graph()
    assert msm.get(item, element="atom", selection=[2], bonded_atom_pairs=True) == [
        [1, 2]
    ]
    with pytest.raises(NotWithThisFormError, match="n_groups"):
        msm.select(item, element="group")
    with pytest.raises(NotWithThisFormError, match="n_groups"):
        msm.Iterator(item, element="group", group_index=True)
