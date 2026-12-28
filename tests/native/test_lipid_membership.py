"""Separate recognized lipid occurrences without interpreting arbitrary fragments."""

import pandas as pd
import pytest

import molsysmt as msm
from molsysmt.native import Topology


def _groups(names, types, n_molecules=0):
    size = len(names)
    topology = Topology(
        n_atoms=size, n_groups=size, n_molecules=n_molecules, n_chains=1
    )
    topology.atoms["group_index"] = list(range(size))
    topology.atoms["chain_index"] = [0] * size
    topology.groups["group_name"] = names
    topology.groups["group_type"] = types
    return topology


@pytest.mark.parametrize("lipid", ["POPC", "DOPC", "DSPC", "DMPC"])
def test_single_group_lipids_bound_both_adjacent_runs(lipid):
    topology = _groups(
        ["ALA", "GLY", lipid, lipid, "SER", "GLU", "HOH"],
        ["amino acid"] * 2 + ["lipid"] * 2 + ["amino acid"] * 2 + ["water"],
    )
    topology.rebuild_molecules()
    assert topology.groups.molecule_index.tolist() == [0, 0, 1, 2, 3, 3, 4]
    assert topology.molecules.molecule_name.tolist()[1:3] == [lipid, lipid]
    assert topology.molecules.molecule_id.tolist() == ["0", "1", "2", "3", "4"]
    assert topology.atoms.chain_index.tolist() == [0] * 7


def test_single_group_rule_requires_the_lipid_type_and_a_known_whole_lipid():
    topology = _groups(
        ["HEAD", "TAIL", pd.NA, "POPC", "POPC", "POPC"],
        ["lipid", "lipid", "lipid", "lipid", "unknown", pd.NA],
    )
    topology.rebuild_molecules()
    assert topology.groups.molecule_index.tolist() == [0, 0, 0, 1, 2, 2]


def test_explicit_membership_survives_missing_metadata_and_partial_completion():
    topology = _groups(["POPC"] * 4, ["lipid"] * 4, n_molecules=2)
    topology.groups["molecule_index"] = pd.array([1, 1, 0, 0], dtype="Int64")
    topology.molecules["molecule_id"] = ["007", "012"]
    assert msm.element.molecule.get_molecule_index(topology, element="group") == [
        1,
        1,
        0,
        0,
    ]
    assert topology.molecules.molecule_type.isna().all()
    topology.groups.loc[2, "molecule_index"] = pd.NA
    topology.rebuild_molecules(redefine_indices=False, redefine_ids=False)
    assert topology.groups.molecule_index.tolist() == [1, 1, 2, 0]
    assert topology.molecules.molecule_id.tolist() == ["007", "012", "2"]
    assert topology.molecules.molecule_type.tolist() == ["lipid"] * 3
