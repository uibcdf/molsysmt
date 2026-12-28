"""
Extended tests for molsysmt.basic.merge covering additional branches:
- selections as a list per system
- to_form explicitly specified
- keep_ids=False
- length mismatch raises ArgumentLengthError
- mixed-form systems (convert branch)
"""

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt import systems
from molsysmt._private.smonitor import (
    NotImplementedMethodError,
    StructuralInconsistencyError,
)
from molsysmt.native import Structures


def test_merge_keeps_selected_labels_from_the_first_structure_axis(
    builder_trajectory_molsys,
):
    source = builder_trajectory_molsys.structures
    source.structure_id = ["03", "17", "42"]
    merged = msm.merge([source, source], structure_indices=[[2, 0, 2], [2, 0, 2]])
    assert list(merged.structure_id) == ["42", "03", "42"]
    assert source.structure_id == ["03", "17", "42"]


def test_merge_retains_occupancy_on_both_selected_axes():
    first = Structures(
        coordinates=msm.pyunitwizard.quantity(np.zeros((3, 3, 3)), "nm"),
        occupancy=np.arange(1, 10).reshape(3, 3) / 10,
    )
    second = first.copy()
    np.testing.assert_array_equal(msm.merge([first]).occupancy, first.occupancy)

    merged = msm.merge(
        [first, second], selections=[[2, 0], [1]], structure_indices=[[2, 0], [1, 2]]
    )
    np.testing.assert_array_equal(merged.occupancy, [[0.9, 0.7, 0.5], [0.3, 0.1, 0.8]])

    second.occupancy = None
    assert msm.merge([first, second]).occupancy is None
    np.testing.assert_array_equal(first.occupancy, np.arange(1, 10).reshape(3, 3) / 10)


@pytest.fixture()
def ala_molsys(alanine_molsys):
    return alanine_molsys


@pytest.fixture()
def pro_molsys(proline_molsys):
    return proline_molsys


@pytest.fixture()
def val_molsys(valine_molsys):
    return valine_molsys


# ---------------------------------------------------------------------------
# selections as a list
# ---------------------------------------------------------------------------


def test_merge_with_per_system_selections(pro_molsys, val_molsys):
    """selections as list of 'all' works the same as a single 'all'."""
    n_atoms_pro = msm.get(pro_molsys, element="system", n_atoms=True)
    n_atoms_val = msm.get(val_molsys, element="system", n_atoms=True)
    merged = msm.merge([pro_molsys, val_molsys], selections=["all", "all"])
    n_atoms = msm.get(merged, element="system", n_atoms=True)
    assert n_atoms == n_atoms_pro + n_atoms_val


def test_merge_with_scalar_selection_broadcasts_to_all_systems(pro_molsys, val_molsys):
    """A scalar atom selection applies independently to every input system."""
    merged = msm.merge([pro_molsys, val_molsys], selections=0)
    assert msm.get(merged, element="system", n_atoms=True) == 2


def test_merge_with_numpy_selection_broadcasts_collection(pro_molsys, val_molsys):
    """A NumPy atom-index collection is shared by every input system."""
    merged = msm.merge([pro_molsys, val_molsys], selections=np.array([0, 1]))
    assert msm.get(merged, element="system", n_atoms=True) == 4


def test_merge_with_per_system_index_collections(pro_molsys, val_molsys):
    """Nested lists preserve distinct atom-index collections per system."""
    merged = msm.merge(
        [pro_molsys, val_molsys],
        selections=[[0, 1], [0, 1, 2]],
    )
    assert msm.get(merged, element="system", n_atoms=True) == 5


def test_merge_three_systems_with_list_selections(pro_molsys, val_molsys, ala_molsys):
    """selections as a list with three 'all' entries merges all atoms."""
    n_atoms_pro = msm.get(pro_molsys, element="system", n_atoms=True)
    n_atoms_val = msm.get(val_molsys, element="system", n_atoms=True)
    n_atoms_ala = msm.get(ala_molsys, element="system", n_atoms=True)
    merged = msm.merge(
        [pro_molsys, val_molsys, ala_molsys], selections=["all", "all", "all"]
    )
    n_atoms = msm.get(merged, element="system", n_atoms=True)
    assert n_atoms == n_atoms_pro + n_atoms_val + n_atoms_ala


