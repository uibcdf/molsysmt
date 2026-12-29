"""Protecting honest chemical coverage, source correspondence and read-only audits."""

import subprocess
import sys
from pathlib import Path

import h5py
import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt.native import MolSys, Structures


@pytest.fixture
def chain():
    topology = MolSys(n_atoms=4)
    topology.topology.atoms["atom_type"] = ["C", "C", "O", "H"]
    topology.topology.atoms["atom_id"] = ["a", "b", "c", "d"]
    topology.chemical_states._set_chemical_state_bonds(
        pd.DataFrame(
            {
                "atom1_index": [0, 1, 2],
                "atom2_index": [1, 2, 3],
                "bond_type": ["covalent"] * 3,
                "bond_order": [1, 1, 1],
                "evidence": ["explicit", "inferred", "unknown"],
            }
        )
    )
    state = topology.chemical_states._states[0]
    state.connectivity_completeness = "complete"
    state.set_atom_attribute("formal_charge", [0, 0, 0, 0])
    state.set_atom_attribute("n_explicit_hydrogens", [3, 2, 0, 0])
    state.provenance_index = 2
    return topology


def test_caffeine_reports_presence_without_claiming_chemical_validation():
    source = msm.systems["caffeine"]["caffeine.sdf"]
    molsys = msm.convert(source, to_form="molsysmt.MolSys")
    before = msm.convert(
        molsys.chemical_states, to_form="molsysmt.ChemicalStatesDict"
    ).to_dict()
    coords = msm.pyunitwizard.get_value(
        molsys.structures.coordinates, to_unit="nm"
    ).copy()
    report = msm.physchem.get_chemical_readiness(molsys)
    assert report["schema"] == "molsysmt.chemical_readiness@1"
    assert "ready" not in report
    assert report["chemical_state_status"] == "resolved"
    assert report["fields"]["formal_charge"]["status"] == "present"
    assert set(report["fields"]["formal_charge"]["origin"]) == {"unassessed"}
    order = report["fields"]["bond_order"]
    lines = Path(source).read_text().splitlines()
    n_atoms = int(lines[3][:3])
    n_bonds = int(lines[3][3:6])
    expected = {}
    for line in lines[4 + n_atoms : 4 + n_atoms + n_bonds]:
        pair = tuple(sorted((int(line[:3]) - 1, int(line[3:6]) - 1)))
        expected[pair] = int(line[6:9])
    assert (
        dict(zip(map(tuple, report["bonded_atom_pairs"]), order["values"])) == expected
    )
    assert order["indices"].tolist() == list(range(25))
    assert order["origin"].tolist() == ["explicit"] * 25
    effective = report["fields"]["covalent_multiplicity"]
    assert effective["basis"].tolist() == ["bond_order"] * 25
    assert effective["origin"].tolist() == ["explicit"] * 25
    assert report["fields"]["coordinates"]["values"].tolist() == [True] * 24
    assert report["connectivity"]["declared_completeness"] == "complete"
    assert report["explicit_hydrogen_atom_indices"].tolist() == list(range(14, 24))
    assert report["fields"]["n_implicit_hydrogens"]["status"] == "missing"
    assert {"valence", "missing_hydrogen_inventory", "docking_readiness"} <= set(
        report["unassessed_checks"]
    )
    np.testing.assert_equal(
        msm.convert(
            molsys.chemical_states, to_form="molsysmt.ChemicalStatesDict"
        ).to_dict(),
        before,
    )
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(molsys.structures.coordinates, to_unit="nm"), coords
    )


@pytest.mark.parametrize("version", ["0.5", "0.6", "1.0"])
def test_caffeine_order_evidence_roundtrips_in_modular_h5msm(version, tmp_path):
    source = msm.systems["caffeine"]["caffeine.sdf"]
    molsys = msm.convert(source, to_form="molsysmt.MolSys")
    expected = msm.physchem.get_chemical_readiness(molsys, selection=[2, 14])
    target = tmp_path / "caffeine.h5msm"
    msm.h5msm.write(molsys, target, format_version=version)
    with h5py.File(target) as stored:
        assert stored.attrs["version"] == version
        assert stored["chemical_states"].attrs["schema_version"] == 3
    for item in (target, msm.h5msm.read(target)):
        restored = msm.physchem.get_chemical_readiness(item, selection=[2, 14])
        np.testing.assert_array_equal(
            restored["bonded_atom_pairs"], expected["bonded_atom_pairs"]
        )
        np.testing.assert_equal(
            restored["fields"]["bond_order"], expected["fields"]["bond_order"]
        )


