"""Check source bond positions independently of native sorting and membership."""

import pytest

import molsysmt as msm

FIELDS = (
    "n_bonds",
    "bond_index",
    "bond_order",
    "bond_type",
    "bonded_atoms",
    "bonded_atom_pairs",
    "inner_bond_index",
    "inner_bonded_atoms",
    "inner_bonded_atom_pairs",
    "n_inner_bonds",
)
PARENTS = ("group", "chain", "component", "molecule", "entity")
EDGES = [[4, 5], [1, 4], [1, 2], [0, 1]]
ORDERS = [None, 2, None, 1]


def topology(provider, *, vacant=False, edges=True):
    """Build a crossing bond, two internal blocks and an isolated ion."""
    if provider == "openmm":
        app = pytest.importorskip("openmm.app")
        from openmm.app import topology as labels

        top = app.Topology()
        chain, group, atom, bond = (
            top.addChain,
            top.addResidue,
            top.addAtom,
            top.addBond,
        )
    else:
        app = pytest.importorskip("mdtraj")
        from mdtraj.core import topology as labels

        top = app.Topology()
        chain, group, atom, bond = (
            top.add_chain,
            top.add_residue,
            top.add_atom,
            top.add_bond,
        )
    atoms = []
    for j in range(3):
        if vacant and j == 1:
            group("EMP", chain())
        parent = group("LIG" if j < 2 else "NA", chain())
        for _ in range(3 if j < 2 else 1):
            atoms.append(atom("C" + str(len(atoms)), app.element.carbon, parent))
    types = [labels.Aromatic, labels.Double, None, labels.Single]
    if edges:
        for (a, b), kind, order in zip(EDGES, types, ORDERS):
            bond(atoms[a], atoms[b], type=kind, order=order)
    return top, types


def expected(members, pairs, orders, labels):
    """Scan the complete edge list separately for each requested parent."""
    out = {name: [] for name in FIELDS}
    for atoms in members:
        rows = [i for i, pair in enumerate(pairs) if set(pair).intersection(atoms)]
        internal = [i for i, pair in enumerate(pairs) if set(pair).issubset(atoms)]
        out["bond_type"].append([labels[i] for i in rows])
        out["bond_order"].append([orders[i] for i in rows])
        for prefix, selected in (("", rows), ("inner_", internal)):
            out["n_" + prefix + "bonds"].append(len(selected))
            out[prefix + "bond_index"].append(selected)
            out[prefix + "bonded_atoms"].append(
                sorted({a for i in selected for a in pairs[i]})
            )
            out[prefix + "bonded_atom_pairs"].append([pairs[i] for i in selected])
    return out


@pytest.mark.parametrize("provider", ["openmm", "mdtraj"])
@pytest.mark.parametrize("element", PARENTS)
def test_source_parent_bonds(provider, element):
    top, labels = topology(provider)
    members = (
        [[0, 1, 2], [3, 4, 5], [6]]
        if element in ("group", "chain", "molecule", "entity")
        else [[0, 1, 2, 4, 5], [3], [6]]
    )
    assert msm.get(top, element=element, atom_index=True) == members
    selection = [1, 0, 2, 1]
    rows = [members[i] for i in selection]
    oracle = expected(rows, EDGES, ORDERS, labels)
    for field, target in oracle.items():
        assert (
            msm.get(top, element=element, selection=selection, **{field: True})
            == target
        )
    for selected in (selection, [], "all"):
        source_rows = members if selected == "all" else [members[i] for i in selected]
        result = msm.get(
            top,
            element=element,
            selection=selected,
            output_type="dictionary",
            atom_index=True,
            **dict.fromkeys(FIELDS, True),
        )
        assert result == dict(
            atom_index=source_rows, **expected(source_rows, EDGES, ORDERS, labels)
        )
    assert msm.get(top, element="bond", bonded_atom_pairs=True) == EDGES


@pytest.mark.parametrize("provider", ["openmm", "mdtraj"])
def test_bond_annotations_are_on_the_original_axis(provider):
    top, labels = topology(provider)
    which = [3, 0, 2, 3]
    assert msm.get(top, bond_order=True) == ORDERS
    assert msm.get(top, element="bond", selection=which, bond_order=True) == [
        1,
        None,
        None,
        1,
    ]
    kinds = msm.get(top, element="bond", selection=which, bond_type=True)
    assert all(t is labels[i] for t, i in zip(kinds, which, strict=True))
    assert msm.get(
        top,
        element="bond",
        selection=which,
        bond_index=True,
        bonded_atom_pairs=True,
        bond_order=True,
        bond_type=True,
    ) == [which, [EDGES[i] for i in which], [ORDERS[i] for i in which], kinds]
    assert msm.get(
        top, element="bond", selection=[], bond_order=True, bond_type=True
    ) == [[], []]