# ---------------------------------------------------------------------------
# keep_ids=False
# ---------------------------------------------------------------------------


def test_merge_keep_ids_false(pro_molsys, val_molsys):
    """keep_ids=False merges without errors and returns correct atom count."""
    n_atoms_pro = msm.get(pro_molsys, element="system", n_atoms=True)
    n_atoms_val = msm.get(val_molsys, element="system", n_atoms=True)
    merged = msm.merge([pro_molsys, val_molsys], keep_ids=False)
    n_atoms = msm.get(merged, element="system", n_atoms=True)
    assert n_atoms == n_atoms_pro + n_atoms_val


# ---------------------------------------------------------------------------
# output form check
# ---------------------------------------------------------------------------


def test_merge_inherits_first_form(pro_molsys, val_molsys):
    """Merged system inherits the first input system's form when to_form=None."""
    merged = msm.merge([pro_molsys, val_molsys])
    assert msm.get_form(merged) == msm.get_form(pro_molsys)


def test_merge_to_form_topology(pro_molsys, val_molsys):
    """to_form='molsysmt.Topology' returns a Topology object."""
    merged = msm.merge([pro_molsys, val_molsys], to_form="molsysmt.Topology")
    assert msm.get_form(merged) == "molsysmt.Topology"
    n_atoms_pro = msm.get(pro_molsys, element="system", n_atoms=True)
    n_atoms_val = msm.get(val_molsys, element="system", n_atoms=True)
    n_atoms = msm.get(merged, element="system", n_atoms=True)
    assert n_atoms == n_atoms_pro + n_atoms_val


def test_merge_file_pdb_reports_unsupported_direct_merge_without_leaking_keep_ids():
    protein = systems["T4 lysozyme L99A"]["181l.pdb"]
    ligand = systems["T4 lysozyme L99A"]["181l.pdb"]

    with pytest.raises(NotImplementedMethodError):
        msm.merge([protein, ligand])


def test_merge_uses_named_current_schema_and_preserves_state_membership(ala_molsys):
    """The atom schema must not be treated as the retired flat positional layout."""

    left = ala_molsys.copy()
    right = ala_molsys.copy()
    assert left.topology.atoms.columns.tolist() == [
        "atom_id",
        "atom_name",
        "atom_type",
        "isotope",
        "group_index",
        "chain_index",
    ]
    left.chemical_states._set_chemical_state_atom_attribute(
        "formal_charge", [0] * left.topology.n_atoms
    )
    right.chemical_states._set_chemical_state_atom_attribute(
        "formal_charge", [1] * right.topology.n_atoms
    )

    merged = msm.merge([left, right], to_form="molsysmt.MolSys")

    charges = merged.chemical_states._get_chemical_state_atom_attribute(
        "formal_charge"
    ).tolist()
    assert charges == [0] * left.topology.n_atoms + [1] * right.topology.n_atoms
    assert (
        merged.chemical_states._get_component_indices().iloc[right.topology.n_atoms]
        >= left.chemical_states._resolve_chemical_state().components.shape[0]
    )
    assert (
        merged.topology.atoms["chain_index"].iloc[right.topology.n_atoms]
        >= left.topology.n_chains
    )


