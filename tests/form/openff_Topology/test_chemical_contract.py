"""Testing multi-molecule OpenFF topology chemistry boundaries."""

from importlib.util import find_spec

import numpy as np
import pytest

if find_spec("openff") is None or find_spec("openff.toolkit") is None:
    pytest.skip("openff-toolkit is not installed", allow_module_level=True)

import openff.toolkit.topology as openff_topology
from openff.units import unit

import molsysmt as msm
from molsysmt import pyunitwizard as puw


def _charged_topology():
    first = openff_topology.Molecule.from_smiles("CO")
    second = openff_topology.Molecule.from_smiles("O")
    first_charges = np.linspace(-0.3, 0.2, first.n_atoms)
    second_charges = np.linspace(-0.1, 0.1, second.n_atoms)
    first.partial_charges = first_charges * unit.elementary_charge
    second.partial_charges = second_charges * unit.elementary_charge
    topology = openff_topology.Topology.from_molecules([first, second])
    return topology, np.concatenate((first_charges, second_charges))


def test_openff_topology_keeps_local_duplicate_ids_and_global_indices():
    topology, _ = _charged_topology()

    native = msm.convert(topology, to_form="molsysmt.Topology")

    first_size = next(iter(topology.molecules)).n_atoms
    assert native.atoms["atom_id"].iloc[0] == "0"
    assert native.atoms["atom_id"].iloc[first_size] == "0"
    assert native.atoms.index.tolist() == list(range(topology.n_atoms))
    assert msm.get(native, element="system", n_components=True) is None
    complete = msm.convert(topology, to_form="molsysmt.MolSys")
    assert complete.get(n_components=True) == 2


def test_openff_topology_delivers_complete_partial_charges():
    topology, expected = _charged_topology()

    assert msm.has_attribute(topology, "partial_charge")
    observed = msm.get(topology, element="atom", partial_charge=True)
    np.testing.assert_allclose(
        puw.get_value(observed, to_unit="elementary_charge"), expected
    )
    native = msm.convert(topology, to_form="molsysmt.MolSys")
    np.testing.assert_allclose(
        np.asarray(native.molecular_mechanics.partial_charge, dtype=float),
        expected,
    )


def test_openff_topology_does_not_invent_a_synchronized_trajectory():
    first = openff_topology.Molecule.from_smiles("CO")
    second = openff_topology.Molecule.from_smiles("O")
    first.add_conformer(np.zeros((first.n_atoms, 3), dtype=float) * unit.angstrom)
    second.add_conformer(np.ones((second.n_atoms, 3), dtype=float) * unit.angstrom)
    topology = openff_topology.Topology.from_molecules([first, second])

    assert not msm.has_attribute(topology, "coordinates")
    structures = msm.convert(topology, to_form="molsysmt.Structures")
    assert structures.coordinates is None


def test_selected_openmm_topology_retains_global_indices_charge_and_box(
    tmp_path, monkeypatch
):
    pytest.importorskip("openmm")
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    first = openff_topology.Molecule.from_smiles("O")
    second = openff_topology.Molecule.from_smiles("[NH4+]")
    second.partial_charges = (
        np.linspace(0, 0.4, second.n_atoms) * unit.elementary_charge
    )
    source = openff_topology.Topology.from_molecules([first, second])
    source.box_vectors = np.eye(3) * 2 * unit.nanometer
    (result, report), view = msm.convert(
        source,
        to_form="openmm.Topology",
        selection=[4, 0, 3, 4],
        return_report=True,
        return_recorda=True,
    )
    assert [(atom.id, atom.formalCharge) for atom in result.atoms()] == [
        ("1", 0),
        ("4", 1),
        ("5", 0),
    ]
    assert [(b[0].index, b[1].index) for b in result.bonds()] == [(1, 2)]
    np.testing.assert_allclose(
        puw.get_value(result.getPeriodicBoxVectors(), to_unit="nm"), np.eye(3) * 2
    )
    assert "partial_charge" in {issue.attribute for issue in report.issues}
    leg = view.operations[0]["outputs"]["conversion_path"][-1]
    assert leg["openff_inventory"]["source_atom_indices"] == [0, 3, 4]
    assert leg["openff_topology"]["n_known_formal_charges"] == 3
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    _, other = msm.convert(
        source, to_form="openmm.Topology", selection=[0, 1], return_report=True
    )
    assert "partial_charge" not in {issue.attribute for issue in other.issues}
    assert source.n_atoms == first.n_atoms + second.n_atoms
    assert (
        msm.convert(source, to_form="openmm.Topology", selection=[]).getNumAtoms() == 0
    )


def test_legacy_positional_skip_preserves_full_openmm_inventory():
    pytest.importorskip("openmm")
    from molsysmt.form.openff_Topology.to_openmm_Topology import to_openmm_Topology

    molecule = openff_topology.Molecule.from_smiles("[NH4+]")
    source = openff_topology.Topology.from_molecules([molecule])
    result = to_openmm_Topology(source, True)
    assert [atom.formalCharge for atom in result.atoms()] == [1, 0, 0, 0, 0]
    assert result.getNumBonds() == 4