@pytest.mark.parametrize("provider", ["openmm", "mdtraj"])
@pytest.mark.parametrize("element", ["group", "chain"])
@pytest.mark.parametrize("edges", [False, True])
def test_empty_parents_and_bondless_inputs(provider, element, edges):
    top, labels = topology(provider, vacant=True, edges=edges)
    members = [[0, 1, 2], [], [3, 4, 5], [6]]
    assert msm.get(top, element=element, atom_index=True) == members
    oracle = expected(members, EDGES if edges else [], ORDERS, labels)
    assert (
        msm.get(
            top,
            element=element,
            output_type="dictionary",
            **dict.fromkeys(FIELDS, True),
        )
        == oracle
    )
    assert msm.get(top, element=element, selection=[2, 1, 2], n_bonds=True) == (
        [2, 0, 2] if edges else [0, 0, 0]
    )
    assert msm.get(top, element=element, selection=[], n_inner_bonds=True) == []
    with pytest.raises(msm.ArgumentError):
        msm.get(top, element=element, selection=[4], n_inner_bonds=True)


@pytest.mark.parametrize("provider", ["openmm", "mdtraj"])
@pytest.mark.parametrize("element", PARENTS)
def test_native_projection_uses_native_members_and_sorted_bonds(provider, element):
    top, _ = topology(provider)
    native = msm.convert(top, to_form="molsysmt.MolSys", get_missing_bonds=False)
    pairs = list(reversed(EDGES))
    orders = list(reversed(ORDERS))
    assert native.get(element="bond", bonded_atom_pairs=True) == pairs
    all_members = native.get(element=element, atom_index=True)
    for indices in ([1, 0, 2, 1], [], "all"):
        members = all_members if indices == "all" else [all_members[i] for i in indices]
        oracle = expected(members, pairs, orders, ["covalent"] * 4)
        for query in (native.get, lambda **kwargs: msm.get(native, **kwargs)):
            assert (
                query(
                    element=element,
                    selection=indices,
                    output_type="dictionary",
                    **dict.fromkeys(FIELDS, True),
                )
                == oracle
            )
    if element in ("group", "chain"):
        assert native.get(element=element, n_bonds=True, n_inner_bonds=True) == [
            [3, 2, 0],
            [2, 1, 0],
        ]
        assert native.get(element=element, inner_bonded_atom_pairs=True) == [
            [[0, 1], [1, 2]],
            [[4, 5]],
            [],
        ]


@pytest.mark.parametrize("provider", ["openmm", "mdtraj"])
def test_joint_query_keeps_source_bond_axis_with_metadata(provider):
    top, labels = topology(provider)
    assert msm.get(
        top,
        element="group",
        selection=[1, 0, 1],
        group_name=True,
        bond_index=True,
        bond_order=True,
    ) == [
        ["LIG", "LIG", "LIG"],
        [[0, 1], [1, 2, 3], [0, 1]],
        [[None, 2], [2, None, 1], [None, 2]],
    ]
    assert msm.get(top, element="bond", bond_is_aromatic=True) == [
        True,
        False,
        None,
        False,
    ]
    assert msm.get(
        top,
        element="bond",
        selection=[1, 0, 1],
        bond_index=True,
        bond_is_aromatic=True,
        bond_order=True,
    ) == [[1, 0, 1], [False, True, False], [2, None, 2]]
    assert msm.get(top, n_inner_bonds=True) == 4
    assert msm.get(top, n_inner_bonds=True, n_bonds=True, bonded_atom_pairs=True) == [
        4,
        4,
        EDGES,
    ]
    native = msm.convert(top, to_form="molsysmt.MolSys")
    assert native.get(n_inner_bonds=True) == 4
    assert msm.get(native, n_inner_bonds=True, n_bonds=True) == [4, 4]


@pytest.mark.parametrize("provider", ["openmm", "mdtraj"])
def test_pose_and_trajectory_delegation(provider):
    import numpy as np

    top, labels = topology(provider)
    xyz = np.zeros((7, 3))
    if provider == "openmm":
        from openmm import app, unit

        pose = app.Modeller(top, xyz * unit.nanometer)
    else:
        import mdtraj

        pose = mdtraj.Trajectory(xyz[None], top)
    members = [[3, 4, 5], [0, 1, 2], [3, 4, 5]]
    target = expected(members, EDGES, ORDERS, labels)
    assert msm.get(pose, element="chain", selection=[1, 0, 1], n_inner_bonds=True) == [
        1,
        2,
        1,
    ]
    assert (
        msm.get(
            pose,
            element="chain",
            selection=[1, 0, 1],
            output_type="dictionary",
            **dict.fromkeys(FIELDS, True),
        )
        == target
    )


