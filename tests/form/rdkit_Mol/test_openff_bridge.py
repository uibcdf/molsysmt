"""Check graph stereo, per-atom properties and conformers on both routes."""

import numpy as np
import pytest

import molsysmt as msm

Chem = pytest.importorskip("rdkit.Chem")
Molecule = pytest.importorskip("openff.toolkit").Molecule
unit = pytest.importorskip("openff.units").unit


def _source(smiles):
    molecule = Molecule.from_smiles(smiles)
    for i, atom in enumerate(molecule.atoms):
        atom.name = f"E{i}"
    molecule.partial_charges = (
        np.linspace(-0.1, 0.2, molecule.n_atoms) * unit.elementary_charge
    )
    for offset in (0.0, 5.0, 20.0):
        coordinates = (
            np.arange(molecule.n_atoms * 3, dtype=float).reshape(-1, 3) / 10 + offset
        )
        molecule.add_conformer(coordinates * unit.angstrom)
    return molecule


@pytest.mark.parametrize(
    "smiles", ["F/C=C/[C@H](Cl)[NH3+]", "F/C=C\\Cl", "Br/C(F)=C(Cl)/I", "c1ccncc1"]
)
@pytest.mark.parametrize("native", [False, True])
def test_openff_roundtrip_preserves_chemistry_and_order(smiles, native):
    source = _source(smiles)
    intermediate = msm.convert(source, to_form="molsysmt.MolSys") if native else source
    rd = msm.convert(intermediate, to_form="rdkit.Mol")
    before = rd.ToBinary(Chem.PropertyPickleOptions.AllProps)
    order = list(reversed(range(source.n_atoms)))
    rows = [2, 0, 2]
    output = msm.convert(
        rd, to_form="openff.Molecule", selection=order, structure_indices=rows
    )
    assert output.n_atoms == source.n_atoms
    assert output.to_smiles() == source.to_smiles()
    assert [a.name for a in output.atoms] == [source.atoms[i].name for i in order]
    assert [a.stereochemistry for a in output.atoms] == [
        source.atoms[i].stereochemistry for i in order
    ]
    assert sorted(
        b.stereochemistry for b in output.bonds if b.stereochemistry
    ) == sorted(b.stereochemistry for b in source.bonds if b.stereochemistry)
    np.testing.assert_allclose(
        output.partial_charges.m_as("elementary_charge"),
        source.partial_charges.m_as("elementary_charge")[order],
    )
    for actual, i in zip(output.conformers, rows, strict=True):
        np.testing.assert_allclose(
            actual.m_as("angstrom"),
            source.conformers[i].m_as("angstrom")[order],
            atol=1e-12,
        )
    assert rd.ToBinary(Chem.PropertyPickleOptions.AllProps) == before


def test_ordered_selection_of_complete_component():
    source = Chem.CombineMols(
        Chem.AddHs(Chem.MolFromSmiles("O")), Chem.AddHs(Chem.MolFromSmiles("C"))
    )
    result = msm.convert(source, to_form="openff.Molecule", selection=[2, 0, 1])
    assert [atom.atomic_number for atom in result.atoms] == [1, 8, 1]
    with pytest.raises(msm.ArgumentError, match="unique"):
        msm.convert(source, to_form="openff.Molecule", selection=[0, 0, 1])


def test_incomplete_charge_series_never_becomes_an_implied_zero():
    rd = Chem.AddHs(Chem.MolFromSmiles("O"))
    rd.GetAtomWithIdx(2).SetDoubleProp("PartialCharge", 0.25)
    with pytest.raises(msm.NotCompatibleConversionError, match="complete finite"):
        msm.convert(rd, to_form="openff.Molecule")


def test_recorded_charge_source_and_conformer_count(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = _source("F/C=C/Cl")
    native = msm.convert(source, to_form="molsysmt.MolSys")
    for obj, prop in [(source, "PartialCharge"), (native, "_MolSysMTPartialCharge")]:
        rd = msm.convert(obj, to_form="rdkit.Mol")
        result, view = msm.convert(
            rd, to_form="openff.Molecule", structure_indices=[1], return_recorda=True
        )
        leg = view.operations[0]["outputs"]["conversion_path"][-1]
        facts = leg["openff_molecule"]
        assert facts["n_conformers"] == result.n_conformers == 1
        assert facts["partial_charge_source"] == prop
        assert facts["n_added_hydrogens"] == 0
        assert recorda.inspect_operation(view.journal_path, view.operation_id) == view


def test_charged_implicit_hydrogens_are_not_filled_with_zero():
    rd = Chem.MolFromSmiles("CO")
    for atom in rd.GetAtoms():
        atom.SetDoubleProp("PartialCharge", 0.0)
    with pytest.raises(msm.NotCompatibleConversionError, match="hydrogen expansion"):
        msm.convert(rd, to_form="openff.Molecule")
    assert rd.GetNumAtoms() == 2


def test_legacy_positional_skip_preserves_full_molecule():
    from molsysmt.form.rdkit_Mol.to_openff_Molecule import to_openff_Molecule

    source = _source("F/C=C/Cl")
    result = to_openff_Molecule(source.to_rdkit(), True)
    assert result.to_smiles() == source.to_smiles()
    assert result.n_conformers == source.n_conformers == 3
    assert [atom.name for atom in result.atoms] == [atom.name for atom in source.atoms]
