"""Native peptide graphs against directly scripted Amber LEaP, without a converter oracle."""

import pytest

import molsysmt as msm


@pytest.mark.parametrize(
    "sequence,residue_names",
    [("GA", "GLY ALA"), ("GP", "GLY PRO"), ("ACEALAALANME", "ACE ALA ALA NME")],
)
def test_native_peptide_graph_agrees_with_independent_leap(
    leap_peptide, sequence, residue_names
):
    reference = leap_peptide(residue_names)
    expected_atoms = [(atom.residue.idx, atom.name) for atom in reference.atoms]
    expected_bonds = {
        tuple(
            sorted(
                (
                    (bond.atom1.residue.idx, bond.atom1.name),
                    (bond.atom2.residue.idx, bond.atom2.name),
                )
            )
        )
        for bond in reference.bonds
    }
    native = msm.build.build_peptide(sequence, engine="MolSysMT")
    atoms = [
        (int(row.group_index), row.atom_name)
        for row in native.topology.atoms.itertuples()
    ]
    assert sorted(atoms) == sorted(expected_atoms)
    pairs = native.chemical_states.get_bonds()[["atom1_index", "atom2_index"]].to_numpy(
        dtype=int
    )
    observed_bonds = {
        tuple(sorted((atoms[first], atoms[second]))) for first, second in pairs
    }
    assert observed_bonds == expected_bonds
