"""
Tests for string_pdb_text/get_topological_attributes.py.

Oracle: 1vii PDB text (HP35) — chicken villin HP35, 36 residues (amino acids), 596 atoms,
1 chain, 1 molecule, 1 component, 1 entity, 602 bonds.

All 342 getter functions are exercised in one of three parametrized test groups:
  - scalar:      function returns a single integer value
  - flat_list:   function returns a flat list with a known length
  - nested_list: function returns a list of lists with a known outer length
"""

import pytest

import molsysmt as msm
from molsysmt.form.string_pdb_text import get_topological_attributes as aux


def test_written_181l_ter_records_preserve_the_whole_structure():
    source = msm.systems["T4 lysozyme L99A"]["181l.bcif.gz"]
    molsys = msm.convert(source, to_form="molsysmt.MolSys")
    text = msm.convert(molsys, to_form="string:pdb_text")
    assert "\nTER\n" in text
    for pdb in (text, text.replace("\nTER\n", "\nTER   \n")):
        handler = msm.convert(pdb, to_form="molsysmt.PDBFileHandler")
        for item in (pdb, handler):
            assert msm.get(item, n_atoms=True) == 1441
            assert msm.get(item, n_structures=True) == 1
            assert msm.get(item, n_groups=True) == 302


def test_short_ter_does_not_join_explicit_models():
    atoms = (
        "ATOM      1  CA  ALA A   1       0.000   0.000   0.000  1.00  0.00           C\n"
        "TER\n"
        "HETATM    2  O   HOH B   2       3.000   0.000   0.000  1.00  0.00           O\n"
    )
    text = "".join(f"MODEL     {i:4d}\n{atoms}ENDMDL\n" for i in (1, 2)) + "END\n"
    assert msm.get(text, n_structures=True) == 2
    assert msm.get(text, n_atoms=True) == 2


@pytest.fixture()
def hp35(hp35_bcif_gz_file):
    import molsysmt as msm

    return msm.convert(str(hp35_bcif_gz_file), to_form="string:pdb_text")


def test_private_pdb_getters_close_their_readers_even_on_failure(monkeypatch):
    from importlib import import_module

    factory = import_module(
        "molsysmt.form.molsysmt_PDBFileHandler.to_molsysmt_PDBFileHandler"
    )
    original = factory.to_molsysmt_PDBFileHandler
    readers = []

    def tracked(*args, **kwargs):
        reader = original(*args, **kwargs)
        readers.append(reader)
        return reader

    monkeypatch.setattr(factory, "to_molsysmt_PDBFileHandler", tracked)
    text = (
        "ATOM      1  CA  ALA A   1       0.000   0.000   0.000  1.00  0.00           C\n"
        "END\n"
    )
    assert aux.get_atom_name_from_atom(text) == ["CA"]
    assert aux.get_group_name_from_group(text) == ["ALA"]
    assert aux.get_n_atoms_from_system(text) == 1
    assert aux.get_n_groups_from_system(text) == 1
    with pytest.raises(IndexError):
        aux.get_atom_name_from_atom(text, indices=[10], skip_digestion=True)
    assert len(readers) == 5
    assert all(reader.file.closed for reader in readers)


@pytest.fixture
def ligand_and_water():
    return (
        "HETATM   11  C1  LIG A  21       0.000   0.000   0.000  1.00  0.00           C\n"
        "HETATM   14  O1  LIG A  21       1.340   0.000   0.000  1.00  0.00           O\n"
        "TER\n"
        "HETATM   51  O   HOH B  22       9.000   0.000   0.000  1.00  0.00           O\n"
        "CONECT   11   14\nCONECT   14   11\nEND\n"
    )


def test_pdb_text_hierarchy_and_internal_edges(ligand_and_water):
    fields = {
        "entity_index": [1, 0],
        "entity_id": ["1", "0"],
        "entity_name": ["water", "small molecule 0"],
        "entity_type": ["water", "small molecule"],
        "component_id": ["1", "0"],
        "component_name": ["water", "small molecule 0"],
        "component_type": ["water", "small molecule"],
        "inner_bond_index": [[], [0]],
        "inner_bonded_atoms": [[], [0, 1]],
        "inner_bonded_atom_pairs": [[], [[0, 1]]],
        "n_inner_bonds": [0, 1],
    }
    options = dict(element="group", selection=[1, 0], get_missing_bonds=False)
    for key, wanted in fields.items():
        assert msm.has_attribute(ligand_and_water, key)
        assert msm.get(ligand_and_water, **options, **{key: True}) == wanted
    assert (
        msm.get(
            ligand_and_water,
            output_type="dictionary",
            **options,
            **dict.fromkeys(fields, True),
        )
        == fields
    )
    assert msm.get(ligand_and_water, n_inner_bonds=True, get_missing_bonds=False) == 1


