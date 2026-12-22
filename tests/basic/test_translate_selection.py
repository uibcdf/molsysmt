"""Checking translated query meaning on aligned and reordered systems."""

import pandas as pd
import pytest

import molsysmt as msm
from molsysmt.native import Topology

_SYNTAXES = ("MolSysMT", "MDTraj", "MDAnalysis", "VMD")


@pytest.fixture(scope="module", params=[(0, 1, 2), (2, 0, 1)])
def systems(request):
    mda = pytest.importorskip("MDAnalysis")
    mdtraj = pytest.importorskip("mdtraj")
    groups = [("ALA", ("CA", "N")), ("GLY", ("CA", "O")), ("SER", ("C_3", "1HG"))]
    groups = [groups[position] for position in request.param]
    names = [name for _, atom_names in groups for name in atom_names]
    group_names = [name for name, _ in groups]
    group_indices = [0, 0, 1, 1, 2, 2]
    native = Topology(n_atoms=6, n_groups=3)
    native.atoms["atom_name"] = names
    native.atoms["group_index"] = pd.array(group_indices, dtype="Int64")
    native.groups["group_name"] = group_names

    universe = mda.Universe.empty(6, n_residues=3, atom_resindex=group_indices)
    universe.add_TopologyAttr("names", names)
    universe.add_TopologyAttr("resnames", group_names)
    trajectory_topology = mdtraj.Topology()
    chain = trajectory_topology.add_chain()
    for group_name, atom_names in groups:
        residue = trajectory_topology.add_residue(group_name, chain)
        for name in atom_names:
            trajectory_topology.add_atom(name, mdtraj.element.carbon, residue)

    receivers = {
        "MolSysMT": native,
        "MDTraj": trajectory_topology,
        "MDAnalysis": universe,
        "VMD": native,
    }
    return receivers, names, [group_names[group] for group in group_indices]


def _atom_indices(system, expression, syntax):
    if syntax == "MDTraj":
        return system.select(expression).tolist()
    if syntax == "MDAnalysis":
        return system.select_atoms(expression).indices.tolist()
    return msm.select(system, expression, syntax=syntax)


@pytest.mark.parametrize("source", _SYNTAXES)
@pytest.mark.parametrize("target", _SYNTAXES)
def test_every_direction_preserves_compound_expression_on_two_inventories(
    systems, source, target
):
    receivers, names, group_names = systems
    queries = {
        "MolSysMT": "(atom_name in ['CA', 'N'] and group_name != 'GLY') or atom_name == '1HG'",
        "MDTraj": "name CA N and not resname GLY or name '1HG'",
        "MDAnalysis": "(name CA N and not resname GLY) or name 1HG",
        "VMD": "(name CA N and not resname GLY) or name 1HG",
    }
    expected = [
        index
        for index, (name, group) in enumerate(zip(names, group_names, strict=True))
        if (name in ("CA", "N") and group != "GLY") or name == "1HG"
    ]

    translated = msm.translate_selection(
        queries[source], syntax=source, to_syntax=target
    )

    assert _atom_indices(receivers[source], queries[source], source) == expected
    assert _atom_indices(receivers[target], translated, target) == expected


@pytest.mark.parametrize("source", ["MDAnalysis", "MDTraj", "VMD"])
@pytest.mark.parametrize("target", _SYNTAXES)
def test_boolean_precedence_is_taken_from_the_source_dialect(systems, source, target):
    receivers, names, group_names = systems
    query = "name CA or name N and resname GLY"
    expected = [
        index
        for index, (name, group) in enumerate(zip(names, group_names, strict=True))
        if name == "CA" and (source != "MDAnalysis" or group == "GLY")
    ]

    translated = msm.translate_selection(query, syntax=source, to_syntax=target)

    assert _atom_indices(receivers[source], query, source) == expected
    assert _atom_indices(receivers[target], translated, target) == expected


@pytest.mark.parametrize("target", _SYNTAXES)
@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("all", list(range(6))),
        ("atom_index in []", []),
        ("atom_index in [4, 0, 4]", [0, 4]),
    ],
)
def test_empty_all_and_index_literals_reach_every_receiver(
    systems, target, query, expected
):
    receivers, _, _ = systems
    translated = msm.translate_selection(query, syntax="MolSysMT", to_syntax=target)

    assert _atom_indices(receivers[target], translated, target) == expected
    read_back = msm.translate_selection(translated, syntax=target, to_syntax="MolSysMT")
    assert msm.select(receivers["MolSysMT"], read_back) == expected


@pytest.mark.parametrize(
    ("query", "syntax"),
    [
        ("(name == 'C_3') or (name != 'CA' and name '1HG')", "MDTraj"),
        ("not (name == CA) and (name 'C_3' or name '1HG')", "MDTraj"),
        ("atom_name not in ['CA', 'N', 'O']", "MolSysMT"),
    ],
)
def test_literal_comparisons_preserve_digit_prefixes_and_underscores(
    systems, query, syntax
):
    receivers, names, _ = systems
    expected = [index for index, atom in enumerate(names) if atom in {"1HG", "C_3"}]
    translated = msm.translate_selection(query, syntax=syntax, to_syntax="VMD")

    assert _atom_indices(receivers[syntax], query, syntax) == expected
    assert msm.select(receivers["VMD"], translated, syntax="VMD") == expected


@pytest.mark.parametrize(
    ("syntax", "query", "reason"),
    [
        ("MolSysMT", "group_id == '23'", "group_id"),
        ("MolSysMT", "atom_name == @name", "invalid syntax"),
        ("MolSysMT", "__import__('os')", "literal"),
        ("MolSysMT", "atom_name == 'Ca'", "uppercase"),
        ("MolSysMT", "atom_index in [True]", "non-negative integers"),
        ("MDAnalysis", "name C*", "uppercase"),
        ("MDAnalysis", "prop x > 4", "prop"),
        ("MDAnalysis", 'name "CA"', "uppercase"),
        ("MDTraj", "not name == CA", "Parenthesize"),
        ("MDTraj", "protein", "protein"),
        ("MDTraj", "name 1HG", "exact MDTraj label"),
        ("VMD", "index 0 to 4", "atom-index literal"),
        ("VMD", "name CA (name N)", "Unexpected token"),
        ("VMD", "name CA and", "predicate"),
        ("VMD", "(name CA", "closing parenthesis"),
    ],
)
def test_unsupported_or_malformed_clauses_are_refused(syntax, query, reason):
    with pytest.raises(msm.ArgumentError, match=reason):
        msm.translate_selection(query, syntax=syntax, to_syntax="MolSysMT")


def test_translation_works_without_an_inventory_and_records_the_profile(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("Requires per-call provenance.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))

    text, receipt = msm.translate_selection(
        "atom_name == 'CA'",
        syntax="molsysmt",
        to_syntax="mdanalysis",
        return_recorda=True,
    )

    assert text == "name CA"
    assert receipt.operations[0]["outputs"]["selection_translation"] == {
        "mode": "expression",
        "profile": "portable_atom_predicates",
        "input_syntax": "MolSysMT",
        "output_syntax": "MDAnalysis",
    }
    assert (
        recorda.inspect_operation(receipt.journal_path, receipt.operation_id) == receipt
    )
