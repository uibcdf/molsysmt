"""Read the advertised inventory of two disjoint, fully labelled water groups."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt.form import _dict_modules

md = pytest.importorskip("mdtraj")


def _waters():
    top = md.Topology()
    for i, chain_id in enumerate(("A", "B")):
        group = top.add_residue("HOH", top.add_chain(chain_id), resSeq=10 + 2 * i)
        oxygen = top.add_atom(
            "O", md.element.oxygen, group, serial=11 + 3 * i, formal_charge=0
        )
        for j in range(2):
            hydrogen = top.add_atom(
                f"H{j + 1}",
                md.element.hydrogen,
                group,
                serial=12 + 3 * i + j,
                formal_charge=0,
            )
            top.add_bond(oxygen, hydrogen, order=1, type=md.core.topology.Single)
    return top


@pytest.mark.parametrize("trajectory", [False, True])
def test_graph_rows_follow_requested_occurrences(trajectory):
    top = _waters()
    item = md.Trajectory(np.zeros((2, 6, 3)), top) if trajectory else top
    pairs = [[bond.atom1.index, bond.atom2.index] for bond in top.bonds]
    for axis, positions, name, rows in (
        ("bond", [3, 1, 3, 0], "bonded_atom_pairs", pairs),
        ("component", [1, 0, 1], "atom_index", [[0, 1, 2], [3, 4, 5]]),
    ):
        key = f"{axis}_index"
        expected = [rows[i] for i in positions]
        query = dict(element=axis, selection=positions, output_type="dictionary")
        assert msm.get(item, **query, **{name: True})[name] == expected
        fields = {key: True, name: True}
        assert msm.get(item, **query, **fields) == {key: positions, name: expected}
        blocks = list(msm.Iterator(item, **query, chunk=2, **fields))
        assert blocks == [
            {key: positions[i : i + 2], name: expected[i : i + 2]}
            for i in range(0, len(positions), 2)
        ]


@pytest.mark.parametrize("form", ["mdtraj.Topology", "mdtraj.Trajectory"])
def test_declared_inventory_has_values_on_its_own_axis(form):
    item = _waters()
    if form == "mdtraj.Trajectory":
        item = md.Trajectory(np.zeros((2, 6, 3)), item)
    adjacency = [[1, 2], [0], [0], [4, 5], [3], [3]]
    pairs = [[0, 1], [0, 2], [3, 4], [3, 5]]
    expected = {
        "atom": dict(
            atom_index=list(range(6)),
            atom_name=["O", "H1", "H2"] * 2,
            atom_id=["11", "12", "13", "14", "15", "16"],
            atom_type=["O", "H", "H"] * 2,
            formal_charge=[0] * 6,
            bonded_atoms=adjacency,
            bonded_atom_pairs=pairs,
        ),
        "group": dict(
            group_index=[0, 1],
            group_name=["HOH"] * 2,
            group_id=["10", "12"],
            group_type=["water"] * 2,
        ),
        "chain": dict(
            chain_index=[0, 1], chain_id=["A", "B"], chain_type=["water"] * 2
        ),
        "bond": dict(
            bond_index=list(range(4)),
            bond_type=[md.core.topology.Single] * 4,
            bond_order=[1] * 4,
            bond_is_aromatic=[False] * 4,
        ),
        "system": dict(
            n_atoms=6,
            n_groups=2,
            n_components=2,
            n_chains=2,
            n_molecules=2,
            n_entities=1,
            n_bonds=4,
            n_inner_bonds=4,
            n_waters=2,
            inner_bond_index=list(range(4)),
            inner_bonded_atoms=adjacency,
            inner_bonded_atom_pairs=pairs,
            n_amino_acids=0,
            n_nucleotides=0,
            n_ions=0,
            n_small_molecules=0,
            n_peptides=0,
            n_proteins=0,
            n_dnas=0,
            n_rnas=0,
            n_lipids=0,
            n_polysaccharides=0,
            n_saccharides=0,
        ),
    }
    for axis, count in (("component", 2), ("molecule", 2), ("entity", 1)):
        expected[axis] = {
            f"{axis}_index": list(range(count)),
            f"{axis}_id": [str(i) for i in range(count)],
            f"{axis}_name": ["water"] * count,
            f"{axis}_type": ["water"] * count,
        }
    declared = {key for key, flag in _dict_modules[form].attributes.items() if flag}
    if form == "mdtraj.Trajectory":
        declared -= {
            "box",
            "box_angles",
            "box_lengths",
            "box_shape",
            "box_volume",
            "time",
            "structure_index",
            "coordinates",
            "n_structures",
        }
    assert declared == set().union(*expected.values())
    for axis, fields in expected.items():
        result = msm.get(
            item, element=axis, output_type="dictionary", **dict.fromkeys(fields, True)
        )
        assert set(result) == set(fields)
        for name, values in fields.items():
            np.testing.assert_equal(
                result[name], values, err_msg=f"{form} {axis} {name}"
            )
    assert not msm.has_attribute(item, "chain_name", include_none=True)


@pytest.mark.parametrize(
    "form", ["mdtraj.Topology", "mdtraj.Trajectory", "openmm.Topology"]
)
def test_names_follow_components_instead_of_their_indices(form):
    item = _waters()
    ion = item.add_residue("NA", item.add_chain("Z"))
    item.add_atom("NA", md.element.sodium, ion, formal_charge=1)
    if form == "openmm.Topology":
        pytest.importorskip("openmm")
        item = item.to_openmm()
    elif form == "mdtraj.Trajectory":
        item = md.Trajectory(np.zeros((2, 7, 3)), item)
    names = msm.get(msm.convert(item), element="component", component_name=True)
    assert (
        names[:2] == ["water", "water"]
        and isinstance(names[2], str)
        and names[2] != "water"
    )
    assert msm.get(
        item, element="component", selection=[2, 0, 2], component_name=True
    ) == [names[2], "water", names[2]]
    assert msm.get(item, element="atom", selection=[3, 6, 0], component_name=True) == [
        "water",
        names[2],
        "water",
    ]


@pytest.mark.parametrize(
    "form", ["mdtraj.Topology", "mdtraj.Trajectory", "openmm.Topology"]
)
def test_one_entity_can_span_two_chains(form):
    top = _waters()
    ion = top.add_residue("NA", top.add_chain("Z"))
    top.add_atom("NA", md.element.sodium, ion, formal_charge=1)
    if form == "openmm.Topology":
        pytest.importorskip("openmm")
        item = top.to_openmm()
    elif form == "mdtraj.Trajectory":
        item = md.Trajectory(np.zeros((2, 7, 3)), top)
    else:
        item = top
    args = dict(element="entity", selection=[1, 0, 1])
    assert msm.get(item, **args, n_chains=True) == [1, 2, 1]
    assert msm.get(item, **args, n_chains=True, chain_id=True) == [
        [1, 2, 1],
        [["Z"], ["A", "B"], ["Z"]],
    ]
    assert list(msm.Iterator(item, **args, n_chains=True, chunk=2)) == [[1, 2], [1]]
    assert msm.get(item, element="entity", selection=[], n_chains=True) == []
    adapter = _dict_modules[form if form != "mdtraj.Trajectory" else "mdtraj.Topology"]
    topology = item.topology if form == "mdtraj.Trajectory" else item
    assert adapter.get_total_n_chains_from_entity(topology, indices=[0, 0]) == 2
    assert adapter.get_total_n_chains_from_entity(topology, indices=[1, 0, 1]) == 3
    assert adapter.get_total_n_chains_from_entity(topology, indices=[]) == 0