def test_pdb_text_entity_iterator_and_read_only_inventory(ligand_and_water):
    from molsysmt._private.smonitor import NotWithThisFormError

    assert list(
        msm.Iterator(
            ligand_and_water,
            element="entity",
            selection=[1, 0, 1],
            entity_id=True,
            component_type=True,
            n_inner_bonds=True,
            chunk=2,
            output_type="dictionary",
        )
    ) == [
        {
            "entity_id": ["1", "0"],
            "component_type": [["water"], ["small molecule"]],
            "n_inner_bonds": [0, 1],
        },
        {"entity_id": ["1"], "component_type": [["water"]], "n_inner_bonds": [0]},
    ]
    with pytest.raises(NotWithThisFormError):
        msm.set(ligand_and_water, element="entity", selection=[0], entity_name=["X"])


# ---------------------------------------------------------------------------
# Scalar-returning getters — exact expected values
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "func_name,expected",
    [
        ("get_n_amino_acids_from_atom", 36),
        ("get_n_amino_acids_from_group", 36),
        ("get_n_amino_acids_from_system", 36),
        ("get_n_atoms_from_atom", 596),
        ("get_n_atoms_from_system", 596),
        ("get_n_bonds_from_bond", 602),
        ("get_n_bonds_from_system", 602),
        ("get_n_chains_from_atom", 1),
        ("get_n_chains_from_chain", 1),
        ("get_n_chains_from_system", 1),
        ("get_n_components_from_atom", 1),
        ("get_n_components_from_component", 1),
        ("get_n_components_from_system", 1),
        ("get_n_dnas_from_atom", 0),
        ("get_n_dnas_from_component", 0),
        ("get_n_dnas_from_group", 0),
        ("get_n_dnas_from_molecule", 0),
        ("get_n_dnas_from_system", 0),
        ("get_n_entities_from_atom", 1),
        ("get_n_entities_from_component", 1),
        ("get_n_entities_from_entity", 1),
        ("get_n_entities_from_group", 1),
        ("get_n_entities_from_molecule", 1),
        ("get_n_entities_from_system", 1),
        ("get_n_groups_from_atom", 36),
        ("get_n_groups_from_group", 36),
        ("get_n_groups_from_system", 36),
        ("get_n_ions_from_atom", 0),
        ("get_n_ions_from_group", 0),
        ("get_n_ions_from_system", 0),
        ("get_n_lipids_from_atom", 0),
        ("get_n_lipids_from_group", 0),
        ("get_n_lipids_from_system", 0),
        ("get_n_molecules_from_atom", 1),
        ("get_n_molecules_from_component", 1),
        ("get_n_molecules_from_group", 1),
        ("get_n_molecules_from_molecule", 1),
        ("get_n_molecules_from_system", 1),
        ("get_n_nucleotides_from_atom", 0),
        ("get_n_nucleotides_from_group", 0),
        ("get_n_nucleotides_from_system", 0),
        ("get_n_peptides_from_atom", 1),
        ("get_n_peptides_from_component", 1),
        ("get_n_peptides_from_group", 1),
        ("get_n_peptides_from_molecule", 1),
        ("get_n_peptides_from_system", 1),
        ("get_n_polysaccharides_from_atom", 0),
        ("get_n_polysaccharides_from_component", 0),
        ("get_n_polysaccharides_from_group", 0),
        ("get_n_polysaccharides_from_molecule", 0),
        ("get_n_polysaccharides_from_system", 0),
        ("get_n_proteins_from_atom", 0),
        ("get_n_proteins_from_component", 0),
        ("get_n_proteins_from_group", 0),
        ("get_n_proteins_from_molecule", 0),
        ("get_n_proteins_from_system", 0),
        ("get_n_rnas_from_atom", 0),
        ("get_n_rnas_from_component", 0),
        ("get_n_rnas_from_group", 0),
        ("get_n_rnas_from_molecule", 0),
        ("get_n_rnas_from_system", 0),
        ("get_n_saccharides_from_atom", 0),
        ("get_n_saccharides_from_group", 0),
        ("get_n_saccharides_from_system", 0),
        ("get_n_small_molecules_from_atom", 0),
        ("get_n_small_molecules_from_group", 0),
        ("get_n_small_molecules_from_system", 0),
        ("get_n_waters_from_atom", 0),
        ("get_n_waters_from_group", 0),
        ("get_n_waters_from_system", 0),
    ],
)
def test_scalar(hp35, func_name, expected):
    result = getattr(aux, func_name)(hp35)
    assert result == expected


