"""The native writer preserves a selected graph for readers of CONECT lists."""

import pytest

import molsysmt as msm
from tests.conversion_truth.test_pdb_fidelity import _pdb_atom_line


def _system(symbols, edges):
    text = "".join(
        _pdb_atom_line(i, f"{s}{i}", "LIG", "A", 1, (i, 0, 0), s)
        for i, s in enumerate(symbols, start=1)
    )
    text += "".join(f"CONECT{a:5}{b:5}\n" for a, b in edges)
    return msm.convert(text + "END\n", get_missing_bonds=False)


def _records(text):
    lines = [line.rstrip() for line in text.splitlines() if line.startswith("CONECT")]
    assert all(len(line) in (16, 21, 26, 31) for line in lines)
    return [
        tuple(int(line[i : i + 5]) for i in range(6, len(line), 5)) for line in lines
    ]


@pytest.mark.parametrize("as_file", [False, True])
def test_benzene_has_one_complete_list_per_atom_and_no_order_warning(tmp_path, as_file):
    ring = [(i, i % 6 + 1) for i in range(1, 7)]
    edges = ring + [(i + 6, i) for i in range(1, 7)]
    system = _system("C" * 6 + "H" * 6, edges)
    if as_file:
        path = tmp_path / "benzene.pdb"
        msm.convert(system, to_form="file:pdb", output_filename=path)
        text = path.read_text()
    else:
        text = msm.convert(system, to_form="string:pdb_text")
    # A consumer replacing the previous neighbor list for each source must
    # see each neighbor, including those of the last carbon in the ring.
    rows = _records(text)
    assert [row[0] for row in rows] == list(range(1, 13))
    for source, *targets in rows:
        assert targets == sorted(
            b if source == a else a for a, b in edges if source in (a, b)
        )
    restored, report = msm.convert(text, get_missing_bonds=False, return_report=True)
    assert not any(issue.attribute == "bond_order" for issue in report.issues)
    bonds = restored.chemical_states.get_bonds()
    assert len(bonds) == len(edges)
    assert {
        (row.atom1_index + 1, row.atom2_index + 1) for row in bonds.itertuples()
    } == {tuple(sorted(pair)) for pair in edges}
    history = restored.chemical_states.get_preparation_history()
    evidence = history[0]["report"]["declaration_issues"]
    assert evidence["repeated_pairs"] and not evidence["repeated_beyond_reciprocity"]
    assert evidence["records"]["accepted"].sum() == 2 * len(edges)


def test_continuation_and_selection_reassign_the_right_serials():
    system = _system("FFSFFFF", [(i, 3) for i in (7, 1, 5, 2, 4, 6)])
    text = msm.convert(system, to_form="string:pdb_text")
    assert _records(text) == [
        (1, 3),
        (2, 3),
        (3, 1, 2, 4, 5),
        (3, 6, 7),
        (4, 3),
        (5, 3),
        (6, 3),
        (7, 3),
    ]
    restored = msm.convert(text, get_missing_bonds=False)
    assert msm.get(restored, n_bonds=True) == 6
    subset = msm.convert(system, to_form="string:pdb_text", selection=[1, 2, 4, 6])
    assert _records(subset) == [(1, 2), (2, 1, 3, 4), (3, 2), (4, 2)]


def test_recorda_tracks_written_edges_and_continuations(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    system = _system("SFFFFFF", [(1, i) for i in range(2, 8)])
    _, view = msm.convert(system, to_form="string:pdb_text", return_recorda=True)
    operation = recorda.inspect_operation(view.journal_path, view.operation_id)
    legs = operation.operations[0]["outputs"]["conversion_path"]
    (result,) = [leg["pdb_connectivity"] for leg in legs if "pdb_connectivity" in leg]
    assert result == dict(
        method="reciprocal_serial_neighbors",
        n_bonds=6,
        n_records=8,
        n_continuations=1,
        bond_order_encoded=False,
    )


@pytest.mark.parametrize(
    "rows, expected", [("all", ["5", "12", "42"]), ([2, 0], ["42", "5"])]
)
def test_export_keeps_selected_model_labels_from_a_list(
    builder_trajectory_molsys, rows, expected
):
    system = builder_trajectory_molsys
    system.structures.structure_id = ["5", "12", "42"]
    text = msm.convert(system, to_form="string:pdb_text", structure_indices=rows)
    assert [
        line.split()[1] for line in text.splitlines() if line.startswith("MODEL")
    ] == expected
    assert system.structures.structure_id == ["5", "12", "42"]


def test_first_serial_stays_valid_when_another_model_has_more_variants():
    def line(i, name, alt=" "):
        row = _pdb_atom_line(i, name, "LIG", "A", 1, (i, 0, 0), "C")
        return row[:16] + alt + row[17:]

    text = (
        "MODEL        1\n"
        + line(1, "C1")
        + line(2, "C2")
        + line(3, "C3")
        + "ENDMDL\nMODEL        2\n"
        + line(1, "C1", "A")
        + line(2, "C1", "B")
        + line(3, "C2")
        + line(4, "C3")
        + "ENDMDL\nCONECT    1    2\nEND\n"
    )
    system = msm.convert(text, get_missing_bonds=False)
    output = msm.convert(system, to_form="string:pdb_text")
    assert _records(output) == [(1, 3), (3, 1)]
    models = output.split("MODEL ")[1:]
    assert len(models) == 2
    for model in models:
        names = {
            int(row[6:11]): row[12:16].strip()
            for row in model.splitlines()
            if row.startswith("ATOM")
        }
        assert (names[1], names[3]) == ("C1", "C2")
    restored = msm.convert(output, get_missing_bonds=False)
    bonds = restored.chemical_states.get_bonds()
    assert bonds[["atom1_index", "atom2_index"]].values.tolist() == [[0, 1]]


def test_a_third_declaration_is_more_than_reciprocity():
    system = _system("CC", [(1, 2), (2, 1), (2, 1)])
    history = system.chemical_states.get_preparation_history()
    assert history[0]["report"]["declaration_issues"]["repeated_beyond_reciprocity"]
    assert _records(msm.convert(system, to_form="string:pdb_text")) == [(1, 2), (2, 1)]