def test_merge_offsets_normalized_bond_atom_references(ala_molsys):
    left = ala_molsys.copy()
    right = ala_molsys.copy()
    bonds = right.chemical_states._get_chemical_state_bonds().copy()
    atom1 = int(bonds.at[0, "atom1_index"])
    atom2 = int(bonds.at[0, "atom2_index"])
    n_bonds = len(bonds.index)
    bonds["bond_type"] = pd.array([pd.NA] * n_bonds, dtype="string")
    bonds["donor_atom_index"] = pd.array([pd.NA] * n_bonds, dtype="Int64")
    bonds["acceptor_atom_index"] = pd.array([pd.NA] * n_bonds, dtype="Int64")
    bonds["stereochemistry"] = pd.array([pd.NA] * n_bonds, dtype="string")
    bonds["stereo_atom1_index"] = pd.array([pd.NA] * n_bonds, dtype="Int64")
    bonds["stereo_atom2_index"] = pd.array([pd.NA] * n_bonds, dtype="Int64")
    bonds["joins_components"] = pd.array([pd.NA] * n_bonds, dtype="boolean")
    bonds.at[0, "bond_type"] = "dative"
    bonds.at[0, "donor_atom_index"] = atom2
    bonds.at[0, "acceptor_atom_index"] = atom1
    bonds.at[0, "stereochemistry"] = "E"
    bonds.at[0, "stereo_atom1_index"] = atom1
    bonds.at[0, "stereo_atom2_index"] = atom2
    right.chemical_states._set_chemical_state_bonds(bonds)

    merged = msm.merge([left, right], to_form="molsysmt.MolSys")
    directional = (
        merged.chemical_states._get_chemical_state_bonds()
        .loc[
            merged.chemical_states._get_chemical_state_bonds()[
                "donor_atom_index"
            ].notna()
        ]
        .iloc[0]
    )
    offset = left.topology.n_atoms

    assert directional["atom1_index"] == atom1 + offset
    assert directional["atom2_index"] == atom2 + offset
    assert directional["donor_atom_index"] == atom2 + offset
    assert directional["acceptor_atom_index"] == atom1 + offset
    assert directional["stereo_atom1_index"] == atom1 + offset
    assert directional["stereo_atom2_index"] == atom2 + offset


@pytest.mark.parametrize("with_topology", [False, True])
def test_merge_without_chemical_states_preserves_both_ordered_axes(with_topology):
    first_xyz = np.arange(27.0).reshape(3, 3, 3)
    second_xyz = np.arange(18.0).reshape(3, 2, 3) + 50.0
    inputs = []
    for values in (first_xyz, second_xyz):
        coordinates = puw.quantity(values, "nm")
        source = coordinates if with_topology else Structures(coordinates=coordinates)
        inputs.append(msm.convert(source, to_form="molsysmt.MolSys"))

    merged = msm.merge(
        inputs,
        selections=[[2, 0], [1, 0]],
        structure_indices=[[2, 0], [0, 2]],
    )
    assert msm.get_form(merged) == "molsysmt.MolSys"
    assert merged.chemical_states is None
    assert (merged.topology is not None) is with_topology
    if with_topology:
        assert merged.topology.n_atoms == 4

    expected = np.concatenate(
        [first_xyz[[2, 0]][:, [2, 0]], second_xyz[[0, 2]][:, [1, 0]]], axis=1
    )
    coordinates = msm.get(merged, coordinates=True)
    assert puw.has_unit(coordinates, "nm")
    np.testing.assert_array_equal(puw.get_value(coordinates, to_unit="nm"), expected)
    for source, values in zip(inputs, (first_xyz, second_xyz)):
        actual = puw.get_value(msm.get(source, coordinates=True), to_unit="nm")
        np.testing.assert_array_equal(actual, values)