# ---------------------------------------------------------------------------
# Flat-list-returning getters — check list length
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "func_name,expected_len",
    [
        ("get_atom_id_from_atom", 596),
        ("get_atom_index_from_atom", 596),
        ("get_atom_name_from_atom", 596),
        ("get_atom_type_from_atom", 596),
        ("get_bond_index_from_bond", 602),
        ("get_bond_index_from_system", 602),
        ("get_bond_order_from_bond", 602),
        ("get_bond_type_from_bond", 602),
        ("get_bonded_atoms_from_bond", 596),
        ("get_bonded_atoms_from_system", 596),
        ("get_chain_id_from_atom", 596),
        ("get_chain_id_from_chain", 1),
        ("get_chain_id_from_component", 1),
        ("get_chain_id_from_group", 36),
        ("get_chain_id_from_molecule", 1),
        ("get_chain_index_from_atom", 596),
        ("get_chain_index_from_chain", 1),
        ("get_chain_index_from_component", 1),
        ("get_chain_index_from_group", 36),
        ("get_chain_index_from_molecule", 1),
        ("get_chain_name_from_atom", 596),
        ("get_chain_name_from_chain", 1),
        ("get_chain_name_from_component", 1),
        ("get_chain_name_from_group", 36),
        ("get_chain_name_from_molecule", 1),
        ("get_chain_type_from_atom", 596),
        ("get_chain_type_from_chain", 1),
        ("get_chain_type_from_component", 1),
        ("get_chain_type_from_group", 36),
        ("get_chain_type_from_molecule", 1),
        ("get_component_id_from_atom", 596),
        ("get_component_id_from_component", 1),
        ("get_component_id_from_group", 36),
        ("get_component_index_from_atom", 596),
        ("get_component_index_from_component", 1),
        ("get_component_index_from_group", 36),
        ("get_component_name_from_atom", 596),
        ("get_component_name_from_component", 1),
        ("get_component_name_from_group", 36),
        ("get_component_type_from_atom", 596),
        ("get_component_type_from_component", 1),
        ("get_component_type_from_group", 36),
        ("get_entity_id_from_atom", 596),
        ("get_entity_id_from_component", 1),
        ("get_entity_id_from_entity", 1),
        ("get_entity_id_from_group", 36),
        ("get_entity_id_from_molecule", 1),
        ("get_entity_index_from_atom", 596),
        ("get_entity_index_from_component", 1),
        ("get_entity_index_from_group", 36),
        ("get_entity_index_from_molecule", 1),
        ("get_entity_name_from_atom", 596),
        ("get_entity_name_from_component", 1),
        ("get_entity_name_from_entity", 1),
        ("get_entity_name_from_group", 36),
        ("get_entity_name_from_molecule", 1),
        ("get_entity_type_from_atom", 596),
        ("get_entity_type_from_component", 1),
        ("get_entity_type_from_entity", 1),
        ("get_entity_type_from_group", 36),
        ("get_entity_type_from_molecule", 1),
        ("get_group_id_from_atom", 596),
        ("get_group_id_from_group", 36),
        ("get_group_index_from_atom", 596),
        ("get_group_index_from_group", 36),
        ("get_group_name_from_atom", 596),
        ("get_group_name_from_group", 36),
        ("get_group_type_from_atom", 596),
        ("get_group_type_from_group", 36),
        ("get_inner_bond_index_from_system", 602),
        ("get_inner_bonded_atoms_from_system", 596),
        ("get_molecule_id_from_atom", 596),
        ("get_molecule_id_from_component", 1),
        ("get_molecule_id_from_group", 36),
        ("get_molecule_id_from_molecule", 1),
        ("get_molecule_index_from_atom", 596),
        ("get_molecule_index_from_component", 1),
        ("get_molecule_index_from_group", 36),
        ("get_molecule_index_from_molecule", 1),
        ("get_molecule_name_from_atom", 596),
        ("get_molecule_name_from_component", 1),
        ("get_molecule_name_from_group", 36),
        ("get_molecule_name_from_molecule", 1),
        ("get_molecule_type_from_atom", 596),
        ("get_molecule_type_from_component", 1),
        ("get_molecule_type_from_group", 36),
        ("get_molecule_type_from_molecule", 1),
        ("get_n_amino_acids_from_chain", 1),
        ("get_n_amino_acids_from_component", 1),
        ("get_n_amino_acids_from_entity", 1),
        ("get_n_amino_acids_from_molecule", 1),
        ("get_n_atoms_from_chain", 1),
        ("get_n_atoms_from_component", 1),
        ("get_n_atoms_from_entity", 1),
        ("get_n_atoms_from_group", 36),
        ("get_n_atoms_from_molecule", 1),
        ("get_n_bonds_from_atom", 596),
        ("get_n_bonds_from_chain", 1),
        ("get_n_bonds_from_component", 1),
        ("get_n_bonds_from_entity", 1),
        ("get_n_bonds_from_group", 36),
        ("get_n_bonds_from_molecule", 1),
        ("get_n_chains_from_component", 1),
        ("get_n_chains_from_entity", 1),
        ("get_n_chains_from_group", 36),
        ("get_n_chains_from_molecule", 1),
        ("get_n_components_from_chain", 1),
        ("get_n_components_from_entity", 1),
        ("get_n_components_from_group", 36),
        ("get_n_components_from_molecule", 1),
        ("get_n_dnas_from_chain", 1),
        ("get_n_dnas_from_entity", 1),
        ("get_n_entities_from_chain", 1),
        ("get_n_groups_from_chain", 1),
        ("get_n_groups_from_component", 1),
        ("get_n_groups_from_entity", 1),
        ("get_n_groups_from_molecule", 1),
        ("get_n_inner_bonds_from_atom", 596),
        ("get_n_inner_bonds_from_chain", 1),
        ("get_n_inner_bonds_from_component", 1),
        ("get_n_inner_bonds_from_entity", 1),
        ("get_n_inner_bonds_from_group", 36),
        ("get_n_inner_bonds_from_molecule", 1),
        ("get_n_ions_from_chain", 1),
        ("get_n_ions_from_component", 1),
        ("get_n_ions_from_entity", 1),
        ("get_n_ions_from_molecule", 1),
        ("get_n_lipids_from_chain", 1),
        ("get_n_lipids_from_component", 1),
        ("get_n_lipids_from_entity", 1),
        ("get_n_lipids_from_molecule", 1),
        ("get_n_molecules_from_chain", 1),
        ("get_n_molecules_from_entity", 1),
        ("get_n_nucleotides_from_chain", 1),
        ("get_n_nucleotides_from_component", 1),
        ("get_n_nucleotides_from_entity", 1),
        ("get_n_nucleotides_from_molecule", 1),
        ("get_n_peptides_from_chain", 1),
        ("get_n_peptides_from_entity", 1),
        ("get_n_polysaccharides_from_chain", 1),
        ("get_n_polysaccharides_from_entity", 1),
        ("get_n_proteins_from_chain", 1),
        ("get_n_proteins_from_entity", 1),
        ("get_n_rnas_from_chain", 1),
        ("get_n_rnas_from_entity", 1),
        ("get_n_saccharides_from_chain", 1),
        ("get_n_saccharides_from_component", 1),
        ("get_n_saccharides_from_entity", 1),
        ("get_n_saccharides_from_molecule", 1),
        ("get_n_small_molecules_from_chain", 1),
        ("get_n_small_molecules_from_component", 1),
        ("get_n_small_molecules_from_entity", 1),
        ("get_n_small_molecules_from_molecule", 1),
        ("get_n_waters_from_chain", 1),
        ("get_n_waters_from_component", 1),
        ("get_n_waters_from_entity", 1),
        ("get_n_waters_from_molecule", 1),
    ],
)
def test_flat_list(hp35, func_name, expected_len):
    result = getattr(aux, func_name)(hp35)
    assert isinstance(result, list)
    assert len(result) == expected_len


