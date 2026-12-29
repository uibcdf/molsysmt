"""Check native label matching through public atom, bond and group selections."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import SelectionWarning
from molsysmt.native import Topology


@pytest.fixture
def topology():
    source = Topology(n_atoms=6, n_groups=5, n_chains=2)
    source.atoms["group_index"] = [0, 0, 1, 2, 3, 4]
    source.atoms["atom_id"] = ["1", "01", "02", "3", "4", "10"]
    source.atoms["chain_index"] = [0, 0, 0, 0, 0, 1]
    source.groups["group_id"] = ["106", "0106", "106A", "-2", "106"]
    source.chains["chain_id"] = ["A", "B"]
    return source


@pytest.mark.parametrize(
    "predicate",
    [
        "==106",
        '=="106"',
        "in [106]",
        'in ["106"]',
        "in (106,)",
        "== [106]",
        'not in ["0106", "106A", -2]',
        "in [106, 106]",
    ],
)
def test_membership_matches_exact_labels(topology, predicate):
    selection = f'chain_id=="A" and group_id {predicate}'
    assert msm.select(topology, selection) == [0, 1]
    assert msm.get(topology, element="atom", selection=selection, atom_id=True) == [
        "1",
        "01",
    ]


def test_mixed_and_signed_labels(topology):
    assert msm.select(topology, 'group_id in [-2, "106A", "0106"]') == [2, 3, 4]
    assert msm.select(topology, "group_id != 106") == [2, 3, 4]
    assert msm.select(topology, "group_id == -2") == [4]
    assert msm.select(topology, 'group_id in [106, "106A"]') == [0, 1, 3, 5]
    with pytest.warns(SelectionWarning, match="string ordering"):
        assert msm.select(topology, 'group_id > 105 and chain_id=="A"') == [0, 1, 3]


def test_recorda_records_the_selected_axis(topology, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    result, receipt = msm.select(topology, "group_id in [106]", return_recorda=True)
    assert result == [0, 1, 5]
    reopened = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    assert reopened.operations[0]["outputs"]["selection_evaluation_axis"] == {
        "indices": result
    }


def test_integer_ordering_does_not_collapse_labels(topology):
    assert msm.select(topology, "atom_id == 1") == [0]
    assert msm.select(topology, 'atom_id >= 1 and atom_id in ["01", 10]') == [1, 5]
    assert msm.select(topology, "atom_id < 3 and atom_id not in [1]") == [1, 2]
    assert topology.atoms.atom_id.tolist() == ["1", "01", "02", "3", "4", "10"]


def test_variables_keep_independent_label_and_position_meanings(topology):
    positions = np.array([1, 4])
    labels = [106, "0106"]
    assert msm.select(
        topology, "atom_id in @positions or atom_index in @positions"
    ) == [0, 1, 4]
    assert msm.select(topology, "group_id in @labels") == [0, 1, 2, 5]
    assert labels == [106, "0106"]
    assert positions.tolist() == [1, 4]


def test_atom_free_group_selection(tmp_path):
    pytest.importorskip("Bio")
    path = tmp_path / "sequence.fasta"
    path.write_text(">source\nAGW\n", encoding="ascii")
    molsys = msm.convert(path, to_form="molsysmt.MolSys")
    molsys.topology.groups["group_id"] = ["106", "0106", "106A"]
    assert msm.select(molsys, "group_id in [106]", element="group") == [0]
    assert msm.select(molsys, 'group_id in ["0106", "106A"]', element="group") == [1, 2]


def test_labels_and_bound_variables_do_not_require_chemical_states(topology):
    topology.atoms["atom_id"] = [
        "component_index",
        "formal_charge",
        "bond_order",
        "component_type",
        "x",
        "y",
    ]
    component_name = ["component_type", "x"]
    assert msm.select(topology, 'atom_id in ["component_index", "formal_charge"]') == [
        0,
        1,
    ]
    assert msm.select(topology, "atom_id in @component_name") == [3, 4]
    assert component_name == ["component_type", "x"]


@pytest.mark.parametrize(
    "form", ["molsysmt.ChemicalStates", "molsysmt.ChemicalStatesDict"]
)
def test_atom_matches_project_to_stored_bond_positions(form):
    states = msm.ChemicalStates(n_atoms=5)
    states.append_state()
    states.add_bonds([[0, 4], [1, 2], [2, 3], [3, 4]])
    msm.set(states, element="bond", bond_order=[1, 2, 1, 2])
    source = msm.convert(states, to_form=form)
    assert msm.select(source, "atom_index in [3, 1, 2, 1]", element="bond") == [1, 2]
    assert msm.select(source, "atom_index in [1, 4]", element="bond") == []
    assert msm.select(source, "atom_index == 8", element="bond") == []
    assert msm.select(source, "bond_index > 1", element="bond") == [2, 3]
    assert msm.select(source, "bond_order == 2", element="bond") == [1, 3]


def test_present_graph_with_no_selected_bonds():
    from molsysmt.native import MolSys

    native = MolSys(n_atoms=3)
    assert msm.select(native, "atom_index < 0", element="bond") == []
    assert msm.select(native, "atom_index < 2", element="bond") == []


def test_bond_selection_preserves_spelling():
    molsys = msm.convert(msm.systems["caffeine"]["caffeine.sdf"])
    bonds = molsys.chemical_states._get_chemical_state_bonds()
    bonds["bond_id"] = ["7", "07"] + [str(i + 100) for i in range(len(bonds) - 2)]
    assert msm.select(molsys, "bond_id in [7]", element="bond") == [0]
    assert msm.select(molsys, 'bond_id in ["07"]', element="bond") == [1]
