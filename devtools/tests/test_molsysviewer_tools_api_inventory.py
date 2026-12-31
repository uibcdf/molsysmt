"""Check real public declarations, unreceived routes and compatibility aliases."""

import json
from pathlib import Path

from devtools.scripts.audit_molsysviewer_tools_api import collect_inventory

# Reviewed native additions awaiting independent facade receiving.
_NATIVE_EXPERIMENTS = {
    # Projection requires a separate verified addition and returns two maps.
    "build.apply_hydrogen_addition": "primary",
    "build.load_structure_prediction": "explicit_inputs",
    "build.model_terminal_segment": "primary",
    "build.sample_side_chain_rotamers": "primary",
    "interactions.check_declared_limits": "explicit_inputs",
    "interactions.check_stored_geometry": "primary",
    "molecular_mechanics.check_particle_charge": "explicit_inputs",
    "molecular_mechanics.get_non_bonded_pair_parameters": "explicit_inputs",
    "molecular_mechanics.get_non_bonded_partition_energies": "explicit_inputs",
    "molecular_mechanics.compare_amber_parameter_inheritance": "explicit_inputs",
    "molecular_mechanics.derive_amber_partner_models": "primary",
    "molecular_mechanics.export_amber_coordinates": "primary",
    "molecular_mechanics.get_amber_polar_model": "explicit_inputs",
    "molecular_mechanics.import_amber_model": "primary",
    "molecular_mechanics.build_solvated_amber_model": "primary",
    "molecular_mechanics.verify_solvated_amber_model": "primary",
    "structure.get_alpha_carbon_chirality": "primary",
    "structure.get_circular_statistics": "explicit_inputs",
    "structure.get_group_contacts": "primary",
    "structure.get_distance_statistics": "primary",
    "structure.get_orientational_order": "primary",
    "structure.get_backbone_nh_directions": "primary",
    "chemical_states.get_peptide_links": "primary",
    "structure.get_secondary_structure_segments": "primary",
    "structure.get_sphere_section_areas": "primary",
    "structure.get_steric_overlaps": "primary",
    "topology.assess_sequence_alignment_region": "primary",
    "topology.get_invariant_sequence_pairs": "primary",
}


def test_pending_native_experiments_keep_their_reviewed_input_and_stability_contracts():
    registry = Path(__file__).resolve().parents[1] / "data/public_api_stability.json"
    symbols = json.loads(registry.read_text(encoding="utf-8"))["symbols"]
    rows = {row["path"]: row for row in collect_inventory()["functions"]}
    for path, kind in _NATIVE_EXPERIMENTS.items():
        assert symbols[f"molsysmt.{path}"]["stability"] == "experimental"
        assert rows[path]["declaration_status"] == "callable_unqualified"
        assert rows[path]["input_kind"] == kind
        assert not rows[path]["exposed"]


def test_pbc_inventory_exposes_native_triclinic_box_reduction():
    inventory = collect_inventory()
    rows = {row["path"]: row for row in inventory["functions"]}
    route = rows["pbc.reduce_triclinic_box"]
    assert route["exposed"]
    assert route["input_kind"] == "explicit_inputs"
    # Crystal operations need an explicit source that retains crystallographic records.
    assert inventory["modules"]["pbc"]["missing"] == [
        "pbc.get_crystal_neighbors",
        "pbc.get_crystal_symmetry",
    ]