# ---------------------------------------------------------------------------
# Nested-list-returning getters — check outer list length
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "func_name,expected_outer_len",
    [
        ("get_atom_id_from_chain", 1),
        ("get_atom_id_from_component", 1),
        ("get_atom_id_from_entity", 1),
        ("get_atom_id_from_group", 36),
        ("get_atom_id_from_molecule", 1),
        ("get_atom_index_from_chain", 1),
        ("get_atom_index_from_component", 1),
        ("get_atom_index_from_entity", 1),
        ("get_atom_index_from_group", 36),
        ("get_atom_index_from_molecule", 1),
        ("get_atom_name_from_chain", 1),
        ("get_atom_name_from_component", 1),
        ("get_atom_name_from_entity", 1),
        ("get_atom_name_from_group", 36),
        ("get_atom_name_from_molecule", 1),
        ("get_atom_type_from_chain", 1),
        ("get_atom_type_from_component", 1),
        ("get_atom_type_from_entity", 1),
        ("get_atom_type_from_group", 36),
        ("get_atom_type_from_molecule", 1),
        ("get_bond_index_from_atom", 596),
        ("get_bond_index_from_chain", 1),
        ("get_bond_index_from_component", 1),
        ("get_bond_index_from_entity", 1),
        ("get_bond_index_from_group", 36),
        ("get_bond_index_from_molecule", 1),
        ("get_bond_order_from_atom", 596),
        ("get_bond_order_from_chain", 1),
        ("get_bond_order_from_component", 1),
        ("get_bond_order_from_entity", 1),
        ("get_bond_order_from_group", 36),
        ("get_bond_order_from_molecule", 1),
        ("get_bond_type_from_atom", 596),
        ("get_bond_type_from_chain", 1),
        ("get_bond_type_from_component", 1),
        ("get_bond_type_from_entity", 1),
        ("get_bond_type_from_group", 36),
        ("get_bond_type_from_molecule", 1),
        ("get_bonded_atom_pairs_from_atom", 602),
        ("get_bonded_atom_pairs_from_chain", 1),
        ("get_bonded_atom_pairs_from_component", 1),
        ("get_bonded_atom_pairs_from_entity", 1),
        ("get_bonded_atom_pairs_from_group", 36),
        ("get_bonded_atom_pairs_from_molecule", 1),
        ("get_bonded_atom_pairs_from_system", 602),
        ("get_bonded_atoms_from_atom", 596),
        ("get_bonded_atoms_from_chain", 1),
        ("get_bonded_atoms_from_component", 1),
        ("get_bonded_atoms_from_entity", 1),
        ("get_bonded_atoms_from_group", 36),
        ("get_bonded_atoms_from_molecule", 1),
        ("get_chain_id_from_entity", 1),
        ("get_chain_index_from_entity", 1),
        ("get_chain_name_from_entity", 1),
        ("get_chain_type_from_entity", 1),
        ("get_component_id_from_chain", 1),
        ("get_component_id_from_entity", 1),
        ("get_component_id_from_molecule", 1),
        ("get_component_index_from_chain", 1),
        ("get_component_index_from_entity", 1),
        ("get_component_index_from_molecule", 1),
        ("get_component_name_from_chain", 1),
        ("get_component_name_from_entity", 1),
        ("get_component_name_from_molecule", 1),
        ("get_component_type_from_chain", 1),
        ("get_component_type_from_entity", 1),
        ("get_component_type_from_molecule", 1),
        ("get_entity_id_from_chain", 1),
        ("get_entity_index_from_chain", 1),
        ("get_entity_index_from_entity", 1),
        ("get_entity_name_from_chain", 1),
        ("get_entity_type_from_chain", 1),
        ("get_group_id_from_chain", 1),
        ("get_group_id_from_component", 1),
        ("get_group_id_from_entity", 1),
        ("get_group_id_from_molecule", 1),
        ("get_group_index_from_chain", 1),
        ("get_group_index_from_component", 1),
        ("get_group_index_from_entity", 1),
        ("get_group_index_from_molecule", 1),
        ("get_group_name_from_chain", 1),
        ("get_group_name_from_component", 1),
        ("get_group_name_from_entity", 1),
        ("get_group_name_from_molecule", 1),
        ("get_group_type_from_chain", 1),
        ("get_group_type_from_component", 1),
        ("get_group_type_from_entity", 1),
        ("get_group_type_from_molecule", 1),
        ("get_inner_bond_index_from_atom", 596),
        ("get_inner_bond_index_from_chain", 1),
        ("get_inner_bond_index_from_component", 1),
        ("get_inner_bond_index_from_entity", 1),
        ("get_inner_bond_index_from_group", 36),
        ("get_inner_bond_index_from_molecule", 1),
        ("get_inner_bonded_atom_pairs_from_atom", 602),
        ("get_inner_bonded_atom_pairs_from_chain", 1),
        ("get_inner_bonded_atom_pairs_from_component", 1),
        ("get_inner_bonded_atom_pairs_from_entity", 1),
        ("get_inner_bonded_atom_pairs_from_group", 36),
        ("get_inner_bonded_atom_pairs_from_molecule", 1),
        ("get_inner_bonded_atom_pairs_from_system", 602),
        ("get_inner_bonded_atoms_from_atom", 596),
        ("get_inner_bonded_atoms_from_chain", 1),
        ("get_inner_bonded_atoms_from_component", 1),
        ("get_inner_bonded_atoms_from_entity", 1),
        ("get_inner_bonded_atoms_from_group", 36),
        ("get_inner_bonded_atoms_from_molecule", 1),
        ("get_molecule_id_from_chain", 1),
        ("get_molecule_id_from_entity", 1),
        ("get_molecule_index_from_chain", 1),
        ("get_molecule_index_from_entity", 1),
        ("get_molecule_name_from_chain", 1),
        ("get_molecule_name_from_entity", 1),
        ("get_molecule_type_from_chain", 1),
        ("get_molecule_type_from_entity", 1),
    ],
)
def test_nested_list(hp35, func_name, expected_outer_len):
    result = getattr(aux, func_name)(hp35)
    assert isinstance(result, list)
    assert len(result) == expected_outer_len


