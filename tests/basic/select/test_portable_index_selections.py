"""Checking the atom sets recovered from portable index expressions."""

import pandas as pd
import pytest

import molsysmt as msm
from molsysmt.native import Topology


@pytest.fixture
def topology():
    source = Topology(n_atoms=5, n_groups=3, n_chains=2, n_molecules=1, n_entities=1)
    source.atoms["atom_id"] = ["200", "15", "19", "42", "21"]
    source.atoms["group_index"] = pd.array([2, 0, None, 0, 2], dtype="Int64")
    source.atoms["chain_index"] = pd.array([1, 0, None, 0, 1], dtype="Int64")
    source.groups["group_id"] = ["13", "92", "31"]
    source.groups["molecule_index"] = pd.array([0, 0, 0], dtype="Int64")
    source.chains["chain_id"] = ["X", "A"]
    source.molecules["entity_index"] = pd.array([0], dtype="Int64")
    return source


@pytest.mark.parametrize(
    ("element", "selection", "expected"),
    [
        ("atom", [4, 1, 4], [1, 4]),
        ("atom", [], []),
        ("group", [2, 1, 2], [1, 2]),
        ("chain", [1], [1]),
        ("molecule", [0], [0]),
        ("entity", [0], [0]),
    ],
)
def test_native_output_round_trips_on_the_named_source_axis(
    topology, element, selection, expected
):
    text = msm.select(topology, selection, element=element, to_syntax="molsysmt")

    assert msm.select(topology, text, element=element) == expected


@pytest.mark.parametrize(
    ("element", "expected"), [("bond", [0, 1]), ("component", [0, 1])]
)
def test_native_output_supports_chemical_state_positions(element, expected):
    states = msm.ChemicalStates(n_atoms=4)
    states.append_state()
    states.add_bonds([[0, 1], [2, 3]])

    text = msm.select(states, [1, 0, 1], element=element, to_syntax="MolSysMT")

    assert msm.select(states, text, element=element) == expected


def test_native_output_preserves_groups_without_an_atom_inventory():
    source = Topology(n_groups=3)
    source.groups["group_id"] = ["A", "B", "C"]
    text = msm.select(source, [2, 0], element="group", to_syntax="MolSysMT")

    assert msm.select(source, text, element="group") == [0, 2]


@pytest.mark.parametrize(
    ("element", "selection", "expected"),
    [
        ("atom", [4, 1, 4], [1, 4]),
        ("atom", [], []),
        ("group", [2], [0, 4]),
        ("chain", [0], [1, 3]),
    ],
)
def test_mdanalysis_output_round_trips_on_an_aligned_atom_axis(
    topology, element, selection, expected
):
    mda = pytest.importorskip("MDAnalysis")
    receiver = mda.Universe.empty(5, n_residues=3, atom_resindex=[0, 1, 2, 1, 0])
    receiver.add_TopologyAttr("ids", [200, 15, 19, 42, 21])
    receiver.add_TopologyAttr("resids", [22, 90, 61])

    text = msm.select(topology, selection, element=element, to_syntax="mdanalysis")

    assert receiver.select_atoms(text).indices.tolist() == expected
    assert msm.select(receiver, text, syntax="MDAnalysis") == expected


@pytest.mark.parametrize(
    ("element", "indices", "expected"),
    [("atom", [3, 0, 3], [0, 3]), ("group", [1], [2, 3]), ("chain", [0], [0, 1])],
)
def test_mdtraj_output_round_trips_with_distinct_residue_labels(
    element, indices, expected
):
    mdtraj = pytest.importorskip("mdtraj")
    topology = mdtraj.Topology()
    for label, resid in [("X", 33), ("A", 14)]:
        residue = topology.add_residue("GLY", topology.add_chain(label), resSeq=resid)
        for name in ("N", "CA"):
            topology.add_atom(name, mdtraj.element.carbon, residue)

    text = msm.select(topology, indices, element=element, to_syntax="MDTraj")

    assert topology.select(text).tolist() == expected


def test_vmd_input_translates_to_the_masked_mdanalysis_atom_set(topology):
    mda = pytest.importorskip("MDAnalysis")
    receiver = mda.Universe.empty(5)

    text = msm.select(
        topology, "index 0 to 3", syntax="VMD", mask=[4, 2, 1], to_syntax="MDAnalysis"
    )

    assert receiver.select_atoms(text).indices.tolist() == [1, 2]


@pytest.mark.parametrize("syntax", ["MDAnalysis", "VMD"])
def test_external_output_refuses_an_atom_free_selected_group(topology, syntax):
    with pytest.raises(msm.ArgumentError, match="group indices without atoms"):
        msm.select(topology, [1, 2], element="group", to_syntax=syntax)


@pytest.mark.parametrize("syntax", ["MolSysMT", "MDTraj", "MDAnalysis", "VMD"])
@pytest.mark.parametrize("selection", [None, [[1], [2]]])
def test_one_output_expression_requires_one_index_set(topology, syntax, selection):
    with pytest.raises(msm.ArgumentError, match="a single collection"):
        msm.select(topology, selection, to_syntax=syntax)


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("all", [0, 1, 2, 3, 4]),
        ("none", []),
        ("index 4 1 4", [1, 4]),
        ("index\t01 0 to 3 2 to 6 20", [0, 1, 2, 3, 4]),
        ("index 4 to 0 3", [3]),
        ("index 3 to 2147483647", [3, 4]),
    ],
)
def test_vmd_index_subset_matches_the_provider_membership(topology, query, expected):
    assert msm.select(topology, query, syntax="vmd") == expected


@pytest.mark.parametrize(
    "query",
    [
        "index",
        "index 2 to",
        "index -1",
        "index 2147483648",
        "name C*",
        "within 5 of index 0",
    ],
)
def test_vmd_unsupported_or_invalid_expressions_raise(topology, query):
    with pytest.raises(msm.ArgumentError, match="VMD"):
        msm.select(topology, query, syntax="VMD")


@pytest.mark.parametrize(
    ("element", "indices", "expected"),
    [
        ("atom", [4, 1, 4], [1, 4]),
        ("group", [0, 2, 0], [0, 1, 3, 4]),
        ("chain", [1], [0, 4]),
        ("group", [], []),
    ],
)
def test_vmd_output_round_trips_to_atom_positions(topology, element, indices, expected):
    text = msm.select(topology, indices, element=element, to_syntax="VMD")

    assert msm.select(topology, text, syntax="VMD") == expected


def test_vmd_extraction_records_the_effective_parser_and_indices(
    topology, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("Requires per-call provenance.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))

    result, receipt = msm.extract(
        topology, "index 4 0", syntax="VMD", return_recorda=True
    )

    assert msm.get(result, element="atom", atom_id=True) == ["200", "21"]
    evidence = receipt.operations[0]["outputs"]
    assert evidence["vmd_selection"]["engine"] == "MolSysMT"
    assert evidence["vmd_selection"]["dialect"] == "VMD"
    assert evidence["vmd_selection_axes"] == {"atom_indices": [0, 4]}
    assert (
        recorda.inspect_operation(receipt.journal_path, receipt.operation_id) == receipt
    )
