"""Observed graph stressors independent of order and chain membership."""

import numpy as np
import pytest

import molsysmt as msm


def _build(seq="AlaValPro"):
    return msm.build.build_peptide(seq, engine="MolSysMT")


def _atom(m, g, name):
    a = m.topology.atoms
    return int(a[(a.group_index == g) & (a.atom_name == name)].index[0])


def test_anchored_paths_and_breaks():
    m = _build("AlaValProGly")
    fn = msm.chemical_states.get_peptide_links
    r = fn(m, selection=[2, 36], max_separation=2)
    assert r["group_pairs"].shape == (0, 2)
    assert r["separations"].tolist() == [[0, 2, 2]]
    assert r["traversal_group_indices"].tolist() == [0, 1, 2, 3]
    assert fn(m, max_separation=1)["separations"].tolist() == [
        [0, 1, 1],
        [1, 2, 1],
        [2, 3, 1],
    ]
    bonds = m.chemical_states.get_bonds()
    edge = {_atom(m, 2, "C"), _atom(m, 3, "N")}
    idx = next(
        i for i, row in bonds.iterrows() if {row.atom1_index, row.atom2_index} == edge
    )
    m.chemical_states.remove_bonds([idx])
    r = fn(m, max_separation=4)
    assert r["component_by_group"] == {0: 0, 1: 0, 2: 0, 3: 3}
    assert r["atom_pairs"].tolist() == [[8, 10], [24, 26]]
    assert not r["links"][0]["typed"]
    assert r["separations"].tolist() == [[0, 1, 1], [0, 2, 2], [1, 2, 1]]
    assert fn(m, selection=[])["selected_group_indices"].size == 0


def test_caps_branches_crosslinks_cycles_and_permutations():
    fn = msm.chemical_states.get_peptide_links
    cap = fn(_build("AceAlaValProNme"))
    assert [a["group_pair"] for a in cap["cap_links"]] == [(0, 1), (3, 4)]
    assert cap["group_pairs"].tolist() == [[1, 2], [2, 3]]
    m = _build()
    m.chemical_states.add_bonds([[_atom(m, 2, "C"), 0], [2, 36]])
    msm.set(m, element="group", group_id=["1", "1", "1"])
    r = fn(m, max_separation=2)
    assert r["group_pairs"].tolist() == [[0, 1], [1, 2], [2, 0]]
    assert r["separations"].tolist() == [[0, 1, 1], [0, 2, 1], [1, 2, 1]]
    n = len(m.topology.atoms)
    inv = msm.permute_atoms(m, np.arange(n)[::-1])
    np.testing.assert_equal(fn(inv)["atom_pairs"], n - 1 - r["atom_pairs"])
    m.chemical_states.add_bonds([[8, 26]])
    r = fn(m)
    assert {a["reason"] for a in r["excluded_links"]} == {"branched_backbone"}
    assert r["group_pairs"].tolist() == [[2, 0]]


def test_explicit_state_and_graph_receipt(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    m = _build()
    m.chemical_states.append_state()
    r, op = msm.chemical_states.get_peptide_links(
        m, chemical_state=0, return_recorda=True
    )
    assert r["chemical_state_index"] == 0
    assert op.operations[0]["outputs"]["peptide_links"]["n_links"] == 2
    assert recorda.inspect_operation(op.journal_path, op.operation_id) == op


def test_selected_state_defines_graph_on_disk_and_in_memory(tmp_path):
    m = _build()
    pairs = m.chemical_states.get_bonds()[["atom1_index", "atom2_index"]].to_numpy(
        dtype=int
    )
    st = m.chemical_states.append_state()
    m.chemical_states.add_bonds(pairs, chemical_state=st)
    m.chemical_states.add_bonds([[_atom(m, 2, "C"), 0]], chemical_state=st)
    msm.set(m, structure_chemical_state_index=[st])
    path = tmp_path / "states.h5msm"
    msm.convert(m, to_form=path)
    for source in (m, path):
        observed = msm.chemical_states.get_peptide_links(
            source, chemical_state="structure", structure_indices=[0]
        )
        assert observed["chemical_state_index"] == st
        assert observed["group_pairs"].tolist() == [[0, 1], [1, 2], [2, 0]]
        assert len(msm.chemical_states.get_peptide_links(source)["links"]) == 2


def test_disallowed_backbone_attachment_and_incompatible_order():
    m = _build()
    bonds = m.chemical_states._states[0].bonds
    bonds["bond_type"] = "covalent"
    bonds["bond_order"] = 1
    for i, row in bonds.iterrows():
        if set([row.atom1_index, row.atom2_index]) == {8, 10}:
            bonds.loc[i, "bond_type"] = "dative"
        if set([row.atom1_index, row.atom2_index]) == {24, 26}:
            bonds.loc[i, "bond_order"] = 2
    r = msm.chemical_states.get_peptide_links(m, max_separation=2)
    assert not r["links"] and len(r["excluded_links"]) == 2
    assert not len(r["separations"])