def test_merge_projects_protein_and_coordinate_only_nodes_in_source_order(tmp_path):
    protein = systems["T4 lysozyme L99A"]["181l.pdb"]
    bead_xyz = np.array([[[1.0, 0.5, 0.2], [1.4, 0.5, 0.2]]])
    beads = msm.convert(puw.quantity(bead_xyz, "nm"), to_form="molsysmt.MolSys")
    protein_indices = msm.select(protein, selection='atom_name == "CA"')
    assert len(protein_indices) == 162
    bead_indices = [1, 0]
    selections = [protein_indices, bead_indices]

    with pytest.raises(StructuralInconsistencyError, match="one state per source"):
        msm.merge([protein, beads], selections=selections, to_form="molsysmt.MolSys")
    cloud = msm.merge(
        [protein, beads],
        selections=selections,
        structure_indices=[0, 0],
        to_form="molsysmt.Structures",
    )
    expected_protein = puw.get_value(msm.get(protein, coordinates=True), to_unit="nm")
    assert cloud.n_structures == 1
    assert cloud.n_atoms == 164
    output = puw.get_value(cloud.coordinates, to_unit="nm")
    np.testing.assert_array_equal(output[:, :162], expected_protein[:, protein_indices])
    np.testing.assert_array_equal(output[:, 162:], bead_xyz[:, bead_indices])

    geometry = msm.convert(cloud, to_form="molsysmt.MolSys")
    path = str(tmp_path / "nodes.h5msm")
    msm.h5msm.write(geometry, path)
    restored = msm.convert(path, to_form="molsysmt.MolSys")
    assert restored.topology is None
    assert restored.chemical_states is None
    restored_xyz = puw.get_value(msm.get(restored, coordinates=True), to_unit="nm")
    np.testing.assert_array_equal(restored_xyz, output)


@pytest.mark.parametrize("n_states", [0, 2])
def test_merge_preserves_rejection_of_unaligned_declared_chemistry(
    ala_molsys, n_states
):
    source = msm.convert(
        [ala_molsys.topology, ala_molsys.structures], to_form="molsysmt.MolSys"
    )
    states = msm.ChemicalStates(n_atoms=source.topology.n_atoms)
    for _ in range(n_states):
        states.append_state()
    source.chemical_states = states

    with pytest.raises(StructuralInconsistencyError, match="one state per source"):
        msm.merge([ala_molsys, source])


def test_merge_requests_explicit_geometry_projection_for_mixed_topology_availability():
    coordinates = puw.quantity([[[1.0, 2.0, 3.0]]], "nm")
    with_inventory = msm.convert(coordinates, to_form="molsysmt.MolSys")
    without_inventory = msm.convert(
        Structures(coordinates=coordinates), to_form="molsysmt.MolSys"
    )
    with pytest.raises(
        StructuralInconsistencyError, match="requires a topology from each source"
    ):
        msm.merge([with_inventory, without_inventory])
    cloud = msm.merge(
        [with_inventory, without_inventory], to_form="molsysmt.Structures"
    )
    assert cloud.n_atoms == 2


# ---------------------------------------------------------------------------
# length mismatch errors
# ---------------------------------------------------------------------------


def test_merge_selections_length_mismatch(pro_molsys, val_molsys):
    """selections list with wrong length raises ArgumentLengthError."""
    from molsysmt._private.smonitor import ArgumentLengthError

    with pytest.raises(ArgumentLengthError):
        msm.merge([pro_molsys, val_molsys], selections=["all"])  # len 1 != 2


def test_merge_structure_indices_list_two_all(pro_molsys, val_molsys):
    """structure_indices as ['all', 'all'] merges all structures from both systems."""
    merged = msm.merge([pro_molsys, val_molsys], structure_indices=["all", "all"])
    n_structures = msm.get(merged, element="system", n_structures=True)
    assert n_structures == 1


def test_merge_flat_structure_indices_are_per_system(pro_molsys, val_molsys):
    """A flat list with one frame index per system keeps its outer meaning."""
    merged = msm.merge([pro_molsys, val_molsys], structure_indices=[0, 0])
    assert msm.get(merged, element="system", n_structures=True) == 1


# ---------------------------------------------------------------------------
# structure_indices as a list
# ---------------------------------------------------------------------------


def test_merge_with_structure_indices_list(pro_molsys, val_molsys):
    """structure_indices=['all', 'all'] works same as single 'all'."""
    merged = msm.merge([pro_molsys, val_molsys], structure_indices=["all", "all"])
    assert msm.get(merged, element="system", n_structures=True) == 1
