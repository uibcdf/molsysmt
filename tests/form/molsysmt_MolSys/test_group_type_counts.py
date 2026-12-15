"""Exercise classified group queries through the public and bound native routes."""

import pandas as pd
import pytest

import molsysmt as msm
from molsysmt.native import MolSys


@pytest.mark.parametrize(
    "field, group_type, molecule_type",
    [
        ("n_amino_acids", "amino acid", "other"),
        ("n_nucleotides", "nucleotide", "other"),
        ("n_ions", "ion", "other"),
        ("n_waters", "water", "other"),
        ("n_lipids", "lipid", "lipid"),
        ("n_small_molecules", "small molecule", "small molecule"),
        ("n_saccharides", "saccharide", "other"),
        ("n_proteins", "other", "protein"),
        ("n_peptides", "other", "peptide"),
        ("n_dnas", "other", "dna"),
        ("n_rnas", "other", "rna"),
        ("n_polysaccharides", "other", "polysaccharide"),
    ],
)
def test_group_counts_follow_stored_types(field, group_type, molecule_type):
    source = MolSys(n_atoms=3, n_groups=3, n_molecules=2)
    top = source.topology
    top.atoms["group_index"] = pd.array([1, 0, 2], dtype="Int64")
    top.groups["group_type"] = ["other", group_type, "other"]
    top.groups["molecule_index"] = pd.array([None, 0, 1], dtype="Int64")
    top.molecules["molecule_type"] = [molecule_type, "other"]
    top._molecules_dirty = False
    for item in (source, top):
        for rows, expected in (
            ([0, 1], 1),
            ([2, 0], 0),
            ([], 0),
            ([1, 1], 2 if group_type != "other" else 1),
        ):
            opts = dict(element="group", selection=rows, **{field: True})
            assert msm.get(item, **opts) == expected
            assert item.get(**opts) == expected


def test_group_only_inventory_counts_keep_the_declared_group_axis():
    source = MolSys(n_groups=3, n_molecules=2)
    top = source.topology
    top.groups["group_type"] = ["amino acid", "water", "amino acid"]
    top.groups["molecule_index"] = pd.array([0, None, 1], dtype="Int64")
    top.molecules["molecule_type"] = ["protein", "peptide"]
    top._molecules_dirty = False
    for item in (source, top):
        assert msm.get(
            item,
            element="group",
            selection=[1, 0, 2, 0],
            n_proteins=True,
            n_waters=True,
        ) == [[0, 1, 0, 1], [1, 0, 0, 0]]