def test_bond_order_evidence_uses_the_selected_state_and_survives_dictionary(chain):
    states = chain.chemical_states
    state = states.append_state()
    bonds = states.get_bonds().copy()
    bonds["bond_order"] = pd.array([1, 2, None], dtype="UInt8")
    bonds["evidence"] = ["explicit", "inferred", "explicit"]
    bonds["bond_order_evidence"] = ["inferred", "explicit", "unknown"]
    states._set_chemical_state_bonds(bonds, state_index=state)
    encoded = msm.convert(states, to_form="molsysmt.ChemicalStatesDict")
    assert encoded.data["version"] == 3
    assert encoded.get(n_chemical_states=True) == 2
    restored = msm.convert(encoded, to_form="molsysmt.ChemicalStates")

    for item in (chain, restored):
        report = msm.physchem.get_chemical_readiness(
            item, selection=[2], chemical_state=state
        )
        assert report["bonded_atom_pairs"].tolist() == [[1, 2], [2, 3]]
        assert report["fields"]["bond_type"]["origin"].tolist() == [
            "inferred",
            "explicit",
        ]
        order = report["fields"]["bond_order"]
        assert order["indices"].tolist() == [1, 2]
        assert order["values"].tolist() == [2, None]
        assert order["origin"].tolist() == ["explicit", "unassessed"]
        report = msm.physchem.get_chemical_readiness(item, chemical_state=state)
        assert report["fields"]["bond_order"]["origin"][0] == "inferred"

    msm.set(chain, element="bond", selection=[0], chemical_state=state, bond_order=1)
    report = msm.physchem.get_chemical_readiness(chain, chemical_state=state)
    assert report["fields"]["bond_order"]["origin"][0] == "inferred"
    msm.set(chain, element="bond", selection=[0], chemical_state=state, bond_order=3)
    report = msm.physchem.get_chemical_readiness(chain, chemical_state=state)
    assert report["fields"]["bond_order"]["values"].tolist() == [3, 2, None]
    assert report["fields"]["bond_order"]["origin"].tolist() == [
        "unassessed",
        "explicit",
        "unassessed",
    ]
    reference = msm.physchem.get_chemical_readiness(chain)
    assert reference["fields"]["bond_order"]["values"].tolist() == [1, 1, 1]
    assert set(reference["fields"]["bond_order"]["origin"]) == {"unassessed"}


def test_known_evidence_requires_integer_bond_order(chain):
    states = chain.chemical_states
    bonds = states.get_bonds().copy()
    bonds.loc[0, "bond_order"] = pd.NA
    bonds["bond_order_evidence"] = ["explicit", None, None]
    with pytest.raises(
        StructuralInconsistencyError, match="requires a stored integer order"
    ):
        states._set_chemical_state_bonds(bonds)


def test_partial_unsupported_and_inferred_chemistry_are_distinct(chain):
    state = chain.chemical_states._states[0]
    state.connectivity_completeness = "partial"
    chain.topology.atoms.loc[0, "atom_type"] = "OA"
    state.set_atom_attribute("formal_charge", [0, None, -1, 0])
    state.bonds.loc[1, "bond_order"] = 0
    report = msm.physchem.get_chemical_readiness(chain)
    assert report["fields"]["atom_type"]["unsupported_indices"].tolist() == [0]
    assert report["fields"]["formal_charge"]["status"] == "partial"
    assert report["fields"]["formal_charge"]["missing_indices"].tolist() == [1]
    assert report["fields"]["covalent_multiplicity"][
        "unsupported_indices"
    ].tolist() == [1]
    assert report["connectivity"]["declared_completeness"] == "partial"
    assert report["fields"]["bond_type"]["origin"].tolist() == [
        "explicit",
        "inferred",
        "unassessed",
    ]
    # Edge evidence does not establish how order, stereo or aromaticity arose.
    assert set(report["fields"]["bond_order"]["origin"]) == {"unassessed"}
    assert set(report["fields"]["covalent_multiplicity"]["basis"]) == {"unassessed"}
    assert report["fields"]["coordinates"]["status"] == "missing"
    assert report["state_provenance_index"] == 2


