# Pending Proposals

This directory contains work that has not been accepted as part of the current
MolSysMT contract. A proposal may be technically detailed without being approved,
implemented, benchmarked, or scientifically validated.

Before implementation, check the proposal against current code and dependency
versions: proposals are intentionally allowed to age. Record a decision, define
acceptance criteria, and migrate durable rules into normative documents when the
work is completed.

`native_dcd_reader_rust_study_and_plan.md` is the concrete engineering study for a
MolSysMT-owned DCD reader and writer, written on 2026-08-03 at the maintainer's
request. It carries no approval to start: the go/no-go criteria remain those of
`rusterization_parallel_trajectory_io.md` and `native_format_parsers_post_1_0.md`.

Reading MDAnalysis's independent implementation alongside the VMD-derived one used by
MDTraj and Biotite turned up two disagreements that affect MolSysMT **today**: only
MDAnalysis interprets the newer CHARMM box-matrix unit cell, and the two libraries
produce time axes differing by the AKMA-to-picosecond factor from the same file.

The governing idea is section 7.0: the goal is not another DCD parser but a backend
shaped like the `file:dcd` adapter's own surface. Every getter of that form currently
decodes the whole trajectory, so counting frames costs as much as reading them and
asking for one structure costs twice as much as asking for all of them. Phase 0 should
therefore be run on its own merit — it separates adapter cost from parser cost and may
find a defect in the current adapter, whether or not any Rust is ever written.

Large architectural proposals should begin with a small evidence-gathering phase
and must not weaken dependency policy, lifecycle integrity, diagnostics, or the
scientific-validation requirements.

## Generated index

Entries carrying front matter under
[reporting_protocol.md](../reporting_protocol.md) are listed here automatically.

<!-- generated: devguide_index -->

### Open (38)