def test_inventory_records_real_complete_and_missing_public_routes():
    inventory = collect_inventory()
    rows = {row["path"]: row for row in inventory["functions"]}
    assert "element.group.get_1_letter_code_from_name" in rows
    assert "element.group.amino_acid.get_1_letter_code_from_name" not in rows
    assert rows["physchem.get_peptide_chemical_template"]["exposed"]
    assert (
        rows["physchem.get_peptide_chemical_template"]["input_kind"]
        == "explicit_inputs"
    )
    assert rows["build.get_peptide_bond_candidates"]["exposed"]
    assert rows["build.assess_peptide_junctions"]["exposed"]
    assert rows["build.assess_peptide_junctions"]["input_kind"] == "primary"
    for name in (
        "get_missing_heavy_atoms",
        "get_missing_bonds",
        "get_missing_residues",
        "get_missing_terminal_cappings",
        "get_non_standard_residues",
        "get_disulfide_bonds",
        "has_hydrogens",
        "is_solvated",
    ):
        assert rows[f"build.{name}"]["exposed"]
    for name in (
        "infer_covalent_bonds",
        "assign_autodock_atom_types",
        "assign_partial_charges",
        "project_atom_names",
        "make_bioassembly",
        "merge_nonpolar_hydrogens",
        "add_terminal_atoms",
        "add_missing_virtual_sites",
        "add_missing_hydrogens",
        "add_missing_terminal_cappings",
        "editable",
        "remove_overlapping_molecules",
        "mutate",
        "build_peptide",
        "add_missing_heavy_atoms",
        "add_missing_residues",
        "get_missing_residue_coordinates_from_template",
        "model_missing_loop",
        "add_missing_bonds",
        "solve_atoms_with_alternate_location",
        "solvate",
        "reconcile_protonation",
    ):
        assert rows[f"build.{name}"]["exposed"]
        assert rows[f"build.{name}"]["input_kind"] == "primary"
    for path in [
        "element.atom.compose_atom_maps",
        "basic.add",
        "basic.append_structures",
        "basic.concatenate_structures",
        "basic.merge",
        "basic.permute_atoms",
    ]:
        assert rows[path]["exposed"]
    assert "basic.compose_atom_maps" not in rows
    for name in (
        "get_donor_atoms",
        "get_acceptor_atoms",
        "get_hbond_sites",
        "get_hbond_site_directions",
    ):
        assert rows[f"interactions.hbonds.{name}"]["exposed"]
    for path in [
        "interactions.hbonds.get_buch_hbonds",
        "interactions.hbonds.get_luzard_chandler_hbonds",
        "interactions.hbonds.get_hbonds",
        "interactions.disulfides.get_disulfide_candidates",
    ]:
        assert rows[path]["exposed"]
    for path in [
        "interactions.ionic.get_ionic_interactions",
        "interactions.hydrophobic.get_hydrophobic_interactions",
        "interactions.halogen_bonds.get_halogen_bonds",
    ]:
        assert rows[path]["exposed"]
    for path in [
        "interactions.metal_coordination.get_metal_coordination",
        "interactions.pi_pi.get_pi_pi_interactions",
        "interactions.cation_pi.get_cation_pi_interactions",
        "interactions.water_bridges.get_water_bridges",
    ]:
        assert rows[path]["exposed"]
    assert rows["basic.view"]["exposed"]
    assert inventory["modules"]["basic"]["missing"] == []
    assert rows["build.make_water_box"]["exposed"]
    assert rows["build.make_water_box"]["input_kind"] == "explicit_inputs"
    assert rows["build.add_ions"]["exposed"]
    assert rows["build.add_ions"]["input_kind"] == "primary"
    # Check each full list, including gaps predating the native additions.
    for scope, existing in {
        "build": [],
        "interactions": [],
        # The original document can declare a construct absent from the scene.
        "topology": ["topology.get_deposited_sequence"],
        "structure": [],
        "molecular_mechanics": [],
    }.items():
        additions = [
            path for path in _NATIVE_EXPERIMENTS if path.startswith(scope + ".")
        ]
        assert inventory["modules"][scope]["missing"] == sorted(existing + additions)
    assert rows["build.assess_protonation"]["exposed"]
    assert rows["build.assess_protonation"]["input_kind"] == "primary"
    assert rows["topology.get_atom_name_correspondence"]["input_kind"] == "primary"
    assert inventory["modules"]["physchem"]["missing"] == []
    assert rows["physchem.get_chemical_template"]["exposed"]
    assert rows["physchem.get_chemical_template"]["input_kind"] == "explicit_inputs"
    for name in (
        "get_donor_atoms",
        "get_acceptor_atoms",
        "get_buch_hbonds",
        "get_luzard_chandler_hbonds",
    ):
        assert rows[f"hbonds.{name}"]["exposed"]
    assert inventory["modules"]["hbonds"]["missing"] == []
    assert inventory["modules"]["molecular_dynamics"]["explicit_native_stubs"] == 2
    assert inventory["modules"]["molecular_dynamics"]["missing"] == [
        "molecular_dynamics.run_NPT_equilibration",
        "molecular_dynamics.run_NVT_equilibration",
        "molecular_dynamics.run_steps",
    ]
    assert (
        rows["molecular_dynamics.run_steps"]["declaration_status"]
        == "callable_unqualified"
    )
    assert rows["molecular_mechanics.get_forces"]["exposed"]
    assert rows["molecular_mechanics.get_forces"]["input_kind"] == "primary"
    assert rows["molecular_mechanics.get_engine_forcefield"]["exposed"]
    assert (
        rows["molecular_mechanics.get_engine_forcefield"]["input_kind"]
        == "explicit_inputs"
    )
    assert rows["molecular_mechanics.get_degrees_of_freedom"]["exposed"]
    assert rows["molecular_mechanics.get_degrees_of_freedom"]["input_kind"] == "primary"
    assert rows["molecular_mechanics.get_non_bonded_potential_energy"]["exposed"]
    assert (
        rows["molecular_mechanics.get_non_bonded_potential_energy"]["input_kind"]
        == "primary"
    )
    assert rows["molecular_mechanics.get_model_recipe"]["exposed"]
    assert rows["molecular_mechanics.get_model_recipe"]["input_kind"] == "primary"
    assert inventory["modules"]["molecular_mechanics"]["exposed_paths"] == 7
    assert rows["molecular_mechanics.get_potential_energy"]["exposed"]
    assert rows["molecular_mechanics.get_potential_energy"]["input_kind"] == "primary"
    assert rows["molecular_mechanics.potential_energy_minimization"]["exposed"]
    assert (
        rows["molecular_mechanics.potential_energy_minimization"]["input_kind"]
        == "primary"
    )
    assert (
        rows["basic.are_multiple_molecular_systems"]["input_kind"]
        == "explicit_collection"
    )
    assert rows["basic.add"]["input_kind"] == "primary"
    assert rows["attribute.get_argument_aliases"]["input_kind"] == "explicit_inputs"
    received_elements = {
        "element.is_element",
        "element.is_composed_of",
        "element.atom.compose_atom_maps",
        "element.atom.is_atom_type",
        "element.atom.normalize_atom_types",
        "element.atom.get_atom_type_from_atom_name",
        "element.atom.get_atom_type_from_atom_ff_type",
        "element.group.is_group_type",
        "element.group.get_group_type_from_group_name",
    }
    hierarchy_elements = {
        "element.chain.get_chain_id",
        "element.chain.get_chain_index",
        "element.chain.get_chain_name",
        "element.chain.get_chain_type",
        "element.entity.get_entity_id",
        "element.entity.get_entity_index",
        "element.entity.get_entity_name",
        "element.entity.get_entity_type",
        "element.entity.get_n_entities",
    }
    domain_elements = {
        "element.component.get_component_id",
        "element.component.get_component_index",
        "element.component.get_component_name",
        "element.component.get_component_type",
        "element.component.get_n_components",
        "element.molecule.get_molecule_id",
        "element.molecule.get_molecule_index",
        "element.molecule.get_molecule_name",
        "element.molecule.get_molecule_type",
        "element.molecule.get_n_molecules",
        "element.group.get_group_type",
        "element.group.small_molecule.small_molecule_is_amino_acid",
    }
    label_elements = {
        "element.group.terminal_capping.is_c_terminal_capping",
        "element.group.get_1_letter_code_from_name",
        "element.group.terminal_capping.is_n_terminal_capping",
        "element.group.amino_acid.get_standard_name",
        "element.group.small_molecule.is_small_molecule",
        "element.group.saccharide.is_saccharide",
        "element.molecule.is_molecule_type",
        "element.group.amino_acid.is_amino_acid",
        "element.group.ion.is_ion",
        "element.group.terminal_capping.is_terminal_capping",
        "element.group.nucleotide.is_nucleotide",
        "element.group.lipid.is_lipid",
        "element.group.water.is_water",
        "element.component.is_component_type",
    }
    template_elements = {
        "element.group.get_bonded_atom_pairs",
        "element.group.amino_acid.get_bonded_atom_pairs",
        "element.group.amino_acid.get_expected_heavy_atoms",
        "element.group.amino_acid.get_expected_hydrogens",
        "element.group.amino_acid.get_group_db",
        "element.group.ion.get_bonded_atom_pairs",
        "element.group.ion.get_group_db",
        "element.group.saccharide.get_bonded_atom_pairs",
        "element.group.saccharide.get_group_db",
        "element.group.small_molecule.get_bonded_atom_pairs",
        "element.group.small_molecule.get_group_db",
        "element.group.terminal_capping.get_bonded_atom_pairs",
        "element.group.terminal_capping.get_group_db",
        "element.group.water.get_bonded_atom_pairs",
    }
    actual_elements = {
        path
        for path, row in rows.items()
        if path.startswith("element.") and row["exposed"]
    }
    assert (
        actual_elements
        == received_elements
        | hierarchy_elements
        | domain_elements
        | label_elements
        | template_elements
    )
    assert all(
        rows[path]["input_kind"] == "primary"
        for path in hierarchy_elements | domain_elements
    )
    assert all(
        rows[path]["input_kind"] == "explicit_inputs"
        for path in received_elements | label_elements | template_elements
    )
    assert inventory["modules"]["element"]["missing"] == []
    assert rows["element.group.get_group_type"]["exposed"]
    for name in ("forms", "conversions", "dependencies", "syntaxes"):
        assert rows[f"supported.{name}"]["exposed"]
        assert rows[f"supported.{name}"]["input_kind"] == "explicit_inputs"
    assert inventory["modules"]["supported"]["missing"] == []
    assert inventory["modules"]["attribute"]["exposed_paths"] == 7
    assert inventory["modules"]["attribute"]["missing"] == []
    assert "supported.syntaxes" in rows
    assert rows["supported.syntaxes"]["declaration_status"] in {
        "callable_compatibility_module",
        "callable_unqualified",
    }
    for path in [
        "molecular_dynamics.run_NPT_equilibration",
        "molecular_dynamics.run_NVT_equilibration",
    ]:
        assert rows[path]["declaration_status"] == "not_implemented_stub"
        assert not rows[path]["exposed"]
    assert rows["structure.get_rotation_matrix_from_axis_angle"]["exposed"]
    assert (
        rows["structure.get_rotation_matrix_from_axis_angle"]["primary_parameter"]
        is None
    )
    assert (
        rows["structure.get_rotation_matrix_from_axis_angle"]["input_kind"]
        == "explicit_inputs"
    )
    for path, kind in {
        "structure.get_distance_clusters": "explicit_inputs",
        "structure.get_pairwise_rmsd": "primary",
        "chemical_states.normalize_indexed_hydrogen_policy": "primary",
    }.items():
        assert rows[path]["exposed"]
        assert rows[path]["input_kind"] == kind
    assert inventory["modules"]["chemical_states"]["missing"] == ["chemical_states.get_peptide_links"]
    assert (
        rows["hbonds.get_buch_hbonds"]["implementation"]
        == rows["interactions.hbonds.get_buch_hbonds"]["implementation"]
    )
    for scope, counts in inventory["modules"].items():
        actual = [row for row in rows.values() if row["path"].split(".")[0] == scope]
        assert counts["native_paths"] == len(actual)
        assert counts["missing"] == [
            row["path"] for row in actual if not row["exposed"]
        ]
        assert counts["exposed_paths"] == sum(row["exposed"] for row in actual)
        assert all(row["signature"].startswith("(") for row in actual)


def test_h5msm_inventory_exposes_all_native_file_routes():
    inventory = collect_inventory()
    rows = {row["path"]: row for row in inventory["functions"]}
    for path in (
        "h5msm.read",
        "h5msm.write",
        "h5msm.read_layers",
        "h5msm.read_axis_sizes",
        "h5msm.read_structure_column",
        "h5msm.write_layers",
        "h5msm.append_structures",
        "h5msm.migrate_04_to_05",
        "h5msm.migrate_to_05",
    ):
        assert rows[path]["exposed"]
        assert rows[path]["input_kind"] == (
            "primary" if path == "h5msm.write" else "explicit_inputs"
        )
    assert inventory["modules"]["h5msm"]["missing"] == []
    assert "h5msm.arg_digest" not in rows