def test_selection_reports_incident_bonds_and_unobserved_hydrogen_inventory(chain):
    report = msm.physchem.get_chemical_readiness(chain, selection=[2, 1, 1])
    assert report["atom_indices"].tolist() == [1, 2]
    assert report["bond_indices"].tolist() == [0, 1, 2]
    assert report["bonded_atom_pairs"].tolist() == [[0, 1], [1, 2], [2, 3]]
    assert report["connectivity"]["crossing_bond_indices"].tolist() == [0, 2]
    assert report["explicit_hydrogen_atom_indices"].tolist() == []
    assert report["fields"]["n_explicit_hydrogens"]["values"].tolist() == [2, 0]
    assert "missing_hydrogen_inventory" in report["unassessed_checks"]
    empty = msm.physchem.get_chemical_readiness(chain, selection=[])
    assert empty["bonded_atom_pairs"].shape == (0, 2)
    assert empty["atom_indices"].dtype == np.int64
    assert all(field["status"] == "empty" for field in empty["fields"].values())


def test_ambiguous_state_does_not_silently_use_the_first_state(chain):
    states = chain.chemical_states
    states.append_state()
    states._set_reference_index(None)
    report = msm.physchem.get_chemical_readiness(chain)
    assert report["chemical_state_status"] == "ambiguous"
    assert report["chemical_state_index"] is None
    assert report["fields"]["formal_charge"]["status"] == "missing"
    chosen = msm.physchem.get_chemical_readiness(chain, chemical_state=0)
    assert chosen["fields"]["formal_charge"]["status"] == "present"
    assert states.reference_chemical_state_index is None
    with pytest.raises(StructuralInconsistencyError):
        msm.physchem.get_chemical_readiness(chain, chemical_state=2)


def test_state_and_frame_association_and_nonfinite_coordinates(chain):
    molsys = msm.convert(chain, to_form="molsysmt.MolSys")
    molsys.chemical_states.append_state()
    molsys.chemical_states._states[1].set_atom_attribute("formal_charge", [0, 0, -1, 0])
    molsys.structures.append(
        coordinates=msm.pyunitwizard.quantity(np.zeros((3, 4, 3)), "nm")
    )
    msm.set(molsys, element="system", structure_chemical_state_index=[0, 1, None])
    xyz = np.zeros((3, 4, 3))
    xyz[1, 2, 0] = np.nan
    molsys.structures.coordinates = msm.pyunitwizard.quantity(xyz, "nm")
    with msm.pyunitwizard.context(standard_units=["pm", "fs"]):
        molsys.structures.coordinates = msm.pyunitwizard.convert(
            molsys.structures.coordinates, to_unit="angstrom"
        )
        report = msm.physchem.get_chemical_readiness(
            molsys, structure_indices=[1, 1], chemical_state="structure"
        )
    assert report["structure_index"] == 1 and report["chemical_state_index"] == 1
    assert report["fields"]["formal_charge"]["values"].tolist() == [0, 0, -1, 0]
    assert report["fields"]["coordinates"]["conflict_indices"].tolist() == [2]
    assert report["fields"]["coordinates"]["unit"] == "nm"
    unknown = msm.physchem.get_chemical_readiness(
        molsys, structure_indices=[2], chemical_state="structure"
    )
    assert unknown["chemical_state_status"] == "unassociated"
    assert unknown["fields"]["formal_charge"]["status"] == "missing"
    with pytest.raises(ArgumentError):
        msm.physchem.get_chemical_readiness(molsys)


