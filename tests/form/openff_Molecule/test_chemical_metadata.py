"""Testing canonical chemical-state conversion from OpenFF Molecule."""

from importlib.util import find_spec

import pandas as pd
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import StructuralInconsistencyError

if find_spec("openff") is None or find_spec("openff.toolkit") is None:
    pytest.skip("OpenFF Toolkit is an optional backend", allow_module_level=True)
from openff.toolkit.topology import Molecule  # noqa: E402


def test_openff_preserves_atom_charge_aromaticity_and_stereochemistry():
    molecule = Molecule.from_smiles("[NH3+][C@H](F)Cl")

    topology = msm.convert(molecule, to_form="molsysmt.MolSys")

    assert msm.get(topology, element="atom", formal_charge=True)[0] == 1
    assert any(
        value in {"R", "S", "r", "s"}
        for value in msm.get(topology, element="atom", atom_stereochemistry=True)
        if value is not None
    )
    assert msm.get(topology, element="atom", atom_is_aromatic=True) == [
        atom.is_aromatic for atom in molecule.atoms
    ]


def test_openff_keeps_formal_fractional_order_and_aromaticity_independent():
    molecule = Molecule.from_smiles("c1ccccc1")
    molecule.bonds[0].fractional_bond_order = 1.25

    topology = msm.convert(molecule, to_form="molsysmt.MolSys")

    assert msm.get(topology, element="bond", fractional_bond_order=True)[
        0
    ] == pytest.approx(1.25)
    assert any(msm.get(topology, element="bond", bond_is_aromatic=True))
    assert set(msm.get(topology, element="bond", bond_type=True)) == {"covalent"}
    assert set(msm.get(topology, element="bond", bond_evidence=True)) == {"explicit"}
    assert any(msm.get(molecule, element="bond", bond_is_aromatic=True))


def test_openff_ez_stereo_and_reference_atoms_are_preserved():
    molecule = Molecule.from_smiles("F/C=C/F")

    topology, report = msm.convert(
        molecule, to_form="molsysmt.MolSys", return_report=True
    )

    stereo = msm.get(topology, element="bond", bond_stereochemistry=True)
    stereo_references = msm.get(topology, element="bond", bond_stereo_atom_indices=True)
    stereo_index = next(
        index
        for index, value in enumerate(stereo)
        if not pd.isna(value) and value == "E"
    )
    assert all(not pd.isna(value) for value in stereo_references[stereo_index])
    assert report.outcome == "equivalent"
    assert report.issues == ()


@pytest.mark.parametrize("value", [0.5, float("nan"), 32768])
def test_invalid_formal_charge_is_never_truncated_or_erased(value):
    from openff.units import unit

    molecule = Molecule.from_smiles("O")
    topology = molecule.to_topology()
    for source in (molecule, topology):
        source.atom(0).formal_charge = value * unit.elementary_charge
        with pytest.raises(StructuralInconsistencyError, match="integer counts"):
            msm.get(source, element="atom", formal_charge=True)
        with pytest.raises(StructuralInconsistencyError, match="integer counts"):
            msm.convert(source, to_form="molsysmt.MolSys")
    if find_spec("openmm") is not None:
        with pytest.raises(StructuralInconsistencyError, match="integer counts"):
            msm.convert(topology, to_form="openmm.Topology")


@pytest.mark.parametrize("value", [float("nan"), float("inf"), "unknown"])
def test_invalid_fractional_bond_order_is_never_erased(value):
    molecule = Molecule.from_smiles("C=O")
    molecule.bonds[0].fractional_bond_order = value
    with pytest.raises(StructuralInconsistencyError, match="fractional bond orders"):
        msm.convert(molecule, to_form="molsysmt.MolSys")