- [`add_a_native_general_ligand_hydrogen_engine_for_fixed_chemical_states.md`](add_a_native_general_ligand_hydrogen_engine_for_fixed_chemical_states.md) — [#308](https://github.com/uibcdf/molsysmt/issues/308) — Add a native general ligand hydrogen engine for fixed chemical states *(inspected)*
- [`add_an_explicit_source_form_hint_to_convert.md`](add_an_explicit_source_form_hint_to_convert.md) — [#151](https://github.com/uibcdf/molsysmt/issues/151) — Add an explicit source-form hint to convert. *(inspected)*
- [`add_compact_molecule_to_the_wrapping_functions.md`](add_compact_molecule_to_the_wrapping_functions.md) — [#173](https://github.com/uibcdf/molsysmt/issues/173) — Add compact='molecule' to the wrapping functions *(measured)*
- [`chunked_triplet_and_quartet_angular_analysis.md`](chunked_triplet_and_quartet_angular_analysis.md) — [#667](https://github.com/uibcdf/molsysmt/issues/667) — Bound native triplet and quartet angular analysis with chunked execution *(inspected)*
- [`define_faithful_openmm_runtime_and_state_snapshot_copy_contracts.md`](define_faithful_openmm_runtime_and_state_snapshot_copy_contracts.md) — [#592](https://github.com/uibcdf/molsysmt/issues/592) — Define faithful OpenMM runtime and State snapshot copy contracts. *(inspected)*
- [`define_model_aware_alphafold_sequence_and_fasta_export.md`](define_model_aware_alphafold_sequence_and_fasta_export.md) — [#733](https://github.com/uibcdf/molsysmt/issues/733) — Post-1.0 model-aware AlphaFold sequence and FASTA export *(inspected)*
- [`define_small_molecule_chemical_state_enumeration_with_atom_correspondence.md`](define_small_molecule_chemical_state_enumeration_with_atom_correspondence.md) — [#220](https://github.com/uibcdf/molsysmt/issues/220) — Define small-molecule chemical-state enumeration with atom correspondence *(inspected)*
- [`energy_minimized_placement_for_ambiguous_modified_residue_gaps.md`](energy_minimized_placement_for_ambiguous_modified_residue_gaps.md) — [#249](https://github.com/uibcdf/molsysmt/issues/249) — Energy-minimized placement for ambiguous modified-residue gaps *(measured)*
- [`ensemble_distance_moments.md`](ensemble_distance_moments.md) — [#791](https://git.uibcdf.org/MolI/molsysmt/issues/791) — Reduce distances to per-pair counts and moments in bounded memory. *(measured)*
- [`evaluate_a_native_aminoacidsequence_value_object.md`](evaluate_a_native_aminoacidsequence_value_object.md) — [#242](https://github.com/uibcdf/molsysmt/issues/242) — Evaluate a native AminoAcidSequence value object *(inspected)*
- [`evaluate_coordinate_and_box_transport_from_openff_topology.md`](evaluate_coordinate_and_box_transport_from_openff_topology.md) — [#741](https://github.com/uibcdf/molsysmt/issues/741) — Evaluate coordinate and box transport from OpenFF Topology *(measured)*
- [`evaluate_single_assessment_delegation_for_public_molecular_system_predicates.md`](evaluate_single_assessment_delegation_for_public_molecular_system_predicates.md) — [#154](https://github.com/uibcdf/molsysmt/issues/154) — Evaluate single-assessment delegation for public molecular-system predicates *(measured)*
- [`expand_and_validate_formal_charge_center_recognition.md`](expand_and_validate_formal_charge_center_recognition.md) — [#262](https://github.com/uibcdf/molsysmt/issues/262) — Expand and validate formal-charge center recognition *(inspected)*
- [`explicit_small_molecule_standardization.md`](explicit_small_molecule_standardization.md) — [#366](https://github.com/uibcdf/molsysmt/issues/366) — Provide explicit small-molecule standardization with chemical-state and atom-identity evidence. *(inspected)*
- [`fasta_handler_for_partial_sequence_systems.md`](fasta_handler_for_partial_sequence_systems.md) — [#519](https://github.com/uibcdf/molsysmt/issues/519) — Add a resource-owning FASTA handler for partial sequence systems. *(inspected)*
- [`generate_3d_conformers_for_a_fixed_small_molecule_chemical_state.md`](generate_3d_conformers_for_a_fixed_small_molecule_chemical_state.md) — [#219](https://github.com/uibcdf/molsysmt/issues/219) — Generate 3D conformers for a fixed small-molecule chemical state *(inspected)*
- [`integrate_propka_for_environment_dependent_pka_instead_of_reimplementing_it.md`](integrate_propka_for_environment_dependent_pka_instead_of_reimplementing_it.md) — [#177](https://github.com/uibcdf/molsysmt/issues/177) — Integrate PROPKA for environment-dependent pKa instead of reimplementing it. *(measured)*
- [`molecular_identity_and_scaffold_overlap_annotations.md`](molecular_identity_and_scaffold_overlap_annotations.md) — [#447](https://github.com/uibcdf/molsysmt/issues/447) — Provide reusable molecular identity and scaffold overlap annotations for leakage audits. *(measured)*
- [`observed_peptide_links.md`](observed_peptide_links.md) — [#792](https://git.uibcdf.org/MolI/molsysmt/issues/792) — Expose directed peptide links and bounded separations for one stored state. *(measured)*
- [`orientational_order.md`](orientational_order.md) — [#794](https://git.uibcdf.org/MolI/molsysmt/issues/794) — Report second moments of mapped directions on a declared common axis. *(measured)*
- [`post_1_0_chemically_specific_metal_coordination.md`](post_1_0_chemically_specific_metal_coordination.md) — [#337](https://github.com/uibcdf/molsysmt/issues/337) — Post-1.0 chemically specific metal coordination *(inspected)*
- [`post_1_0_individual_interaction_editing.md`](post_1_0_individual_interaction_editing.md) — [#335](https://github.com/uibcdf/molsysmt/issues/335) — Post-1.0 individual interaction editing *(inspected)*
- [`post_1_0_native_copy_client_qualification.md`](post_1_0_native_copy_client_qualification.md) — [#408](https://github.com/uibcdf/molsysmt/issues/408) — Extend native-copy qualification with representative client workflows after 1.0 *(inspected)*
- [`post_1_0_qualify_field_specific_h5msm_storage_precision.md`](post_1_0_qualify_field_specific_h5msm_storage_precision.md) — [#664](https://github.com/uibcdf/molsysmt/issues/664) — Post-1.0: qualify field-specific H5MSM storage precision *(inspected)*
- [`post_1_0_safer_native_mutation_boundaries.md`](post_1_0_safer_native_mutation_boundaries.md) — [#407](https://github.com/uibcdf/molsysmt/issues/407) — Evaluate safer native mutation boundaries for interaction validity after 1.0 *(inspected)*
- [`post_1_0_streaming_interactions_and_h5msm_append.md`](post_1_0_streaming_interactions_and_h5msm_append.md) — [#336](https://github.com/uibcdf/molsysmt/issues/336) — Post-1.0 streaming interactions and H5MSM append *(inspected)*
- [`post_1_0_water_paths_beyond_two_mediators.md`](post_1_0_water_paths_beyond_two_mediators.md) — [#338](https://github.com/uibcdf/molsysmt/issues/338) — Post-1.0 water paths beyond two mediators *(inspected)*
- [`profile_and_reduce_test_suite_runtime_without_weakening_coverage.md`](profile_and_reduce_test_suite_runtime_without_weakening_coverage.md) — [#122](https://github.com/uibcdf/molsysmt/issues/122) — Profile and reduce test-suite runtime without weakening coverage *(measured)*
- [`qualify_corrected_mdtraj_batch_sasa_and_retire_independent_structure_evaluation.md`](qualify_corrected_mdtraj_batch_sasa_and_retire_independent_structure_evaluation.md) — [#530](https://github.com/uibcdf/molsysmt/issues/530) — Qualify corrected MDTraj batch SASA and retire independent-structure evaluation *(inspected)*
- [`qualify_pyparsing_3_3_4_or_its_published_successor_for_mdtraj_selections.md`](qualify_pyparsing_3_3_4_or_its_published_successor_for_mdtraj_selections.md) — [#486](https://github.com/uibcdf/molsysmt/issues/486) — Qualify PyParsing 3.3.4 or its published successor for MDTraj selections *(upstream)*
- [`read_only_geometry_and_steric_plausibility_assessment.md`](read_only_geometry_and_steric_plausibility_assessment.md) — [#555](https://github.com/uibcdf/molsysmt/issues/555) — Provide explicit read-only molecular geometry and steric plausibility assessment. *(inspected)*
- [`refine_fixed_state_hydrogen_geometry_in_an_explicit_molecular_environment.md`](refine_fixed_state_hydrogen_geometry_in_an_explicit_molecular_environment.md) — [#323](https://github.com/uibcdf/molsysmt/issues/323) — Refine fixed-state hydrogen geometry in an explicit molecular environment *(measured)*
- [`requalify_newer_mkl_builds_and_retire_the_temporary_runtime_ceiling.md`](requalify_newer_mkl_builds_and_retire_the_temporary_runtime_ceiling.md) — [#403](https://github.com/uibcdf/molsysmt/issues/403) — Requalify newer MKL builds and retire the temporary runtime ceiling *(upstream)*
- [`review_bounded_retention_of_native_thread_pools_across_requested_thread_counts.md`](review_bounded_retention_of_native_thread_pools_across_requested_thread_counts.md) — [#652](https://github.com/uibcdf/molsysmt/issues/652) — Review bounded retention of native thread pools across requested thread counts *(inspected)*
- [`review_h5msm05_module_ownership_and_location.md`](review_h5msm05_module_ownership_and_location.md) — [#438](https://github.com/uibcdf/molsysmt/issues/438) — Review ownership and location of form/_h5msm05_* implementation modules *(inspected)*
- [`shared_reporting_vocabulary_across_molsyssuite.md`](shared_reporting_vocabulary_across_molsyssuite.md) — [#156](https://github.com/uibcdf/molsysmt/issues/156) — A reporting vocabulary every MolSysSuite tool can adopt unchanged. *(measured)*
- [`support_paired_rigid_and_flexible_receptor_pdbqt_forms.md`](support_paired_rigid_and_flexible_receptor_pdbqt_forms.md) — [#225](https://github.com/uibcdf/molsysmt/issues/225) — Support paired rigid and flexible receptor PDBQT forms *(inspected)*
- [`virtual_amide_directions.md`](virtual_amide_directions.md) — [#793](https://git.uibcdf.org/MolI/molsysmt/issues/793) — Return mapped virtual amide directions without placing atoms. *(measured)*

### In progress (2)

- [`evaluate_lto_and_rattler_build_for_native_conda_latency.md`](evaluate_lto_and_rattler_build_for_native_conda_latency.md) — [#205](https://github.com/uibcdf/molsysmt/issues/205) — Evaluate LTO and Rattler Build for native Conda latency *(measured)*
- [`freeze_1_0_scope_and_complete_bounded_stabilization.md`](freeze_1_0_scope_and_complete_bounded_stabilization.md) — [#334](https://github.com/uibcdf/molsysmt/issues/334) — Freeze 1.0 scope and complete bounded stabilization *(measured)*

### Blocked (2)

- [`enumerate_ligand_protomers_under_explicit_protonation_site_rules.md`](enumerate_ligand_protomers_under_explicit_protonation_site_rules.md) — [#230](https://github.com/uibcdf/molsysmt/issues/230) — Enumerate ligand protomers under explicit protonation-site rules *(inspected)*
  Blocked by uibcdf/molsysmt#220.
- [`enumerate_ligand_tautomers_and_stereoisomers_as_explicit_chemical_states.md`](enumerate_ligand_tautomers_and_stereoisomers_as_explicit_chemical_states.md) — [#229](https://github.com/uibcdf/molsysmt/issues/229) — Enumerate ligand tautomers and stereoisomers as explicit chemical states *(inspected)*
  Blocked by uibcdf/molsysmt#220.

### Partially resolved (32)

- [`add_pdbqt_file_and_string_forms_with_molsys_conversion.md`](add_pdbqt_file_and_string_forms_with_molsys_conversion.md) — [#214](https://github.com/uibcdf/molsysmt/issues/214) — Add PDBQT file and string forms with MolSys conversion *(reproduced)*
- [`add_sdf_file_form_with_molsys_conversion.md`](add_sdf_file_form_with_molsys_conversion.md) — [#215](https://github.com/uibcdf/molsysmt/issues/215) — Add SDF file form with MolSys conversion *(reproduced)*
- [`adopt_pyunitwizard_fast_paths_at_quantity_boundaries.md`](adopt_pyunitwizard_fast_paths_at_quantity_boundaries.md) — [#155](https://github.com/uibcdf/molsysmt/issues/155) — Audit PyUnitWizard fast-path adoption at quantity boundaries. *(measured)*
- [`capped_peptide_references.md`](capped_peptide_references.md) — [#655](https://git.uibcdf.org/MolI/molsysmt/issues/655) — Declare capped peptide references with mapped terminal chemistry and explicit stereochemical limits. *(measured)*
- [`charmm_force_switch.md`](charmm_force_switch.md) — [#781](https://git.uibcdf.org/MolI/molsysmt/issues/781) — Offer an explicit CHARMM force switch for mapped Lennard-Jones terms. *(measured)*
- [`compare_attributed_cation_pi_detectors_with_the_molsysmt_geometric_proposal.md`](compare_attributed_cation_pi_detectors_with_the_molsysmt_geometric_proposal.md) — [#271](https://github.com/uibcdf/molsysmt/issues/271) — Compare attributed cation-pi detectors with the MolSysMT geometric proposal *(measured)*
- [`evaluate_aaindex_modlamp_and_peptides_for_additional_physicochemical_observables.md`](evaluate_aaindex_modlamp_and_peptides_for_additional_physicochemical_observables.md) — [#485](https://github.com/uibcdf/molsysmt/issues/485) — Evaluate AAindex, modlAMP and Peptides for additional physicochemical observables *(inspected)*
- [`execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md`](execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md) — [#181](https://github.com/uibcdf/molsysmt/issues/181) — Execute every declared conversion edge in the test suite, not only audit it statically. *(measured)*
- [`first_conversion_triggers_full_form_registry_loading.md`](first_conversion_triggers_full_form_registry_loading.md) — [#382](https://github.com/uibcdf/molsysmt/issues/382) — Avoid loading the complete form registry on first conversion. *(measured)*
- [`fixed_state_hbond_site_directions.md`](fixed_state_hbond_site_directions.md) — [#375](https://github.com/uibcdf/molsysmt/issues/375) — Expose reusable fixed-state hydrogen-bond site directions through public geometry tools. *(measured)*
- [`frozen_hydration_sites.md`](frozen_hydration_sites.md) — [#816](https://git.uibcdf.org/MolI/molsysmt/issues/816) — Support assignment of explicit waters to frozen spatial hydration sites across trajectory intervals. *(measured)*
- [`gro_lipid_molecule_membership.md`](gro_lipid_molecule_membership.md) — [#804](https://git.uibcdf.org/MolI/molsysmt/issues/804) — Preserve separate molecule indices for adjacent whole lipids in GRO. *(measured)*
- [`group_contact_counts.md`](group_contact_counts.md) — [#790](https://git.uibcdf.org/MolI/molsysmt/issues/790) — Count distinct atomic contacts per group pair in sparse output. *(measured)*
- [`local_molecule_names_and_external_enrichment.md`](local_molecule_names_and_external_enrichment.md) — [#25](https://github.com/uibcdf/molsysmt/issues/25) — Separate supported local molecule labels from future database enrichment. *(inspected)*
- [`molsysviewer_tools_addon.md`](molsysviewer_tools_addon.md) — [#421](https://github.com/uibcdf/molsysmt/issues/421) — Implement a bound MolSysMT tools addon with a scientific API mirror. *(measured)*
  Blocked by uibcdf/molsysviewer#304, uibcdf/molsysviewer#314, uibcdf/molsysmt#666.
- [`native_query_shortcuts.md`](native_query_shortcuts.md) — [#128](https://github.com/uibcdf/molsysmt/issues/128) — Native objects query their domains without universal form dispatch *(measured)*
- [`neighbor_allocation_safety_performance_followup.md`](neighbor_allocation_safety_performance_followup.md) — [#692](https://github.com/uibcdf/molsysmt/issues/692) — Profile allocation-safe neighbor search overhead without weakening resource guards. *(measured)*
- [`openmm_openmmtools_capability_review_20261117.md`](openmm_openmmtools_capability_review_20261117.md) — [#12](https://github.com/uibcdf/molsysmt/issues/12) — Review reusable capabilities in the OpenMM and OpenMMTools source trees *(measured)*
- [`openmm_water_constraints.md`](openmm_water_constraints.md) — [#814](https://git.uibcdf.org/MolI/molsysmt/issues/814) — Inspect water distance constraints and harmonic angles on an existing OpenMM particle axis. *(measured)*
- [`organize_interaction_detection_by_family_before_1_0.md`](organize_interaction_detection_by_family_before_1_0.md) — [#250](https://github.com/uibcdf/molsysmt/issues/250) — Organize interaction detection by family before 1.0 *(measured)*
- [`paper_main_tex_is_an_unfilled_template_and_the_manuscript_argument_is_unrecorded.md`](paper_main_tex_is_an_unfilled_template_and_the_manuscript_argument_is_unrecorded.md) — [#191](https://github.com/uibcdf/molsysmt/issues/191) — paper/main.tex is an unfilled template and the manuscript argument is unrecorded. *(inspected)*
- [`pilot_ackredit_in_interaction_calculations.md`](pilot_ackredit_in_interaction_calculations.md) — [#27](https://github.com/uibcdf/molsysmt/issues/27) — Pilot Ackredit in interaction calculations *(measured)*
- [`promote_chemical_states_to_a_native_molsys_domain.md`](promote_chemical_states_to_a_native_molsys_domain.md) — [#254](https://github.com/uibcdf/molsysmt/issues/254) — Promote ChemicalStates to an independent native MolSys domain *(measured)*
  Blocked by uibcdf/molsysmt#334.
- [`protor_radii_types_and_provenance_in_one_evaluation.md`](protor_radii_types_and_provenance_in_one_evaluation.md) — [#728](https://github.com/uibcdf/molsysmt/issues/728) — Return ProtOr radii, assigned types and provenance from one evaluation *(measured)*
- [`remove_avoidable_biopython_dependencies_from_core_sequence_operations.md`](remove_avoidable_biopython_dependencies_from_core_sequence_operations.md) — [#243](https://github.com/uibcdf/molsysmt/issues/243) — Remove avoidable Biopython dependencies from core sequence operations *(reproduced)*
- [`runtime_dependency_api_floors.md`](runtime_dependency_api_floors.md) — [#524](https://github.com/uibcdf/molsysmt/issues/524) — Ground runtime dependency floors and restrictions in consumed APIs. *(measured)*
- [`saved_interaction_limits.md`](saved_interaction_limits.md) — [#787](https://git.uibcdf.org/MolI/molsysmt/issues/787) — Check stored measurements against the exact detector definition without a molecular system. *(measured)*
- [`sphere_section_areas.md`](sphere_section_areas.md) — [#823](https://git.uibcdf.org/MolI/molsysmt/issues/823) — Measure union areas of molecular sphere sections over finite plane patches. *(measured)*
- [`standard_residue_side_chain_reconstruction.md`](standard_residue_side_chain_reconstruction.md) — [#327](https://github.com/uibcdf/molsysmt/issues/327) — Reconstruct ambiguous standard-residue side chains with explicit geometric evidence *(measured)*
- [`steric_pair_minima.md`](steric_pair_minima.md) — [#821](https://git.uibcdf.org/MolI/molsysmt/issues/821) — Measure limiting distance ratios and hydrogen distances independently of signed-overlap ranking. *(measured)*
- [`stored_interaction_geometry.md`](stored_interaction_geometry.md) — [#788](https://git.uibcdf.org/MolI/molsysmt/issues/788) — Recompute stored interaction geometry on an explicitly mapped molecular system. *(measured)*
- [`wrapped_harmonic_restraints.md`](wrapped_harmonic_restraints.md) — [#782](https://git.uibcdf.org/MolI/molsysmt/issues/782) — Support detached wrapped harmonic torsions with per-quartet flat widths. *(measured)*

<!-- /generated -->

## Triage map

**Hand-written, and temporary.** These entries predate the reporting protocol and are
recorded in `devtools/data/devguide_migration_baseline.json` as awaiting front matter
and an issue. As each is migrated it moves into the generated index above and its line
here is removed. Until that is finished this map is the only complete list, which is
exactly the duplication the protocol removes -- it is tolerated only while the
migration is in flight.


### Reliability and contract work

- `release_1_0_execution_plan.md` — authoritative ordering guide for restoring
  conversion fidelity, productizing the Rust extension, removing Numba before
  1.0, completing documentation lifecycle work, and running the release gates.
- `technical_and_scientific_quality_improvement_program.md` — umbrella quality
  plan for the codebase, dependencies, documentation, and scientific validation.
- `docs/README.md` — index and triage of pending documentation proposals.
- `documentation_lifecycle_manifest.md` — API-to-doc/course traceability.
- `catalog_diagnostics_migration.md` — risk-ranked diagnostics cleanup.
- `benchmark_regression_gate_reliability.md` — statistically credible gates.
- `conversion_fidelity_and_molsysdict_v1.md` — executable Tier 1 conversion
  fidelity and a versioned path beyond the MolSysDict 0.1 boundary; the gate is
  operational and remaining non-exhaustive routes are explicit baseline debt.

### Scientific and ecosystem requests

- `trajectory_projection_onto_principal_components.md` — explicit per-frame
  projection onto a fitted PCA basis without confusing scores with eigenvectors.
- `chemical_metadata_preservation_sdf_mol2.md`
- `proposal_protor_atom_typing_and_radii.md`
- `topomt_requested_spatial_helpers_and_sasa.md` — Part 1 (configurable
  `probe_radius` / `n_sphere_points`) done; Part 2 (grid helpers) pending.
- `sasa_methodologies_and_acceleration_post_1_0.md` — cell-list acceleration and
  alternative SASA methodologies (LCPO, Lee–Richards).

### Exploratory architecture and operations

- `attribute_centric_molecular_system_model.md` — proposed attribute-
  centric extension of the native model for a rigorous bond contract, optional
  interaction datasets, and future reactive chemical states.
- `topology_selection_indexing_and_pyarrow.md` — immediate selection
  optimization and a separate Arrow-dtype feasibility study.
- `optional_native_columns_memory_model.md` — post-1.0 evaluation of
  schema-aware optional physical columns so topology memory scales with the
  information an instance actually contains.
- `rust_gpu_backend_options.md` — whether the Rust layer should also target the GPU.
  The landscape survey is still live post-1.0 work. Its near-term framing is
  settled: the default Rust wheel is CPU-only and Numba-CUDA has been removed, so
  any future GPU surface must pass its own scientific and failure-contract audit.
- `rusterization_hybrid_columnar_ecs_arrow_graph_engine.md`
- `rusterization_parallel_trajectory_io.md`
- `rusterization_topology_and_selections.md`
- `pyunitwizard_global_standards_conflict.md`
- `smonitor_feedback.md`
- `git_history_bloat_cleanup.md`

### Presentation, documentation, and citation

- `readme_positioning_and_1_0_refresh.md` — how MolSysMT presents itself. Accepted
  and largely applied: the README and documentation landing pages described a
  converter and a removed Numba/CUDA architecture, understated the supported
  surface, and carried code examples that did not execute.
- `migration_off_the_in_house_publication_actions.md` — two independent decisions:
  publishing the documentation through GitHub's native Pages deployment instead of a
  `gh-pages` branch of 1907 site snapshots, and building the conda packages on a runner
  per platform instead of relabelling one Linux build. The second is blocking for 1.0;
  the first is not, and removes `contents: write` from a workflow.
- `presentation_and_citation_surface.md` — partially resolved on 2026-08-07. The
  authorship question is decided and the misattributed ORCID is gone with it, and
  the duplicate landing page is deleted. Two items remain: the stale, malformed DOI
  and version in `CITATION.cff`, and the timing of the installation instructions
  against the Conda delivery track.

### Education

- `course_review/` — unresolved retrospective course improvements. This one is not a
  queue: it is outside the reporting protocol by design, and its documents carry no front
  matter and no issue. See
  [reporting_protocol.md](../reporting_protocol.md) for why, and split anything accepted
  out of it into ordinary entries here.

This index is organizational only. Priority comes from evidence, scientific
risk, effort, and an explicit maintainer decision. Proposals marked exploratory
or partially superseded must be re-scoped before implementation.

## Closed and moved out of this directory

Archived on 2026-08-07 under `../archive/resolved_proposals/`:

- `atom_axis_add_semantic_audit.md` and its evidence
  `atom_axis_add_phase1_findings.md` — **completed** through all four phases. The
  audit found the scope narrower than assumed, two of its own premises wrong, and a
  defect it had not anticipated; its seven decisions are implemented and its contract
  now lives in [`native_structures_contract.md`](../native_structures_contract.md).
  All ten acceptance criteria are walked in the archived document. One finding left
  the audit and stayed open on its own:
  [`archive/resolved_bugs/public_functions_silently_ignore_unknown_keywords.md`](../archive/resolved_bugs/public_functions_silently_ignore_unknown_keywords.md).

Archived on 2026-07-28 under `../archive/resolved_proposals/`, with a resolution
note on each:

- `rust_numba_coexistence_and_cut_plan.md` — **completed.** The cut is done; there
  is no coexistence left to manage.
- `rusterization_pilot_conclusions_and_adoption.md` — **historical pilot evidence.**
  Its measurements explain the decision; its recommendations are contradicted by
  shipped work.
- `conda_numba_preheating.md` — **withdrawn.** It preheated a JIT that no longer
  exists, through a `warmup()` API that has been removed.
- `triclinic_cell_list_completeness.md` — **resolved**, implemented and validated in
  `rust/src/neighbors.rs` and `rust/src/sasa.rs`.

Archived on 2026-07-29 after F2 closure and F3 lifecycle reconciliation:

- `explicit_form_support_registry.md` — **completed.** Every discovered form is
  explicitly classified and the release validator rejects implicit support.
- `course_module_renumbering_scheme.md` — **completed.** F1 implemented the
  20-module Core, Paths 21–54, stable labels, manifest, and validator.
- `rust_packaging_backend_design.md` — **completed.** The accepted
  setuptools-rust private-extension design passed C1–C7.
- `linear_algebra_backend_for_rust_kernels.md` — **completed.** The Rust-only
  runtime uses `nalgebra` and `faer` and passed its scientific and packaging
  gates.
- `chemical_graph_and_conversion_execution_checkpoint.md` — **completed.** The
  fixed pre-1.0 chemical-graph consolidation block is implemented.
- `chemical_state_v1_executable_contract.md` — **completed.** The accepted
  reference-state and normalized chemical-state contract is implemented for
  the 1.0 scope.
- `chemical_state_adapter_fidelity_audit.md` — **completed.** Priority inbound,
  outbound, strict-loss, and persistence adapter seams are implemented; broader
  lower-tier expansion remains deferred.
- `neighbor_list_consumer_migration.md` — **completed.** Common threshold and
  h-bond consumer paths use the shared primitive; residual modes remain on the
  matrix path by explicit design.
- `rusterization_heavy_computations.md` — **completed and superseded.** The
  exploration led to the Rust-only runtime and no longer defines future work.
- `rust_migration_documentation_and_test_residue.md` — **completed.** The
  dihedral broadcast contract is tested on both paths, archived records resolve,
  and Rust source documentation describes the production Rust-only runtime.

A proposal is archived, never deleted. If one of these questions returns it will
return with a different premise and deserves a fresh document rather than a
revived one.