def test_standalone_states_and_coordinate_only_forms_are_assessable(chain):
    states = chain.chemical_states
    for source in (states, msm.convert(states, to_form="molsysmt.ChemicalStatesDict")):
        report = msm.physchem.get_chemical_readiness(source)
        assert report["fields"]["atom_type"]["status"] == "missing"
        assert report["fields"]["formal_charge"]["status"] == "present"
    structures = Structures()
    structures.append(coordinates=msm.pyunitwizard.quantity(np.zeros((1, 4, 3)), "nm"))
    for source in (
        structures,
        msm.convert(structures, to_form="molsysmt.StructuresDict"),
        MolSys._from_partial_domains(structures=structures),
    ):
        report = msm.physchem.get_chemical_readiness(source, selection=[3, 1])
        assert report["chemical_state_status"] == "unavailable"
        assert report["fields"]["coordinates"]["values"].tolist() == [True, True]
        assert report["fields"]["formal_charge"]["status"] == "missing"
    unavailable = msm.ChemicalStates(n_atoms=4)
    assert (
        msm.physchem.get_chemical_readiness(unavailable)["chemical_state_status"]
        == "unavailable"
    )


def test_detached_report_and_bounded_connectivity_conflicts(chain):
    chain.topology.atoms.loc[1, "atom_id"] = "a"
    state = chain.chemical_states._states[0]
    state.bonds.loc[0, "atom2_index"] = 0
    report = msm.physchem.get_chemical_readiness(chain)
    assert report["fields"]["atom_id"]["conflict_indices"].tolist() == [0, 1]
    assert report["connectivity"]["invalid_bond_indices"].tolist() == [0]
    report["fields"]["formal_charge"]["values"][0] = 17
    report["bonded_atom_pairs"][:] = -1
    assert state.atom_attributes.formal_charge.tolist() == [0, 0, 0, 0]
    assert state.bonds.atom1_index.tolist() == [0, 1, 2]


def test_rdkit_reference_aromatic_and_virtual_hydrogens_do_not_mutate_source():
    Chem = pytest.importorskip("rdkit.Chem")
    source = Chem.MolFromSmiles("c1ccccc1")
    before = source.ToBinary()
    report = msm.physchem.get_chemical_readiness(source)
    assert (
        report["fields"]["covalent_multiplicity"]["values"].tolist() == ["aromatic"] * 6
    )
    assert report["fields"]["n_implicit_hydrogens"]["values"].tolist() == [1] * 6
    assert report["explicit_hydrogen_atom_indices"].size == 0
    assert source.ToBinary() == before


def test_numeric_and_string_selection_and_single_source_state_agree():
    source = msm.systems["caffeine"]["caffeine.sdf"]
    numeric = msm.physchem.get_chemical_readiness(source, selection=list(range(14, 24)))
    symbolic = msm.physchem.get_chemical_readiness(
        source, selection="atom_type=='H'", chemical_state="structure"
    )
    assert symbolic["chemical_state_status"] == "resolved"
    assert symbolic["chemical_state_index"] == 0
    np.testing.assert_equal(symbolic["fields"], numeric["fields"])


def test_complementary_topology_and_structures_use_shared_atom_axis(chain):
    structures = Structures()
    structures.append(coordinates=msm.pyunitwizard.quantity(np.zeros((1, 4, 3)), "nm"))
    report = msm.physchem.get_chemical_readiness(
        [chain, structures], selection=[2], chemical_state="structure"
    )
    assert report["fields"]["formal_charge"]["values"].tolist() == [0]
    assert report["fields"]["coordinates"]["values"].tolist() == [True]
    assert report["bond_indices"].tolist() == [1, 2]


def test_original_pdbqt_is_inspected_without_discarding_its_tree():
    source = Path(__file__).parents[1] / "form/data/vina_examples/1s63_ligand.pdbqt"
    original = source.read_bytes()
    report = msm.physchem.get_chemical_readiness(source)
    assert report["n_atoms"] == 30
    assert report["connectivity"]["declared_completeness"] == "partial"
    assert report["fields"]["formal_charge"]["status"] == "missing"
    assert report["fields"]["covalent_multiplicity"]["status"] == "missing"
    assert report["fields"]["coordinates"]["status"] == "present"
    assert source.read_bytes() == original


