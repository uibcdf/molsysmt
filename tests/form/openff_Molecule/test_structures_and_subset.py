"""Testing instance-aware OpenFF conformer, charge, and subset contracts."""

from importlib.util import find_spec

import numpy as np
import pytest

if find_spec("openff") is None or find_spec("openff.toolkit") is None:
    pytest.skip("openff-toolkit is not installed", allow_module_level=True)

import openff.toolkit.topology as openff_topology
from openff.units import unit

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import StructuralInconsistencyError


def _molecule_with_two_conformers():
    molecule = openff_topology.Molecule.from_smiles("CO")
    first = np.arange(molecule.n_atoms * 3, dtype=float).reshape(-1, 3)
    second = first + 100.0
    molecule.add_conformer(first * unit.angstrom)
    molecule.add_conformer(second * unit.angstrom)
    return molecule, first, second


def test_openff_conformers_are_exposed_with_structure_and_atom_selection():
    molecule, first, second = _molecule_with_two_conformers()

    assert msm.has_attribute(molecule, "coordinates")
    structures = msm.convert(
        molecule,
        to_form="molsysmt.Structures",
        selection=[2, 0],
        structure_indices=[1, 0],
    )

    assert structures.structure_id.tolist() == [1, 0]
    np.testing.assert_allclose(
        puw.get_value(structures.coordinates, to_unit="angstrom"),
        [[second[2], second[0]], [first[2], first[0]]],
    )


def test_openff_partial_charges_are_instance_aware_and_delivered():
    molecule = openff_topology.Molecule.from_smiles("CO")
    assert not msm.has_attribute(molecule, "partial_charge")
    charges = np.linspace(-0.3, 0.3, molecule.n_atoms)
    molecule.partial_charges = charges * unit.elementary_charge

    assert msm.has_attribute(molecule, "partial_charge")
    observed = msm.get(molecule, element="atom", partial_charge=True)
    expected = charges.copy()
    np.testing.assert_allclose(
        puw.get_value(observed, to_unit="elementary_charge"), expected
    )
    puw.get_value(observed)[0] = 9.5
    np.testing.assert_array_equal(molecule.partial_charges.m, expected)


def test_native_inventory_keeps_charges_and_poses_in_source_order():
    molecule, first, second = _molecule_with_two_conformers()
    charges = np.linspace(-0.3, 0.3, molecule.n_atoms)
    molecule.partial_charges = charges * unit.elementary_charge
    selection = [3, 0, 3]
    native = msm.convert(
        molecule,
        to_form="molsysmt.MolSys",
        selection=selection,
        structure_indices=[1, 0],
    )
    topology = msm.convert(molecule, to_form="molsysmt.Topology", selection=selection)
    for item in (native, topology):
        assert msm.get(item, element="atom", atom_id=True) == ["0", "3"]
    np.testing.assert_allclose(
        msm.get(native, element="atom", partial_charge=True), charges[[0, 3]]
    )
    np.testing.assert_allclose(
        puw.get_value(native.structures.coordinates, to_unit="angstrom"),
        [second[[0, 3]], first[[0, 3]]],
    )
    for target in ("molsysmt.Topology", "molsysmt.Structures", "string:smiles"):
        report = msm.get_conversion_report(molecule, to_form=target)
        assert any(
            issue.attribute == "partial_charge" and issue.scope == "molecular_mechanics"
            for issue in report.issues
        )


@pytest.mark.parametrize("value", [np.nan, np.inf])
def test_nonfinite_input_is_not_a_missing_assignment(value):
    molecule = openff_topology.Molecule.from_smiles("O")
    molecule.partial_charges = np.array([value, 0, 0]) * unit.elementary_charge
    for source in (molecule, molecule.to_topology()):
        with pytest.raises(StructuralInconsistencyError, match="finite partial charge"):
            msm.get(source, element="atom", partial_charge=True)
        with pytest.raises(StructuralInconsistencyError, match="finite partial charge"):
            msm.convert(source, to_form="molsysmt.MolSys")


def test_openff_extract_preserves_selected_conformers_and_partial_charges():
    molecule, first, second = _molecule_with_two_conformers()
    charges = np.linspace(-0.3, 0.3, molecule.n_atoms)
    molecule.partial_charges = charges * unit.elementary_charge
    reverse = list(reversed(range(molecule.n_atoms)))

    output = msm.extract(
        molecule,
        selection=reverse,
        structure_indices=[1],
        to_form="openff.Molecule",
    )

    assert output.n_conformers == 1
    np.testing.assert_allclose(output.conformers[0].m_as("angstrom"), second[reverse])
    np.testing.assert_allclose(
        output.partial_charges.m_as("elementary_charge"), charges[reverse]
    )