# ---------------------------------------------------------------------------
# Builder fixture — PDB round-trip from MolSysBuilder
#
# Oracle: 4 atoms (N, CA, C, O), 2 groups (ALA, HOH), 2 bonds (N-CA, CA-C),
# 1 chain (A).  Verifies that the getter layer works correctly for a
# builder-derived string:pdb_text, not just for real PDB files.
# ---------------------------------------------------------------------------

N_ATOMS_BUILDER = 4
N_GROUPS_BUILDER = 2
N_BONDS_BUILDER = 2
N_CHAINS_BUILDER = 1


@pytest.mark.parametrize(
    "func_name,expected",
    [
        ("get_n_atoms_from_system", N_ATOMS_BUILDER),
        ("get_n_groups_from_system", N_GROUPS_BUILDER),
        ("get_n_bonds_from_system", N_BONDS_BUILDER),
        ("get_n_chains_from_system", N_CHAINS_BUILDER),
    ],
)
def test_builder_system_counts(builder_pdb_text, func_name, expected):
    result = getattr(aux, func_name)(builder_pdb_text)
    assert result == expected


@pytest.mark.parametrize(
    "func_name",
    [
        "get_atom_index_from_atom",
        "get_atom_name_from_atom",
        "get_atom_type_from_atom",
        "get_group_index_from_atom",
        "get_group_name_from_atom",
        "get_chain_index_from_atom",
        "get_bond_index_from_atom",
        "get_n_bonds_from_atom",
    ],
)
def test_builder_atom_array_length(builder_pdb_text, func_name):
    result = getattr(aux, func_name)(builder_pdb_text)
    assert isinstance(result, list)
    assert len(result) == N_ATOMS_BUILDER


@pytest.mark.parametrize(
    "func_name",
    [
        "get_atom_index_from_group",
        "get_group_index_from_group",
        "get_group_name_from_group",
        "get_group_type_from_group",
        "get_n_atoms_from_group",
    ],
)
def test_builder_group_array_length(builder_pdb_text, func_name):
    result = getattr(aux, func_name)(builder_pdb_text)
    assert isinstance(result, list)
    assert len(result) == N_GROUPS_BUILDER


def test_builder_first_atom_name(builder_pdb_text):
    names = aux.get_atom_name_from_atom(builder_pdb_text)
    assert names[0] == "N"


def test_builder_first_group_name(builder_pdb_text):
    names = aux.get_group_name_from_group(builder_pdb_text)
    assert names[0] == "ALA"


def test_builder_chain_id(builder_pdb_text):
    ids = aux.get_chain_id_from_chain(builder_pdb_text)
    assert ids == ["A"]