def test_h5msm_queries_one_frame_without_materializing_structures(
    chain, tmp_path, monkeypatch
):
    molsys = msm.convert(chain, to_form="molsysmt.MolSys")
    molsys.structures.append(
        coordinates=msm.pyunitwizard.quantity(np.zeros((7, 4, 3)), "nm")
    )
    output = tmp_path / "source.h5msm"
    msm.convert(molsys, to_form=output)
    from molsysmt.form import _h5msm05_modular

    def reject_full_read(*args, **kwargs):
        raise AssertionError("Readiness must not load the complete structural series.")

    monkeypatch.setattr(
        _h5msm05_modular, "read_independent_structures", reject_full_read
    )
    report = msm.physchem.get_chemical_readiness(
        output, structure_indices=[5], selection=[3, 1]
    )
    assert report["structure_index"] == 5
    assert report["fields"]["formal_charge"]["status"] == "present"
    assert report["fields"]["coordinates"]["status"] == "present"
    assert report["atom_indices"].tolist() == [1, 3]
    with pytest.raises(ArgumentError):
        msm.physchem.get_chemical_readiness(output, structure_indices=[7])


def test_h5msm_preserves_structure_state_association(chain, tmp_path):
    molsys = msm.convert(chain, to_form="molsysmt.MolSys")
    molsys.chemical_states.append_state()
    molsys.chemical_states._states[1].set_atom_attribute("formal_charge", [0, 0, -1, 0])
    molsys.structures.append(
        coordinates=msm.pyunitwizard.quantity(np.zeros((3, 4, 3)), "nm")
    )
    msm.set(molsys, element="system", structure_chemical_state_index=[0, 1, None])
    output = tmp_path / "states.h5msm"
    msm.convert(molsys, to_form=output)
    report = msm.physchem.get_chemical_readiness(
        output, structure_indices=[1], chemical_state="structure"
    )
    assert report["chemical_state_index"] == 1
    assert report["fields"]["formal_charge"]["values"].tolist() == [0, 0, -1, 0]
    unknown = msm.physchem.get_chemical_readiness(
        output, structure_indices=[2], chemical_state="structure"
    )
    assert unknown["chemical_state_status"] == "unassociated"


def test_h5msm_coordinate_only_and_undeclared_combined_axes(chain, tmp_path):
    import h5py

    structures = Structures()
    structures.append(coordinates=msm.pyunitwizard.quantity(np.zeros((1, 4, 3)), "nm"))
    output = tmp_path / "coordinates.h5msm"
    msm.h5msm.write(MolSys._from_partial_domains(structures=structures), output)
    report = msm.physchem.get_chemical_readiness(output)
    assert report["fields"]["coordinates"]["status"] == "present"
    assert report["chemical_state_status"] == "unavailable"
    molsys = msm.convert([chain, structures], to_form="molsysmt.MolSys")
    combined = tmp_path / "combined.h5msm"
    msm.convert(molsys, to_form=combined)
    with h5py.File(combined, "r+") as file:
        del file["associations"]
    with pytest.raises(StructuralInconsistencyError):
        msm.physchem.get_chemical_readiness(combined)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"selection": [-1]},
        {"selection": [4]},
        {"selection": [True]},
        {"chemical_state": "guess"},
        {"skip_digestion": "yes"},
    ],
)
def test_public_argument_validation(chain, kwargs):
    with pytest.raises(ArgumentError):
        msm.physchem.get_chemical_readiness(chain, **kwargs)


def test_native_readiness_needs_neither_rdkit_nor_ackredit():
    script = """
import importlib.abc
import sys
class Absent(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'rdkit', 'ackredit'}:
            raise ModuleNotFoundError(fullname)
sys.meta_path.insert(0, Absent())
import molsysmt as msm
report = msm.physchem.get_chemical_readiness(msm.systems['caffeine']['caffeine.sdf'])
assert report['fields']['formal_charge']['status'] == 'present'
assert 'rdkit' not in sys.modules and 'ackredit' not in sys.modules
"""
    run = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr


