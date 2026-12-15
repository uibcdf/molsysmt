"""Native atom membership follows source hierarchy indices, including empty rows."""

import pytest

import molsysmt as msm


@pytest.mark.parametrize("level", ["group", "chain"])
@pytest.mark.parametrize("form", ["molsysmt.Topology", "molsysmt.MolSys"])
def test_group_free_atoms_do_not_create_parent_memberships(level, form):
    from rdkit import Chem

    source = msm.convert(Chem.MolFromSmiles("CCO"), to_form=form)
    indices, members = msm.get(
        source, element=level, **{level + "_index": True, "atom_index": True}
    )
    assert list(indices) == []
    assert members == []


@pytest.mark.parametrize("level", ["group", "chain", "molecule", "entity"])
@pytest.mark.parametrize(
    "selection,expected",
    [("all", [[3], [0, 1, 2]]), ([1, 0, 1], [[0, 1, 2], [3], [0, 1, 2]]), ([], [])],
)
def test_all_memberships_match_explicit_source_element_order(
    level, selection, expected
):
    from rdkit import Chem

    from molsysmt.native.topology import Chains_DataFrame, Groups_DataFrame

    source = msm.convert(Chem.MolFromSmiles("CCO.N"), to_form="molsysmt.MolSys")
    top = source.topology
    # This fixture intentionally replaces the converter's stable molecule map.
    top.set_atom_molecules(None)
    top.groups = Groups_DataFrame(n_groups=2)
    top.groups["group_name"] = ["AMN", "ETH"]
    top.groups["group_type"] = ["small molecule", "small molecule"]
    top.groups["molecule_index"] = [0, 1]
    top.atoms["group_index"] = [1, 1, 1, 0]
    top.chains = Chains_DataFrame(n_chains=2)
    top.chains["chain_id"] = ["A", "B"]
    top.atoms["chain_index"] = [1, 1, 1, 0]
    top.molecules["entity_index"] = [0, 1]
    top._molecules_dirty = False
    top._entities_dirty = False
    assert (
        msm.get(source, element=level, selection=selection, atom_index=True) == expected
    )
    assert source.get(element=level, selection=selection, atom_index=True) == expected


def test_empty_and_unassigned_groups_remain_distinct():
    from rdkit import Chem

    from molsysmt.native.topology import Groups_DataFrame

    top = msm.convert(Chem.MolFromSmiles("CCO"), to_form="molsysmt.Topology")
    top.set_atom_molecules(None)
    top.groups = Groups_DataFrame(n_groups=3)
    top.atoms["group_index"] = [1, None, 1]
    assert msm.get(top, element="group", atom_index=True) == [[], [0, 2], []]


@pytest.mark.parametrize("level", ["molecule", "entity"])
def test_unassigned_atoms_are_not_attached_to_the_last_parent(level):
    from rdkit import Chem

    from molsysmt.native.topology import Groups_DataFrame

    top = msm.convert(Chem.MolFromSmiles("CCO"), to_form="molsysmt.Topology")
    top.set_atom_molecules(None)
    top.groups = Groups_DataFrame(n_groups=1)
    top.groups["group_name"] = ["LIG"]
    top.groups["molecule_index"] = [0]
    top.atoms["group_index"] = [0, None, 0]
    top._molecules_dirty = False
    assert msm.get(top, element=level, atom_index=True) == [[0, 2]]


@pytest.mark.parametrize("n", [2, 3])
@pytest.mark.parametrize("topology_only", [False, True])
def test_regrouped_caffeine_keeps_vacant_entity_and_no_phantom_chains(n, topology_only):
    pytest.importorskip("rdkit")
    caffeine = msm.convert(msm.systems["caffeine"]["caffeine.sdf"])
    copies = msm.merge([caffeine] * n, keep_ids=False)
    msm.set(copies, element="molecule", selection=[1], entity_index=[0])
    item = copies.topology if topology_only else copies
    axis = list(range(n))
    molecules = [[0, 1], []] + ([[2]] if n == 3 else [])
    natoms = caffeine.topology.n_atoms
    for selected in ("all", [n - 1, 1, 0, n - 1], []):
        rows = axis if selected == "all" else selected
        report = msm.get(
            item,
            element="entity",
            selection=selected,
            output_type="dictionary",
            entity_id=True,
            molecule_index=True,
            molecule_id=True,
            chain_index=True,
            chain_id=True,
            group_index=True,
            atom_index=True,
            atom_name=True,
            n_molecules=True,
            n_chains=True,
        )
        assert report["entity_id"] == [str(i) for i in rows]
        assert report["molecule_index"] == [molecules[i] for i in rows]
        assert report["molecule_id"] == [[str(j) for j in molecules[i]] for i in rows]
        assert report["n_molecules"] == [len(molecules[i]) for i in rows]
        assert report["n_chains"] == [0] * len(rows)
        assert (
            report["chain_id"]
            == report["chain_index"]
            == report["group_index"]
            == [[] for _ in rows]
        )
        expected = [
            [j * natoms + k for j in molecules[i] for k in range(natoms)] for i in rows
        ]
        assert report["atom_index"] == expected
        assert report["atom_name"] == [
            copies.topology.atoms.atom_name.iloc[indices].tolist()
            for indices in expected
        ]


def test_membership_order_comes_from_entity_table_even_if_last_entity_appears_first():
    from molsysmt.native.topology import Chains_DataFrame, Groups_DataFrame

    pytest.importorskip("rdkit")
    caffeine = msm.convert(msm.systems["caffeine"]["caffeine.sdf"])
    top = msm.merge([caffeine] * 3, keep_ids=False).topology
    top.set_atom_molecules(None)
    top.groups = Groups_DataFrame(n_groups=3)
    top.groups["molecule_index"] = [0, 1, 2]
    top.groups["group_name"] = ["AAA", "BBB", "CCC"]
    top.chains = Chains_DataFrame(n_chains=2)
    top.chains["chain_id"] = ["X", "Y"]
    top.atoms["group_index"] = [0, 1, 2] * 24
    top.atoms["chain_index"] = [1, 0, None] * 24
    top.molecules["entity_index"] = [2, 0, 2]
    top._entities_dirty = False
    top._molecules_dirty = False
    result = msm.get(
        top,
        element="entity",
        output_type="dictionary",
        group_name=True,
        molecule_index=True,
        chain_index=True,
        chain_id=True,
        n_groups=True,
        n_atoms=True,
    )
    assert result["group_name"] == [["BBB"], [], ["AAA", "CCC"]]
    assert result["molecule_index"] == [[1], [], [0, 2]]
    assert result["chain_index"] == [[0], [], [1]]
    assert result["chain_id"] == [["X"], [], ["Y"]]
    assert result["n_atoms"] == [24, 0, 48]
    assert result["n_groups"] == [1, 0, 2]