@pytest.mark.parametrize("provider", ["openmm.app", "mdtraj"])
def test_empty_inventory_has_no_implicit_parents(provider):
    top = pytest.importorskip(provider).Topology()
    for element in PARENTS:
        assert msm.get(top, element=element, n_bonds=True, bond_index=True) == [[], []]
        assert msm.get(top, element=element, selection=[], n_inner_bonds=True) == []
    assert msm.get(top, n_bonds=True, n_inner_bonds=True) == [0, 0]
    assert msm.get(top, n_components=True) == 0
    assert msm.get(top, n_entities=True) == 0
    assert msm.get(top, n_molecules=True) == 0


@pytest.mark.parametrize("provider", ["openmm", "mdtraj"])
@pytest.mark.parametrize("edges", [False, True])
def test_selected_atom_bonds_keep_source_indices_and_isolated_atoms(provider, edges):
    top, _ = topology(provider, edges=edges)
    for selection in ([4, 1, 6, 4], []):
        indices = [[0, 1], [1, 2, 3], [], [0, 1]] if edges else [[]] * 4
        internal = [[1], [1], [], [1]] if edges else [[]] * 4
        if not selection:
            indices = internal = []
        pairs = EDGES if edges and selection else []
        assert msm.get(
            top,
            element="atom",
            selection=selection,
            bond_index=True,
            inner_bond_index=True,
            bonded_atom_pairs=True,
            inner_bonded_atom_pairs=True,
        ) == [indices, internal, pairs, pairs[1:2]]
        counts = msm.get(
            top, element="atom", selection=selection, n_bonds=True, n_inner_bonds=True
        )
        if provider == "openmm":
            assert counts == [len(pairs), len(pairs[1:2])]
        else:
            assert counts == [list(map(len, indices)), list(map(len, internal))]


@pytest.mark.parametrize("provider", ["openmm", "mdtraj"])
def test_crossing_bond_keeps_stable_membership_and_component_rows(provider):
    top, _ = topology(provider)
    native = msm.convert(top, get_missing_bonds=False)
    assert msm.get(top, element="atom", molecule_index=True) == [0, 0, 0, 1, 1, 1, 2]
    assert msm.get(top, element="atom", component_index=True) == [0, 0, 0, 1, 0, 0, 2]
    for element, fields in (
        ("group", ["molecule_index", "component_index"]),
        ("component", ["molecule_index", "chain_index", "entity_index", "group_index"]),
        ("molecule", ["atom_index", "group_index", "entity_index", "component_index"]),
        ("entity", ["atom_index", "group_index", "molecule_index", "component_index"]),
        ("chain", ["molecule_index", "component_index"]),
    ):
        args = dict(element=element, selection=[1, 0, 1], output_type="dictionary")
        expected = msm.get(native, **args, **dict.fromkeys(fields, True))
        assert msm.get(top, **args, **dict.fromkeys(fields, True)) == expected
        for field in fields:
            assert msm.get(top, **args, **{field: True}) == {field: expected[field]}
        blocks = list(msm.Iterator(top, **args, **dict.fromkeys(fields, True), chunk=2))
        for field in fields:
            assert [v for block in blocks for v in block[field]] == expected[field]


@pytest.mark.parametrize("provider", ["openmm", "mdtraj"])
def test_component_parent_counts_do_not_collapse_crossing_memberships(provider):
    from molsysmt.form import _dict_modules

    top, _ = topology(provider)
    adapter = _dict_modules[msm.get_form(top)]
    for parent in ("molecules", "entities", "chains"):
        field = f"n_{parent}"
        args = dict(element="component", selection=[1, 0, 1], **{field: True})
        expected = [1, 2, 1] if parent == "chains" else 2
        assert msm.get(top, **args) == expected
        assert msm.get(top, **args, component_index=True) == [expected, [1, 0, 1]]
        if parent == "chains":
            assert list(msm.Iterator(top, **args, chunk=2)) == [[1, 2], [1]]
        count = getattr(adapter, f"get_total_{field}_from_component")
        assert count(top, indices=[1, 0, 1]) == 2
        assert count(top, indices=[0, 2, 0]) == 3
        assert count(top, indices=[]) == 0