@pytest.mark.parametrize("form", ["native", "complementary", "h5msm"])
@pytest.mark.parametrize("single_structure", [False, True])
@pytest.mark.parametrize("requested_state", ["reference", None])
@pytest.mark.parametrize(
    "query,expected", [("name CA", [8, 18, 28, 38, 48]), ("name ZZZX", [])]
)
def test_external_reference_syntax_preserves_intended_population(
    form, single_structure, requested_state, query, expected, tmp_path
):
    """Resolve atom names without turning the reference sentinel into a state request."""
    pytest.importorskip("mdtraj")
    molsys = msm.convert(
        msm.systems["pentalanine"]["traj_pentalanine.h5msm"],
        structure_indices=[0] if single_structure else [0, 8, 3],
    )
    frame = "all" if single_structure else [2]
    source = molsys
    if form == "complementary":
        source = [molsys.topology, molsys.chemical_states, molsys.structures]
    elif form == "h5msm":
        source = tmp_path / "source.h5msm"
        msm.convert(molsys, to_form=source)
    before = msm.convert(
        molsys.chemical_states, to_form="molsysmt.ChemicalStatesDict"
    ).to_dict()
    xyz = msm.pyunitwizard.get_value(molsys.structures.coordinates, to_unit="nm").copy()
    file_bytes = source.read_bytes() if form == "h5msm" else None
    report = msm.physchem.get_chemical_readiness(
        source,
        selection=query,
        structure_indices=frame,
        chemical_state=requested_state,
        syntax="MDTraj",
    )
    numeric = msm.physchem.get_chemical_readiness(
        source,
        selection=list(reversed(expected)) + expected,
        structure_indices=frame,
        chemical_state=requested_state,
    )
    assert report["atom_indices"].dtype == np.int64
    assert report["atom_indices"].tolist() == expected
    assert report["chemical_state_index"] == 0
    assert report["structure_index"] == (0 if single_structure else 2)
    np.testing.assert_equal(report["fields"], numeric["fields"])
    np.testing.assert_array_equal(
        report["bonded_atom_pairs"], numeric["bonded_atom_pairs"]
    )
    if not expected:
        assert report["bonded_atom_pairs"].shape == (0, 2)
    np.testing.assert_equal(
        before,
        msm.convert(
            molsys.chemical_states, to_form="molsysmt.ChemicalStatesDict"
        ).to_dict(),
    )
    np.testing.assert_array_equal(
        xyz, msm.pyunitwizard.get_value(molsys.structures.coordinates, to_unit="nm")
    )
    if form == "h5msm":
        assert source.read_bytes() == file_bytes


@pytest.mark.parametrize("requested_state", [0, 1, "structure"])
def test_external_syntax_does_not_admit_explicit_or_associated_states(
    chain, requested_state
):
    """Keep the common selector's safety boundary for resolved native state requests."""
    pytest.importorskip("mdtraj")
    molsys = msm.convert(chain, to_form="molsysmt.MolSys")
    molsys.chemical_states.append_state()
    molsys.chemical_states._set_reference_index(1)
    molsys.structures.append(
        coordinates=msm.pyunitwizard.quantity(np.zeros((1, 4, 3)), "nm")
    )
    msm.set(molsys, structure_chemical_state_index=[0])
    with pytest.raises(ArgumentError):
        msm.physchem.get_chemical_readiness(
            molsys, selection="name CA", chemical_state=requested_state, syntax="MDTraj"
        )
    assert molsys.chemical_states.reference_chemical_state_index == 1
    assert msm.get(molsys, structure_chemical_state_index=True) == [0]


@pytest.mark.parametrize("file_source", [False, True])
def test_external_reference_uses_declared_reference_not_structure_state(
    tmp_path, file_source
):
    pytest.importorskip("mdtraj")
    molsys = msm.convert(
        msm.systems["pentalanine"]["traj_pentalanine.h5msm"], structure_indices=[0, 8]
    )
    molsys.chemical_states.append_state()
    charges = np.zeros(molsys.get_n_atoms(), dtype=int)
    charges[8] = -1
    molsys.chemical_states._states[1].set_atom_attribute("formal_charge", charges)
    molsys.chemical_states._set_reference_index(1)
    msm.set(molsys, structure_chemical_state_index=[0, 1])
    source = molsys
    if file_source:
        source = tmp_path / "multistate.h5msm"
        msm.convert(molsys, to_form=source)
    report = msm.physchem.get_chemical_readiness(
        source, selection="name CA", structure_indices=[0], syntax="MDTraj"
    )
    assert report["atom_indices"].tolist() == [8, 18, 28, 38, 48]
    assert report["chemical_state_index"] == 1
    assert report["fields"]["formal_charge"]["values"].tolist() == [-1, 0, 0, 0, 0]
    assert molsys.chemical_states.reference_chemical_state_index == 1
    assert msm.get(molsys, structure_chemical_state_index=True) == [0, 1]
