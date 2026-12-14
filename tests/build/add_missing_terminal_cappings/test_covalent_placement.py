"""Check native covalent placement independently of bond order and graph coverage."""

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import StructuralInconsistencyError


@pytest.fixture
def peptide():
    source = msm.build.build_peptide("AlaGlySer")
    msm.set(source, element="bond", bond_type=["covalent"] * 27)
    source.molecular_mechanics = None
    return source


def _pairs(table):
    return {(row.atom1_index, row.atom2_index): row for row in table.itertuples()}


@pytest.mark.parametrize(
    "options, count",
    [
        ({"selection": "group_index == 2"}, 1),
        ({}, 3),
        ({"N_terminal": "ACE", "C_terminal": "NME"}, 12),
    ],
)
def test_terminal_links_survive_storage_and_hbond_analysis(
    peptide, options, count, tmp_path
):
    before = peptide.chemical_states.get_bonds().copy(deep=True)
    original = puw.get_value(peptide.structures.coordinates, to_unit="nm").copy()
    result = msm.build.add_missing_terminal_cappings(
        peptide, return_report=True, **options
    )
    report, system = result["report"], result["molecular_system"]
    mapping = report["source_to_output_atom_indices"]
    old = {tuple(sorted((mapping[i], mapping[j]))) for i, j in _pairs(before)}
    added = {tuple(sorted(pair)) for pair in report["introduced_bond_atom_pairs"]}
    assert len(added) == count and old.isdisjoint(added)
    if count == 3:
        assert added == {(0, 10), (0, 11), (28, 30)}
    if count == 1:
        assert added == {(26, 28)}
    file = msm.convert(system, to_form=str(tmp_path / "terminal.h5msm"))
    for current in (system, msm.convert(file, to_form="molsysmt.MolSys")):
        state = current.chemical_states._resolve_chemical_state()
        assert state.connectivity_completeness == "partial"
        by_pair = _pairs(state.bonds)
        assert set(by_pair) == old | added
        for i, j in added:
            bond = by_pair[i, j]
            assert bond.bond_type == "covalent" and bond.joins_components
            assert bond.evidence == "inferred"
            assert pd.isna(getattr(bond, "bond_order", None))
            assert state.component_indices.iloc[i] == state.component_indices.iloc[j]
        assert all(pd.isna(by_pair[pair].evidence) for pair in old)
        np.testing.assert_array_equal(
            puw.get_value(current.structures.coordinates, to_unit="nm")[:, mapping],
            original,
        )
        stored = current.chemical_states.get_preparation_history()[-1]["report"]
        for field in (
            "introduced_bond_atom_pairs",
            "source_to_output_atom_indices",
            "output_to_source_atom_indices",
        ):
            np.testing.assert_array_equal(stored[field], report[field])
        with pytest.raises(
            StructuralInconsistencyError, match="connectivity declared complete"
        ):
            msm.interactions.hbonds.get_hbonds(current, pbc=False)
        observed = msm.interactions.hbonds.get_hbonds(
            current, pbc=False, assume_complete_connectivity=True
        )
        assert observed.n_structures == 1
    pd.testing.assert_frame_equal(peptide.chemical_states.get_bonds(), before)
    np.testing.assert_array_equal(
        puw.get_value(peptide.structures.coordinates, to_unit="nm"), original
    )


def test_terminal_completion_does_not_repair_unknown_source_relationships():
    source = msm.build.build_peptide("AlaGlySer")
    source.molecular_mechanics = None
    result = msm.build.add_missing_terminal_cappings(source, return_report=True)
    output = result["molecular_system"]
    bonds = output.chemical_states.get_bonds()
    assert bonds.bond_type.isna().sum() == 27
    assert bonds.joins_components.isna().sum() == 27
    with pytest.raises(StructuralInconsistencyError, match="covalent or dative"):
        msm.interactions.hbonds.get_hbonds(
            output, pbc=False, assume_complete_connectivity=True
        )


@pytest.mark.parametrize(
    "atom,operation",
    [("CB", "add_missing_heavy_atoms"), ("H", "add_missing_hydrogens")],
)
def test_other_native_placements_also_declare_the_parent_link(peptide, atom, operation):
    incomplete = msm.remove(
        peptide, selection=f'group_index==0 and atom_name=="{atom}"'
    )
    out = getattr(msm.build, operation)(incomplete, engine="MolSysMT")
    bonds = out.chemical_states.get_bonds()
    created = bonds.loc[bonds.evidence == "inferred"]
    assert len(created) == 1
    edge = created.iloc[0]
    assert edge.bond_type == "covalent" and edge.joins_components
    names = out.topology.atoms.atom_name
    assert {names[edge.atom1_index], names[edge.atom2_index]} == {
        atom,
        "CA" if atom == "CB" else "N",
    }


def test_terminal_recorda_receipt_matches_the_actual_report(
    peptide, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    result, view = msm.build.add_missing_terminal_cappings(
        peptide, return_report=True, return_recorda=True
    )
    record = recorda.inspect_operation(view.journal_path, view.operation_id).operations[
        0
    ]["outputs"]
    facts = record["terminal_completion"]
    assert (
        facts["n_introduced_bonds"]
        == len(result["report"]["introduced_bond_atom_pairs"])
        == 3
    )
    assert (
        facts["introduced_bond_type"] == "covalent"
        and facts["bond_evidence"] == "inferred"
    )
    assert facts["connectivity_completeness"] == "partial"
    assert record["terminal_selection"]["source_atom_indices"] == list(range(28))
