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


def test_openff_conformer_copy_preserves_provider_metadata(monkeypatch, tmp_path):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    molecule, first, second = _molecule_with_two_conformers()
    molecule.properties["provenance_example"] = {
        "method": "synthetic",
        "values": [3, 7],
    }
    molecule.atom(0).metadata["local_annotation"] = "from fixture"

    def unexpected_bridge(*args, **kwargs):
        pytest.fail(
            "Conformer-only projection must preserve the OpenFF graph directly."
        )

    monkeypatch.setattr(openff_topology.Molecule, "to_rdkit", unexpected_bridge)
    assert (
        msm.convert(molecule, to_form="openff.Molecule", copy_if_all=False) is molecule
    )
    (subset, report), view = msm.convert(
        molecule,
        to_form="openff.Molecule",
        structure_indices=[1, 0, 1],
        return_report=True,
        return_recorda=True,
        strict=True,
    )
    assert subset is not molecule and not report.issues
    assert subset.properties == molecule.properties
    assert subset.atom(0).metadata == molecule.atom(0).metadata
    for conformer, expected in zip(
        subset.conformers, (second, first, second), strict=True
    ):
        np.testing.assert_array_equal(conformer.m_as("angstrom"), expected)
    subset.properties["provenance_example"]["values"].append(12)
    assert molecule.properties["provenance_example"]["values"] == [3, 7]
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["openff_copy"] == {"ownership": "independent", "n_conformers": 3}
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view


def test_openff_graph_projection_reports_structured_metadata_loss():
    molecule, _, second = _molecule_with_two_conformers()
    molecule.properties["provenance_example"] = {"values": [3, 7]}
    molecule.atom(0).metadata["local_annotation"] = "from fixture"
    indices = list(reversed(range(molecule.n_atoms)))
    output, report = msm.convert(
        molecule,
        to_form="openff.Molecule",
        selection=indices,
        structure_indices=[1],
        return_report=True,
    )
    assert {issue.attribute for issue in report.issues} == {
        "molecule_properties",
        "atom_metadata",
    }
    assert "source_metadata" in report.audited_scopes and not report.is_exhaustive
    np.testing.assert_array_equal(
        output.conformers[0].m_as("angstrom"), second[indices]
    )
    assert molecule.atom(0).metadata["local_annotation"] == "from fixture"
    with pytest.raises(msm.NotCompatibleConversionError, match="atom_metadata"):
        msm.convert(molecule, to_form="openff.Molecule", selection=indices, strict=True)
