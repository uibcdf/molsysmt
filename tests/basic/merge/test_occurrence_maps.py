"""Trace repeated and reordered native merge inputs without using labels as keys."""

import json

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw


def xyz(m):
    return puw.get_value(m.structures.coordinates, to_unit="nm")


@pytest.fixture
def protein():
    return msm.convert(msm.systems["Trp-Cage"]["1l2y.pdb"], structure_indices=[0, 1, 2])


@pytest.mark.parametrize("keep_ids", [True, False])
@pytest.mark.parametrize("subset", [True, False])
def test_copies_by_occurrence(protein, keep_ids, subset):
    before = xyz(protein).copy()
    ids = protein.topology.atoms.atom_id.copy()
    atoms = [[40, 0, 1, 41], [5, 4, 3, 50]] if subset else [list(range(len(ids)))] * 2
    structures = [[2, 0, 2], [1, 2, 0]]
    kwargs = dict(
        selections=atoms if subset else "all",
        structure_indices=structures,
        keep_ids=keep_ids,
    )
    result = msm.merge([protein, protein], **kwargs, return_report=True)
    output = result["molecular_system"]
    report = json.loads(json.dumps(result["report"], allow_nan=False))
    assert report["id_policy"] == ("preserved" if keep_ids else "reassigned")
    assert len(report["occurrences"]) == 2
    sources = protein.topology
    target = output.topology
    for i, record in enumerate(report["occurrences"]):
        assert record["input_index"] == i
        assert record["chain_correspondence"] == [[0, i]]
        assert record["structure_correspondence"] == [
            [old, j] for j, old in enumerate(structures[i])
        ]
        old, new = np.array(record["atom_correspondence"]).T
        np.testing.assert_array_equal(old, atoms[i])
        np.testing.assert_array_equal(new, np.arange(len(old)) + i * len(old))
        np.testing.assert_array_equal(
            xyz(output)[:, new], before[structures[i]][:, old]
        )
        assert (
            target.atoms.atom_name.iloc[new].tolist()
            == sources.atoms.atom_name.iloc[old].tolist()
        )
        if keep_ids:
            assert target.atoms.atom_id.iloc[new].tolist() == ids.iloc[old].tolist()
        groups = dict(record["group_correspondence"])
        molecules = dict(record["molecule_correspondence"])
        for a, b in zip(old, new, strict=True):
            assert target.atoms.chain_index.iloc[b] == i
            g = sources.atoms.group_index.iloc[a]
            assert target.atoms.group_index.iloc[b] == groups[g]
            assert (
                target.groups.molecule_index.iloc[groups[g]]
                == molecules[sources.groups.molecule_index.iloc[g]]
            )
        assert not any(record["unassigned_atom_indices"].values())
    assert target.chains.chain_id.nunique() == (1 if keep_ids else 2)
    normal = msm.merge([protein, protein], **kwargs)
    np.testing.assert_array_equal(xyz(normal), xyz(output))
    assert normal.topology.atoms.equals(target.atoms)
    np.testing.assert_array_equal(xyz(protein), before)
    assert sources.atoms.atom_id.equals(ids)


def test_distinct_inputs_with_colliding_labels(protein):
    other = msm.convert(msm.systems["chicken villin HP35"]["1vii.bcif.gz"])
    other.topology.chains.loc[0, "chain_id"] = protein.topology.chains.chain_id.iloc[0]
    result = msm.merge([protein, other], structure_indices=[1, 0], return_report=True)
    a, b = result["report"]["occurrences"]
    assert a["chain_correspondence"] == [[0, 0]] and b["chain_correspondence"] == [
        [0, 1]
    ]
    idx = np.asarray(b["atom_correspondence"])
    np.testing.assert_array_equal(
        xyz(result["molecular_system"])[0, idx[:, 1]], xyz(other)[0, idx[:, 0]]
    )


def test_unassigned_native_membership_and_unsupported_mapping(protein):
    from molsysmt.native import Structures

    ungrouped = msm.convert(puw.quantity([[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]]], "nm"))
    record = msm.merge([ungrouped], return_report=True)["report"]["occurrences"][0]
    assert record["unassigned_atom_indices"]["chain"] == [0, 1]
    assert record["chain_correspondence"] == []
    for sources, target in (
        ([protein], "molsysmt.Structures"),
        ([Structures(coordinates=protein.structures.coordinates)], None),
    ):
        with pytest.raises(NotImplementedError, match="Occurrence"):
            msm.merge(sources, to_form=target, return_report=True)


def test_occurrences_are_journalled(protein, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("Requires per-call provenance.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    output, view = msm.merge(
        [protein, protein], selections=[[5, 4, 2], "all"], return_recorda=True
    )
    facts = view.operations[0]["outputs"]["merge"]
    assert facts["occurrences"][0]["atom_correspondence"] == [[5, 0], [4, 1], [2, 2]]
    assert facts["occurrences"][1]["atom_correspondence"] == {
        "status": "omitted_by_size",
        "count": protein.topology.n_atoms,
    }
    assert output.topology.n_atoms == protein.topology.n_atoms + 3
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view


def test_alternate_sites_follow_the_same_occurrence_maps(protein):
    protein.structures.alternate_location = [
        {0: {"label": ["A"]}, 4: {"label": ["B"]}},
        {},
        {1: {"label": ["C"]}},
    ]
    result = msm.merge(
        [protein, protein],
        selections=[[4, 0], [1]],
        structure_indices=[[0, 2], [2, 0]],
        return_report=True,
    )
    sites = result["molecular_system"].structures.alternate_location
    assert sites == [
        {0: {"label": ["B"]}, 1: {"label": ["A"]}, 2: {"label": ["C"]}},
        {},
    ]
    sites[0][0]["label"][0] = "D"
    assert protein.structures.alternate_location[0][4]["label"] == ["B"]
