# Recorda execution provenance

MolSysMT uses Recorda for optional provenance of public molecular operations.
Review the operation's coverage when it reconstructs or modifies a molecular
system, chooses a scientific method or engine, or returns a result that a
downstream analysis needs to explain or reproduce.

## Choosing a boundary

Place capture on the public operation that owns the scientific decision.
Internal helpers and kernels contribute facts to that operation. A separately
recorded public call, such as conversion or extraction, can appear below the
calling operation. Ordinary getters and low-level helpers use their owning
operation's context when they supply inputs to its decision.

MolSysMT owns the effective selections and source axes, the method or engine
that ran, the evidence it used, the result and the reasons for skipped,
rejected or incomplete work. The caller owns protocol-level decisions such as
accepting a donor, choosing another route or releasing a result. The native
scientific report remains the detailed scientific contract. Native preparation
history describes edits retained with a molecular system. Recorda describes the
execution and its relationship to other calls. SMonitor delivers diagnostics
and Ackredit records attribution.

## Owner review

Review each family at admission and after a change to an adapter, engine,
stored interpretation, provider or capture bridge. Identify the public
decision, its native result and the journal owner. For a new boundary,
check the ordinary call and the recorded call against independent inputs
and expected outcomes. Verify the actual provider, effective axes and
omissions by reopening the operation ID. Include a nested call, policy
filtering and a failed or partial outcome. Record the tested revisions,
command, gaps and next trigger here or in a linked family report.

The [29 December control](archive/resolved_proposals/recorda_owner_review.md)
exercises conversion, extraction and preparation including biological
assembly. It covers synchronous source calls under a caller-owned session
and a private journal. The coverage table below names further boundaries
with their own checks. Review them independently when they change. An
ordinary lookup or cursor that only delivers stored rows needs no separate
operation. Revisit this exclusion if it begins choosing a method, deriving
a scientific assignment or persisting an interpretation. A change to
Recorda itself requires repeating the source control and checking affected
family-specific projections.

The 1 January review covers [CIF atom-site projection](pending_proposals/native_cif_and_binarycif.md#atom-site-projection-on-1-january-2027)
and [resident hierarchy access](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#resident-hierarchy-on-1-january-2027).
The former changes which engine interprets columns inside `convert`.
The latter checks delivery of existing inventory assignments and their
use in queries. The owning operations retain their own capture policies.

The [name resolution review](pending_proposals/native_cif_and_binarycif.md#name-resolution-in-the-inventory)
covers the existing conversion boundary. The [trajectory query review](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#joint-queries-and-embedded-inventory)
covers storage access and the existing conversion receipts. Revisit both
if the provider, source label precedence, field coverage or storage
interpretation changes.

The [CIF bond review](pending_proposals/native_cif_and_binarycif.md#bond-assembly-and-normalization)
checks the existing connectivity report after normalization. The
[MDTraj inventory review](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#pdb-and-gro-provider-inventories)
checks direct delivery of provider fields and the existing conversion
receipts. Repeat the checks if the provider graph, label mapping,
normalization or selected conversion axes change.

The [component label review](pending_proposals/native_cif_and_binarycif.md#component-labels-on-2-january-2027)
and [GRO topology review](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#selected-reader-conversions-on-2-january-2027)
cover the existing conversion boundary. Repeat these checks after changes
to component membership, reader topology ownership or graph retention.

The [MDTraj reader projection review](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#mdtraj-reader-projections-on-2-january-2027)
covers the provider graph, shared atom axis and strict loss preflight.
Inspect `mdtraj_reader_preflight` on a reported conversion and
`rejection` on a failed strict request. Recheck these records if
the provider changes its graph or if a target gains a new domain.
The [selected MDTraj field review](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#selected-mdtraj-provider-fields)
extends this boundary to resident inventories and the native H5MSM
intermediate. Reopening a strict rejection recovered `segment_id` and
`bond_type` for the retained atoms. The preflight records field names and
scopes without duplicating the topology. Repeat the check if either the
provider labels or the native bond encoding changes.

The [provider import check](pending_proposals/native_cif_and_binarycif.md#provider-import-precedence)
and [MDTraj label comparison](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#native-bridges-for-mdtraj-readers)
retain the existing conversion boundary. The lazy View getters only
read an existing snapshot. Revisit this exclusion if they start making
scientific choices or reconstructing data.

The [MDTraj pose review](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#mdtraj-to-openmm-pose-and-inventory)
verified the selected inventory, first source structure, omitted
occurrences, box transfer and time loss on the conversion leg.
`mdtraj_reader_preflight` records the reported losses. Strict rejection
records the same fields before construction. Revisit this boundary if
the pose policy, selected cell or provider topology conversion changes.

## Public contract

| Call | Native result | Capture behavior |
| --- | --- | --- |
| Ordinary call outside a session | Existing native return | No journal is created. |
| Ordinary call in an active session | Existing native return | Participating operations join the session under its capture policy. |
| `return_recorda=True` | `(ordinary_result, operation_record)` | Reuses the active session or creates a private journal for an independent call. |

When combined with `return_report=True`, the first element contains the complete
ordinary result, including the native report. Capture uses the same execution.
The caller owns the session and journal lifetime. A filtered call returns the
provider's policy-exclusion receipt when explicitly requested. Exceptions
propagate in their native type with a Recorda journal reference when available.

Use the [local Recorda bridge](../molsysmt/_recorda.py) at an adopted public
boundary and add `return_recorda=False` as a validated keyword-only argument.
Derive projections from executed steps and existing reports. Guard optional
projection work with `captures_outputs()`. The provider remains an optional
dependency, loaded through the existing bridge. The tested development source
for `recorda.call` is `90017534c0d4019111f143f5b25c0301a901bb5a`.

Record the actual method, engine and version when relevant, inputs by safe
reference, the resolved scope and index domain, and the outcome with its
reason. Use bounded summaries, counts and explicit omission reasons or
versioned artifact references for large maps and arrays. Molecular objects,
coordinates and full atom maps stay with the caller. Preserve the session's
capture policy for inputs, outputs and profiles.

## Implemented coverage

The [selected builder control](../tests/form/molsysmt_MolSysBuilder/test_cross_domain_access.py)
reopens the conversion entry by operation ID. Even when the source and
target are both MolSysBuilder, the adapter consumes the retained atom
positions and the requested structure positions, including repetitions.
The output remains editable. The conversion records no reconstruction
for the staged copy.

| Boundary | Profile | What the record owns |
| --- | --- | --- |
| `third_party.openmm.get_water_constraints` | `molecular_mechanics` | Caller-reported constraints and rigid-water request, effective per-class counts, coverage, unassessed force types, OpenMM version and particle-order assumption. The `water_constraints` output keeps one bounded example per observed pair of classes and hashes the engine XML and all group rows. The returned report holds the complete rows. Inspection leaves preparation history unchanged. |
| `physchem.get_charge`, `physchem.get_surface_area` | `physchem` | Effective population, interpretation, source units and aggregation. The Collantes records mark disputed names and pending primary evidence. OpenMM records distinguish a supplied model from a newly constructed one and identify base charges before offsets. |
| `physchem.get_chemical_template`, `physchem.normalize_aromatic_bond_orders` | `physchem` | CCD resource and definition hashes, consensus, missing stereo assignments and outcome. The separate normalization record identifies changed and unassessed bonds on the source axis. The caller retains full native reports. |
| `physchem.get_peptide_chemical_template` | `physchem` | [Declared peptide chemistry](#declared-peptide-chemistry), terminal states, H representation, link indices, optional declared and unassigned center counts and graph hash. |
| `structure.get_secondary_structure` | `structure` | Selected structure and group axes, full context size, actual MDTraj version and mode, simplified vocabulary flag and unassigned count. Empty axes record skipped execution. |
| `structure.get_group_contacts` | `structure` | Inspect `outputs["contact_axes"]` for the structure sequence and the two retained and unassigned atom populations. `outputs["group_contacts"]` records the neighbor method, inter-group and direction rules, inclusive cutoff in nm, periodic request and use, tie rule, contributor request, total pairs on each axis and empty structure count. Detailed witnesses remain in the result. Threshold group pairs in `get_neighbors` delegate to this boundary. |
| `structure.get_secondary_structure_segments` | `structure` | `segment_axis` keeps source group occurrences and one structure. `secondary_structure_segments` stores the resolved state, assignment and path methods, versions, outcome, counts by selection status and incomplete and total run counts. The returned report holds individual boundaries. |
| `convert` input refusals | `molecular_conversion` | A failed operation can expose a bounded `rejection` with missing input names, the incompatible PDB policy or the failing TOP parameterization leg. Paths and source text stay outside this diagnostic. |
| `physchem.get_atomic_radius`, `physchem.get_protor_atom_type`, `physchem.get_protor_vdw_radius` | `physchem` | Selected atom indices, elemental values or ProtOr source counts, resolved native state, rule examples and the full radius assignment digest when typing supplies radii. See [atomic radii](#atomic-radii-and-steric-evidence). |
| `structure.get_circular_statistics` | `circular_statistics` | Mean unit vector method, input angle unit, weighting flag, sample counts, effective weight sum, cancellation tolerance, status and resultant length. The mean direction is a PyUnitWizard quantity record when defined. Keep source observations and weights for replay. |
| `convert` | `molecular_conversion` | The adapter route and resolved axes, including the source form and selected structure of a companion cell imported into PDBFixer. Resident OpenMM and MDTraj inventories record the retained axis when selected. XTC and DCD conversions through Structures add `trajectory_read` to the conversion leg, with the MDTraj version, format, interval and distinct structure counts, distinct structures without a box, output dimensions, order or repetition flag and empty-axis probe flag. The counts describe the requested projection and exclude cursor restoration. Native PDBFixer export records the position source and counts of restored and parser-only bonds. OpenMM runtime exports record snapshot fields and object ownership. CIF evidence includes declared and inferred connectivity and the TPO reference and discrepancies when used. |
| `extract` | `molecular_extraction` | The resolved source selections and any delegated conversion. |
| `merge` | `molecular_merge` | Input occurrence order, ID policy and native atom, group, chain, molecule and structure mappings. The journal covers up to 32 occurrences, with counts for maps larger than 128 pairs and for unassigned memberships. Other form combinations mark maps unsupported. |
| `topology.get_invariant_sequence_pairs` | `sequence_axes`, `invariant_sequence_pairs` | Both selected group axes, scoring, method, provider, budget, stop reason, optimal count status and classification counts. Each axis above 256 positions is summarized. Up to 128 query positions retain the per-position classification and certified reference index. Longer queries use `scope=counts_only` for the classification. |
| `build.sample_side_chain_rotamers` | `rotamer_axes`, `side_chain_rotamers` | Mobile and fixed axes within selected groups, motion permission, method, library hash, budget, search completeness, local improvement, fixed collisions and stops. Mobility by group and unavailable groups with reasons retain up to eight groups each. The baseline and up to eight candidate summaries retain three witnesses each. Each candidate records whether all local overlaps disappeared and whether the peak increased. Up to eight rotamer choices per candidate link source and output groups to the same 64 changed atom examples. Full counts accompany bounded lists. |
| `structure.get_steric_overlaps` | `steric_axes`, `steric_overlaps` | Source axes, affected group indices by side, assigned state, radii, length unit, inclusive threshold and tolerance, exclusion depth, box, hydrogen treatment, evaluated count, excluded and unassessed counts by reason, signed maximum and truncation flags. Pair lists retain up to eight examples each with supplied counts. |
| `structure.get_sphere_section_areas` | `section_axes`, `sphere_sections` | Selected atom and structure positions, effective patch origins, vectors, radii, cell source, grid shape, requested and measured spacing and lower, central and upper areas. Numeric summaries include shape, up to 12 values and a SHA-256 digest of little-endian float64 values in C order. |
| `structure.least_rmsd_align`, `structure.least_rmsd_fit` | `rigid_fit` | Executed selections and fit method. For a native CPU fit, `fit_method` distinguishes the objective (`unweighted_rigid_least_squares`) from the solver (`horn_kearsley_unit_quaternion`). Report mode adds rejection reasons, alignment budgets and outcomes, input pairs and replayable transforms. Maps above 128 pairs, axes above 256 positions and transform lists longer than 16 entries are summarized by count. |
| `topology.get_sequence_alignment` | `alignment`, `alignment_columns` | The executed Biopython route and the per-column source axes when requested in the scientific report. Non-default profiles include the resolved scores, optimum and software version. Identity delegates its alignment to this operation. |
| `topology.assess_sequence_alignment_region` | `sequence_axes`, `sequence_alignment_region` | Selected and requested axes, status, provider, budgets, counts and stop reason. Non-default scoring is retained. At most two witnesses are included for regions of up to 128 positions. Larger regions record the witness count and omission flag. |
| `build.mutate` | `mutation_targets`, `mutation` | Source group indices, engine, policy, up to 32 effective targets, hydrogen completion and map availability. Mapped native edits also report counts, measurement coverage, reconstruction index and SHA-256 of the output-to-source vector encoded as little-endian int64. The native preparation history keeps the complete map. |
| `build.build_peptide` | `molecular_preparation` | [Construction evidence](#checking-peptide-construction) covers the ordered sequence, engine, inventory, placement methods and initial coordinate digest. |
| `build.add_ions` | `molecular_preparation` | [Ion placement](#counting-and-adding-ions) records the populations, charge evidence, random placement, ID policy and atom counts. |
| `build.solvate` | `molecular_preparation` | `solvation` records the water argument, effective model and template, external providers, force-field files used by the OpenMM route, box request, ion engine and charge source. For native ion placement it also carries realized counts and seed. |
| `build.make_bioassembly` | `molecular_preparation` | The assembly identifier, selected structures and chains, bounded transforms and source/output chain copies. Each of the first 16 operations records its source chain count and up to 32 source chain indices in declaration order. The native report carries full atom maps. Count all transformed alternate positions across the selected structures and copies in `n_transformed_alternate_positions`. |
| `build.add_missing_residues` | `molecular_preparation` | Source insertion sites, template references, atom counts, junction summary and measurement coverage. The native report carries maps and geometry. |
| `build.model_terminal_segment` | `molecular_preparation` | Insertion site, flank and compact source labels, fit RMSD, cutoff, attempt budget, count, stopping reason and rotamer library hash when used. Summaries cover the first 16 attempts and first 16 rotamer choices per attempt. All candidate coordinates, contact pairs and geometry stay in the native result. |
| `build.add_missing_heavy_atoms` | `molecular_preparation` | Engine, native selection, requested side-chain method, rotamer use, generated atoms, unassessed count and measured fields. |
| `build.add_missing_terminal_cappings` | `molecular_preparation` | Terminal request, selected source atoms, effective reconstruction, generated atoms, bond evidence, losses and measurement coverage. |
| `build.load_structure_prediction` | `molecular_preparation` | Inspect `operation.operations[0]["outputs"]["structure_prediction"]` for the offline reader, schema, provider profile, manifest and sequence digests, external pin use, counts by status and up to 16 reason counts. The journal describes the read. Prior execution details are declarations in the manifest. |
| `build.apply_hydrogen_addition` | `molecular_preparation` | Verified source and placement digests, pH and placement policy, bounded source parent selection, attached and skipped counts, coordinate origin, attached coordinate digest, observation coverage and losses. Both complete maps belong to the output history and scientific report. |
| `build.add_missing_hydrogens` | `molecular_preparation` | Native pH `hydrogen_placement` reports the policy, added atoms, planar amide H count and unexpected H atoms retained. OpenMM records pH, version, number of added atoms and effective placement policy. Preservation records the engine, policy and measurement coverage. The native report carries hydrogen indices, parent atom maps and selected variants. |

The [preparation coverage assessment](development_plan_0_24_0.md#preparation-coverage)
tracks the next proposed boundaries. The
[user recipe](../docs/content/user/cookbook/copying_disk_systems.md#recording-a-molecular-operation)
shows how to request an operation record. The platform calling convention and
the MolSysMT provider work are tracked in
[MolI #99](https://git.uibcdf.org/MolI/MolI/issues/99),
[MolSysMT #721](https://git.uibcdf.org/MolI/molsysmt/issues/721) and
[MolSysMT #729](https://git.uibcdf.org/MolI/molsysmt/issues/729).
The proposals for common contributor guidance and wider adoption are
[MolI #101](https://git.uibcdf.org/MolI/MolI/issues/101) and
[MolSysSuite #139](https://git.uibcdf.org/MolI/MolSysSuite/issues/139).

When a recorded extraction or conversion delegates an atom query to
MDAnalysis, `mdanalysis_selection` identifies the provider and its version,
the active or explicit structure scope, and the geometry convention. The
bounded `mdanalysis_selection_axes` entry identifies the evaluated structure
positions and matching atom indices in the source selection inventory.

A recorded operation that delegates an index query using VMD syntax can carry
`vmd_selection` and `vmd_selection_axes`. They identify the MolSysMT parser
and the resolved atom positions. Selection translation records the input and
output syntaxes and the source element in `selection_translation`. Its source
positions are in `selection_translation_axis`. MDAnalysis and VMD group or
chain export can also record the atom projection. These fields follow the
owning operation's output policy and use the standard index-size limit.

In an active session or with `return_recorda=True`, `select` without a
molecular system records the portable atom-predicate profile and both dialects
in `selection_translation`, with `mode="expression"`.
An evaluation with `return_recorda=True` has its own `molecular_selection`
operation. It records either the resolved-index export or the final selection
axis. Evaluations used as inputs to other operations still contribute facts to
the owning operation unless the caller requests a separate receipt.

### Inspecting AMBER molecule ownership

Under `outputs.conversion_path`, the native PRMTOP leg includes
`amber_molecule_partition`. Look for `ATOMS_PER_MOLECULE` or
`native_group_inference`, the declared count when available, input
particle count and retained atom and molecule counts. The
[readback test](../tests/form/file_prmtop/test_molecule_partition.py)
checks both sources of membership after a selection.

### Inspecting hydrated PDBQT reads

With the `molecular_conversion` profile and outputs enabled, the explicit
reader records `input_structure_indices` and `hydrated_pdbqt`. Compare
the input and physical text digests, atom count and generated site count
against the returned report. Keep the text, site rows and maps with the
caller. See the [readback control](../tests/form/file_pdbqt/test_hydrated_poses.py).

### Inspecting sequence file conversion

For FASTA and PIR to Topology or MolSys, inspect `sequence_inventory` on
the executed conversion leg. It identifies the reader, format, alphabet,
chain and entity ID rules, record and group counts, empty records,
repeated IDs and omitted fields. The summary omits the sequence and titles.
Use `sequence_preflight` for the requested loss policy and outcome.
The [receipt test](../tests/form/test_sequence_file_inventory.py) reopens
the journal and compares the operation with the returned report.

For a rejected Biopython export, `outputs.rejection.reason` distinguishes
`missing_sequence` from `undefined_sequence`. The
[failure controls](../tests/form/biopython_Seq/test_sequence_publication.py)
check both receipts without embedding the sequence or file payload.

### Checking UniProt and AlphaFold retrieval

Open the recorded conversion and inspect the source leg under
`outputs.conversion_path`. A UniProt conversion records `uniprot_entry`
with the accession, FASTA format, position count and SHA-256 of the UTF-8
response bytes. The [record test](../tests/form/string_uniprot_id/test_offline_access.py)
checks the digest with CRLF line endings. Identity operations do not
claim that a resource was retrieved.

An AlphaFold conversion records `alphafold_entry` with the accession,
model ID, requested version (null when omitted), effective model version
and `metadata_sha256` of the complete descriptor response. On a structure
or file route check `format` and `sha256` of the selected resource.
The descriptor sequence route records `format="sequence"` and `n_positions`.
It does not download coordinates. The [replay tests](../tests/form/string_alphafold_id/test_offline_access.py)
inspect both variants after reopening Recorda. Store the response bytes
separately when replay matters. Digests alone cannot reconstruct a model
or establish a sequence-to-group correspondence.

### Checking PDB entry retrieval

When conversion output recording is enabled, inspect `pdb_entry` on the
relevant `conversion_path` leg. A direct file download reports the resolved
`accession` and requested `format`. A projection through the parsed entry
also records earlier `failed_formats` in order and `sha256` of the successful
response bytes, including compression when present. The digest identifies
the downloaded file. The projection and connectivity evidence describe
how MolSysMT interpreted it. Getter helpers reuse the owning query scope.
The [offline fallback test](../tests/form/string_pdb_id/test_offline_access.py)
reopens the journal after a missing gzip response and compares the digest
to the BinaryCIF bytes that supplied the selected atoms.

When a selected atom inventory retains biological assembly metadata,
the public H5MSM conversion records `h5msm_selected_assembly` after a
successful write. Inspect the format version and the counts of output
chains, assemblies and operations. These counts describe the projected
catalogue. Recover individual transformations from the stored structures.
The [two-chain check](../tests/form/file_h5msm/test_validated_bioassembly.py)
reopens the journal and verifies that only the retained operation counts.

### Checking solvent exposure

`physchem.get_sasa(..., return_recorda=True)` returns areas and the
operation view. In captured outputs, `sasa_axis` identifies requested
structures. The `sasa` summary distinguishes all occluders from the
returned elements and records the engine, effective search, sphere point
count, probe radius in nm and requested and effective periodicity.
If any requested coordinate is nonfinite, `rejection` identifies the
engine, source structure index and atom index. No areas were sampled.
The [181L control](../tests/physchem/get_sasa/test_finite_occluders.py)
also checks the diagnostic after reopening the journal.

### Recording declarative access

`msm.set(..., return_recorda=True)` returns `(None, operation)`. Read
`selected_elements`, `structures` and `assignments` in the operation
outputs for the selected axes, requested chemical state and provider
of each field. A successful standalone typed edit adds `dictionary_edit`
with source and output versions, native owner and publication outcome.
Large selections use the shared bounded representation. The operation
records scope and field names without copying assigned coordinate arrays.

For a component edit through groups, `component_group_atoms.atom_indices`
records the expansion of the group selection. A successfully assigned
component label also reports the rows addressed by that field, for
example `component_name_targets.component_indices`. The shared size
limit applies to both. The [reopening check](../tests/form/molsysmt_MolSys/test_component_assignments.py)
uses a group whose atoms belong to two components.

On conversion, inspect `yaml_document` on the writing leg. The
`byte_copy` method preserves the complete source. The `serialize` method
records the emitted kind and version. Use the conversion report to
inspect schema losses. A cursor's native snapshot is an implementation
detail. Traversing chunks adds no separate scientific decisions.

For resident MDTraj writes, use the existing `molsysmt.set` operation.
[Reopen its receipt](../tests/form/mdtraj_Trajectory/test_resident_access.py)
and compare `selected_elements`, `structures` and `assignments.fields`
against the requested axes and actual owner. Serial edits on a trajectory
affect its attached topology. The recorded selection identifies the edit
scope. Independent verification requires the edited object or saved file.
Inventory and coordinate traversal alone make no new scientific decision.

### Checking sequence projections

When `msm.convert` builds a report for a sequence input, its optional
`molecular_conversion` output includes `sequence_preflight`. Inspect
`source`, `target`, `outcome`, the affected `fields` and the audited `scopes`.
A strict loss records these facts under `rejection` with reason `strict_loss`.
An unsupported axis records `unsupported_selection` and the requested field.
These summaries omit letters, paths and annotation contents. Capture policy
still controls output recording. The [journal tests](../tests/conversion_truth/test_declared_sequence_edges.py)
reopen successful and failed operations and check disabled output capture.

### Reading resident conversion decisions

When native extraction discards an inventory, the operation that executes
the extraction records `mechanical_inventory_drop` in its outputs. Inspect
`fields`, `n_particles`, `n_parameter_sets` and `reason`. The counts refer
to the source. The [reopen control](../tests/native/test_particle_parameters.py)
compares the recorded loss with the conversion report and the delivered
subset. A strict refusal never reaches the extraction step.

Atom expansion uses the same evidence when a recorded operation removes
the particle table or saved sets. For fixed-state H addition, locate the
operation by its receipt ID. Its journal can also contain a child conversion.
Compare the source counts with the [expansion control](../tests/build/test_mechanical_inventory_expansion.py).
Direct terminal attachment supplies `dropped_attributes` in its scientific
report and preparation history. It has no separate Recorda boundary.

When OpenMM pH placement or PDBFixer repair or mutation rebuilds a
native MolSys, inspect the parent operation's `mechanical_inventory_drop`
when present. It identifies `external_topology_rebuild`, the engine,
the source and output atom counts, the source particle and saved-set
counts and the discarded fields. A rebuild can invalidate the model
even when both atom counts match. The OpenMM hydrogen report lists
`dropped_mechanical_attributes` independently of Recorda. Projecting
zero additions onto the original MolSys preserves its binding.

For complementary inputs to these rebuilds and to solvation,
`mechanical_sources` lists the zero-based input positions for each populated
setting and each atom-bound field, subject to the normal index limit.
These positions identify stored requests, independently of any force field
used by the engine. The same ordered forms keep settings per input.
A single MolSys receives the last retained value per field. Inspect
`mechanical_inventory_drop.fields` for requests absent from a Modeller
or Topology output. Particle and saved-set counts are null for competing
inventories of that kind. The atom counts can be null for uninspected forms.
See the [round-trip controls](../tests/build/test_mechanical_inventory_expansion.py).

For [solvation](../tests/build/solvate/test_mechanical_inventory.py), the
drop reason is `explicit_solvation`.
Compare `requested_water_model` with `water_model` and `water_template`.
Only OpenMM consults a stored water request. PDBFixer uses its own force
field and OpenMM's default TIP3P template. The external package versions
appear in `software` when available. `ion_request` uses molar concentration.
`ion_placement` is null for provider-controlled ions.
With native placement, it summarizes the observed replacement report.
Inspect its maps in ChemicalStates. A source charge from the native pH 7
approximation cannot validate a force-field charge.

With `return_recorda=True`, inspect the last leg of
`view.operations[0]["outputs"]["conversion_path"]`. For OpenMM to MDTraj,
`openmm_inventory` gives the retained atom positions and `mdtraj_topology`
identifies the serial and group label sources. The trajectory leg adds
`mdtraj_trajectory` with cell presence, length unit and synthetic time
policy. A subsequent MDTraj PDB export records label conversion and
provider numbering in `mdtraj_pdb`.

On an OpenMM inventory read, `openmm_connectivity` records
`inference_enabled`, `inference_attempted`, `n_declared_bonds` and
`n_inferred_bonds` for the whole source. `n_retained_bonds` counts
edges with both endpoints in the selected inventory. This also holds
when a reader attaches assignments before extracting the requested atoms.
A native Topology output retains the resulting stable memberships only.
Check both the [water projection](../tests/form/test_openmm_inventory_projections.py)
and the [PSF subset](../tests/form/file_psf/test_contract.py) after
reopening the journal. Keep selection probes out of the conversion path.

For an ordinary conversion through MolSys, inspect both entries of
`conversion_path`. The first adapter receives the source indices and
the second receives `"all"` on the newly selected inventory. Check
`adapter_indices` on each leg against the [selected result](../tests/form/rdkit_Mol/test_openff_bridge.py).
In particular, `openff_partial_charges` describes the import into MolSys.
A final builder can omit those charges. Consult the conversion report
for that loss. A preflight prediction adds no executed adapter to the path.

XTC and TRR native conversions report the Rust engine in `trajectory_read`
or `trajectory_write`. XTC reports coverage of cells and use of stored
quantization scales. XTC writes also report counts of raw, absolute and
differential records and the size of the written file. TRR reports coverage
of source vector fields, omitted force structures in native projection and
the number of structures written with double precision.

Direct TRR selection through `convert` or `extract` records `trr_selection`
with source and output sizes, retained and omitted field counts, precision
counts, and whether records were copied or their encoded vectors projected.
The `trr_output_to_source` selection uses original positions, with order and
repetitions. `"all"` marks an unchanged axis. Long selections use Recorda's
bounded axis representation and carry their exact axis fingerprints in
`trr_selection`. Use the conversion report to preflight omitted pressure or
virial blocks before execution.

TPR structural conversion records `tpr_read` with the binary version,
generation, precision, selected native domain and source particle axis.
Selected outputs provide a digest and bounded sample of the output-to-source
particle map. The record identifies omitted forces and simulation input
records and states whether parameterization was transferred.

`molsysmt.third_party.gromacs.prepare_tpr()` records `gromacs_tpr_axes` and
`gromacs_tpr_preparation`. They identify the actual structure, state, particle
map, topology export, executable, input and output files by digest, settings
read from the compiled input, and TPR readback errors in native units. The
returned result retains the full map and both MDP texts. The journal bounds
axis data and includes a selected set of compiled settings. It excludes the
full MDP texts and raw CLI output. Failed commands record their exit or budget
status without storing the CLI output in the journal.

`gromacs_tpr_occurrences` captures group and molecule maps in each direction
under the same axis-size policy. `topology_export` binds the output
correspondence by digest and records the counts of molecule occurrences,
distinct templates and SETTLE terms. The preparation result carries the
unabridged occurrence maps.

`import_tpr_parameters()` records `gromacs_tpr_parameters` with the TPR and
particle-table digests, version, numerical precision, molecule occurrences,
SETTLE count and retained terms.
`tpr_parameter_atoms` identifies the identity map from compiled particles to
the imported atoms. The mechanical digest covers the effective table that
MolSysMT can persist. The TPR digest includes the full compiled run input.
`evaluate_tpr()` and the generic energy and force entry points with
`engine='GROMACS'` record `gromacs_rerun` with the executable and input
fingerprints, submitted geometry, effective CPU route and output quantities.
Force selection and repeated structure indices also use the generic force
axis record.

For a supplied GROMACS trajectory, `gromacs_rerun_axes` records the ordered
structure positions and the source-to-TPR atom permutation under the same
axis-size policy. `gromacs_rerun_source` records the structure-index and source
time digests and whether the caller supplied a map. `gromacs_rerun` binds the
per-structure boxes, submitted coordinates, energies and forces by digest.
Temporary observation identifiers can differ from the physical times. The
returned report keeps the source times and boxes.

A `file:h5md` projection records the selected atom and structure axes plus
the producer, units, velocity coverage and omitted force-sample count.
Composition with a TPR keeps this evidence on the H5MD-to-Structures leg.
The TPR supplies the inventory and chemical graph.

For GRO, `gro_read` identifies the first native entry, its coordinate
field width, time and step sources, observed velocity count and inferred
edge count before selection. The scope is
`native_first_entry_before_output_selection`. The `molecule_membership`
source, `n_molecules` and `n_single_group_lipids` describe the group and
chain inventory even when `inference_enabled` is false. That switch
controls bond inference. When inferring bonds with lipids present,
`lipid_nitrogen_pair_limits_nm` gives the N–C and N–H thresholds.
The [GRO comparison](pending_proposals/gro_lipid_molecule_membership.md)
checks both records against the same inventory.

For the MDTraj GRO adapter, inspect `mdtraj_gro` on the conversion leg
for a structural projection. For the topology route, compare
`mdtraj_inventory.source_atom_indices` with the requested positions.
The `mdtraj_gro_topology` record gives provider and retained bond counts
and whether the operation read coordinates. For MolSys the same record
identifies the inventory owner, bond evidence and graph completeness.
The provider reads an independent cursor, with time available only for
a complete title series. The counts describe the output including repeated
positions. This reader cannot deliver velocities or stored structure IDs.
The [journal control](../tests/form/file_gro/test_provider_selection_contract.py)
reopens the nested operation, checks both axes, suppresses output under
the caller's policy and reopens a failed out-of-range read. Recheck the
boundary if the reader, title interpretation or projection changes.

For an MDTraj HDF5 projection to a resident
Trajectory, `hdf5_trajectory` identifies the provider, retained atom
positions, source intervals, omitted fields and origin of time.

For a Universe, `mdanalysis_structures` records parent atom positions, source
structure positions, optional-field counts per visit, unavailable series and
the restored frame. `mdanalysis_subset` records the same axes for an
independent provider inventory and the source of its time series.
`mdanalysis_chemistry` counts omitted opaque labels on retained bonds.
The [label review](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#mdanalysis-chain-and-element-projections)
reopens `mdanalysis_inventory` for the parent positions and
`mdanalysis_labels` for the provider fields and retained chain count.
`mdanalysis_mdtraj` counts transferred segment labels. Check
`mdanalysis_preflight` for omitted fields and revisit this boundary when
the label policy or atom selection changes.
On the final leg to MDTraj, `mdtraj_native_projection` identifies omitted
velocities and the source of the output time axis.
The [journal tests](../tests/basic/test_recorda_call_provenance.py) reopen
the records and compare them with the delivered data.

On a chemical conversion, inspect the same leg for `parmed_topology`
(serial fallback count, retained bonds, known formal charges and omitted
relationships) or `openff_topology` (formal charges, bonds and box).
A native export that omits dative bonds records
`engine_bond_projection.n_omitted_dative`. Compare these counts with the
[conversion report](forms_and_conversions.md) on the same selection.
For [MDTraj to ParmEd](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#mdtraj-and-parmed-inventory-and-cell-parameters),
compare `mdtraj_inventory` with the counts in `mdtraj_parmed_inventory`
and `mdtraj_parmed_geometry`. The latter records the selected structure
count, cell transfer and omitted time. Reopen the strict time rejection
and the unsupported bond order rejection. Recheck both if the provider
changes how it stores labels, bond orders or cells.

A ParmEd structural conversion records `parmed_projection` on the
leg reading the original Structure. Compare `n_assigned_charges`,
`n_atom_ff_types` and `n_insertion_codes` with the transfer flags.
`omitted_parameters` counts selected source assignments per family.
A later export may drop working columns retained by this first leg.
`n_14_carriers` counts typed torsion objects with active endpoints.
When `explicit_adjustments_take_precedence` is true, the source has an
explicit adjustment table. Do not add its pair count to the carrier
count. `nrexcl` and `combining_rule` describe the source. They cannot
prove preservation of the effective interactions. The
[return experiment](../docs/content/user/cookbook/delivering_coordinates.md#checking-what-comes-back)
compares the reopened graph with the source potential.

If automatic model construction rejects detected assignments, inspect
`outputs["rejection"]` on the failed conversion, recipe, energy or force
operation. With outputs enabled the reason is
`unsupported_mechanical_controls` and `fields` contains recognized names.
Keep input values and exception text out of this summary. Test both
[capture policies](../tests/form/parmed_Structure/test_projection.py).

For OpenFF Topology to native Structures and MolSys, `openff_geometry`
records the placement opt-in, position source, omitted molecular conformer
count, box delivery and selected source axes. The source can be absent,
incomplete, independent molecules or OpenFF `get_positions`. The requested
structure axis and emitted row count distinguish an empty selection.
For native inventory targets, `openff_inventory` describes the unique
retained atoms in source order. For native Topology and MolSys,
`openff_hierarchy` counts the resulting groups, chains and molecules and
the atoms without a group or chain. Compare these counts with the
[declared parents](../tests/form/openff_Topology/test_chemical_contract.py)
and inspect the report for omitted insertion codes.

For either OpenFF form to MolSys, `openff_partial_charges` records the
assigned and missing atom counts after selection, the unit and the SHA-256
of the ordered little-endian float64 values in e. Unassigned molecules
contribute NumPy NaN in this digest. If every retained charge is missing,
the digest is absent (`None`). Read the counts alongside `openff_inventory`.
For H5MSM, look for the import leg in the nested conversion to MolSys.
The [capture checks](../tests/form/openff_Topology/test_chemical_contract.py)
compare the journal with the selected values after reopening the file and
check the caller's output suppression policy. No charge model is inferred.

For RDKit to MolSys, `rdkit_partial_charges` uses the same counts, units
and digest and identifies the charge property in `property_name`.
Check coverage even if a second model supplied a complete set.

For OpenFF Molecule or MolSys to RDKit, `rdkit_molecule` counts atoms,
conformers, assigned charges, mapped atoms and explicit fractional bond
properties on the output. On the return leg, `openff_molecule` records
the charge property, mapped atoms, explicit fractional orders, source
stereo reassignments, selected RDKit conformer IDs and hydrogen expansion
count. `openff_copy` distinguishes a borrowed Molecule from an independent
whole-inventory copy. `smiles_projection` identifies the actual writer,
emitted atom and map counts and source conformer count. The
[round-trip checks](../tests/form/rdkit_Mol/test_openff_bridge.py) reopen
the operation and compare these observations with the delivered graph.

On reading SMILES text or an SMI file into RDKit, `smiles_input` identifies
the parser, hydrogen policy, selected atom count before removal, hydrogens
removed and the resulting atom, isotope and map counts. Selection precedes
optional removal. Keep record names and raw text out of this summary.
Direct native SMILES and SMI reads add `smiles_multiplicity` with the
notation comparison method, RDKit version and counts by basis on the
retained bond axis. This can be a subset of the graph in `smiles_input`.
The number of unassessed rows includes relationships outside the
supported covalent profile. Keep row details in ChemicalStates.
The [record test](../tests/form/string_smiles/test_multiplicity_evidence.py)
reopens the journal after a selection across three records.
For SMILES, RDKit Mol and OpenFF Molecule sources, strict conversion or
a requested report records `graph_preflight` with source, destination,
outcome, affected fields and audited scopes. A strict refusal records
`strict_loss`. An unsupported SMILES axis can fail before preflight.
The [public tests](../tests/form/string_smiles/test_graph_projection.py)
reopen both successful observations and refusal details.

### Reading PDB and MOL2 projections

For a PDB read into MolSys, check `pdb_connectivity_read` on the conversion
leg. The requested and actual engines, method, status and declared and
inferred counts describe the canonical sites before output selection.
On fallback after an optional engine error, the record identifies the
error type. Detailed declaration diagnostics and original bond indices
remain in chemical-state preparation history.

On a native CIF or BinaryCIF export, `cif_writer` counts the selected
assemblies and operations alongside sites, structures and covalent
connections. Inspect `omitted_fields` before using the exchange copy.
The writer records counts and leaves the affine transforms in the file.

For an aligned ensemble from CIF or BinaryCIF, `cif_model_chemistry`
identifies the structure-to-state association in numeric model order
before output selection. The leg's adapter indices describe the
requested structure order and repetitions. `cif_connectivity` describes
the declared and inferred edges on retained source sites.

For an explicit CIF inventory request, follow `cif_reader.engine` on
the collection leg. For the Rust transport, the projection facts for
one block are on `cif_reader` or, for all blocks, on each entry of
`cif_reader.blocks`. Use `data_block_index` to locate the original block.
With `cif_split_models=True`, each retained `projections` entry has its
own `structure_index` and chemistry facts. At most 16 block summaries
and 16 independent projections per block are included. Inspect
`omitted_summary_count` and `omitted_projection_count` for overflow.
This limit only affects evidence. With the audited provider, follow
the individual container conversions in the recorded operations.

For a columnar CIF projection, inspect `cif_site_projection` for the
effective engine and source row count before alternate-site reduction.
On a split inventory the count belongs to the projected model. On a
Structures read the count belongs to the decoded block. Transport and
observation engines can differ with a previous editable extension.

For MDAnalysis, compare `mdanalysis_inventory.source_atom_indices` with
`pdb_projection.source_structure_indices`. Writers targeting MOL2 record the retained
`parmed_inventory` and `mol2_projection` with the selected pose, numbering,
number of element fallbacks, charge convention, bond provider and cell
presence. PDB inputs also identify ParmEd as the connectivity provider.

For [direct ParmEd files](forms_and_conversions.md#writing-parmed-files),
compare the retained positions in `parmed_inventory` with
`parmed_projection`. Check renumbered atom and group counts, changed
chain labels, rounded charges and masses, zero masses, the charge-column
flag and omitted structures. The source atom numbers need not match
the emitted serials. PDB also records `pdb_connectivity`. For native PSF
output inspect `psf_source` for the reference state, origin of masses,
edge count and omission of coordinates and bond orders. The embedded
ParmEd inventory then describes the selected graph supplied to the
writer. No journal replaces the original force field.

For a PSF file or an OpenMM CharmmPsfFile, inspect `psf_read` on the
leg to MolSys or either topology. Compare `n_source_atoms` with
`n_selected_atoms`. The source bond count precedes selection.
`assignments_retained` refers to type labels and partial charges.
`bonds_retained` describes the endpoint graph on the retained atoms.
Neither implies a complete particle table. Check
`particle_masses_retained` before assuming a custom mass survived.
A whole PSF file copy has no projection leg. The
[journal control](../tests/form/file_psf/test_contract.py) reopens
the operation for both parsed and file inputs.

For a conversion **from** MOL2 to PDB, MDTraj or OpenMM with output capture,
inspect the final entry of `outputs["conversion_path"]`. Compare
`parmed_inventory.source_atom_indices` with the original atom positions.
`mol2_export` identifies the reader, native intermediate, destination,
structure positions, retained atom and bond counts, type projection count,
charge omission, numbering, bond representation and cell delivery.
Use `return_report=True` for the omitted attributes of the selection.
The [recorded example](../tests/form/file_mol2/test_external_exports.py)
checks both results independently of the provider's inventory.

### Following a reference and its trajectory

In `outputs["conversion_path"]`, inspect `reference_projection` for the inventory
form, actual atom order, trajectory structure selection and state association.
When a native MolSys supplies an OpenMM or MDTraj topology, including one inside
Modeller or Trajectory, `chemical_state_projection` gives the requested policy,
resolved index and number of states. Compare this index with the conversion
report. A state chosen for export does not establish a missing association in
the input. See the [recorded controls](../tests/conversion_truth/test_reference_and_state_projection.py).

### Joining structure series

`append_structures` and `concatenate_structures` support per-call and session
capture. Inspect `structure_join` for the effective attribute policy, number
of destinations, and forms of up to 32 targets. Resident native targets also
report the resulting count and names of temperature and energy series. Each
append contributes its source form, selected atom count, structure indices
(subject to the axis cap), source observable names and edit mode. Compare
these names with the result to detect a dropped series. Large structures
stay outside the journal. The in-place result remains `None` inside the
optional pair. See [the regressions](../tests/basic/concatenate_structures/test_structure_series.py).

### Recording an OpenMM trajectory

Use `_, receipt = reporter.close(return_recorda=True)` for an independent
summary, or close in an active session with the `molecular_mechanics`
profile. Inspect the operation's `outputs["trajectory"]` in
`recorda.inspect_operation(receipt.journal_path, receipt.operation_id)`.
Compare `file_created`, `n_structures`, `first_step` and `last_step` with the
observed output. The reporter stores the output basename, engine and file
format versions, requested fields, interval, initial integration force
groups, bounded selected atom positions, thermodynamic scope and actual
temperature method. The kinetic estimate includes its degree count.
The simulation retains the mechanical model.

The close operation summarizes completed writes. The caller owns the
integration protocol, any interruptions and the simulation checkpoint.
The summary cannot establish exact artifact identity or the entire history
of Context changes. There is no per-step journal or copy of the trajectory
arrays. See the [reopened journal control](../tests/third_party/openmm/reporters/test_H5MSMReporter.py).

### Checking preserved observations

The native `heavy_atom_completion` and `terminal_completion` outputs include
`structural_attributes`. Compare the coverage against the scientific report.
Heavy-atom records also give the selected source groups, the number of
generated atoms, unassessed groups and whether the rotamer screen ran.
With preservation enabled, `hydrogen_observations` identifies the effective
engine, policy and resulting coverage. Missing entries count all structure
and atom positions, including pre-existing gaps. Absent fields report a
null count. Keep incoming confidence metadata distinct from experimental
measurements. Use the original source documentation for interpretation.

### Checking peptide construction

Request `return_recorda=True` and inspect
`view.operations[0]["outputs"]["peptide_construction"]` under the
`molecular_preparation` profile. The builder reports the ordered group
name digest (compact JSON), group, atom and bond counts, and the digest
of the initial Cartesian coordinates (C-ordered little-endian float64 nm)
before any requested output conversion. The builder does no minimization.

The native route records counts by template source and the bundled
template identity when used. Inspect `junction_counts` for the actual
`planar_amide` and `steric_search` placements. Template proline now uses
the same planar rule. Older records identify the former ring search as
`proline`. Unlinked neighboring groups are counted separately.
Compare `minimum_nonbonded_heavy_distance_nm` with
`minimum_nonbonded_distance_nm`, which includes hydrogens. Both exclude
direct bonds and return null without an eligible pair. The 0.12 nm
warning threshold detects very short contacts. Keep the full structure
for an atom-specific steric assessment. The LEaP route records the requested ff14SB recipe, mbondi2
radii and engine warning count. Keep the external installation identity
separately for exact replay. The [receipt tests](../tests/build/build_peptide/test_amide_geometry.py)
reopen both records and compare each digest with the returned native model.

### Checking terminal completion

`build.add_missing_terminal_cappings` uses the `molecular_preparation` profile.
For a native repair, inspect `terminal_selection`, `terminal_request` and
`terminal_completion`. The last output includes the number and evidence of
introduced bonds, coverage, dropped attributes and unassessed count when an
exact reconstruction report exists. An empty selection may return a copy
without running the engine. For explicit cap placement, inspect
`terminal_caps` for the number of structures and trans links and
`placement_counts` for the N-bound hydrogen, ring carbon, extended
phi or carbonyl oxygen rules. Each cap step in the reconstruction
report records its group and anchor indices on that step's input axis.
External completion has no exact atom map.
The [reconstruction report](BUILD_ECOSYSTEM.md#buildadd_missing_terminal_cappings)
and preparation history retain the detailed native evidence.

### Changing one restraint scale

For `third_party.openmm.forces.build_position_restraint` inspect
`outputs.position_restraint`. The source and particle positions and reference
coordinates are inline for up to 32 terms. Larger calls retain a source axis
digest, the force digest and the number of terms. The native report carries
the complete axes. The named wrapped harmonic builder adds `scale_parameter`,
`default_scale` and `force_sha256` to `dihedral_restraint`.
After a successful `set_restraint_scale` call inspect `outputs.restraint_scale`
for the previous and verified scale, parameter, force index, group,
OpenMM version and the same construction digest. The journal cannot replace
the installed force or an OpenMM checkpoint.

### Checking detached torsions

`third_party.openmm.forces.build_dihedral_restraint` uses the
`molecular_mechanics` profile. The `dihedral_restraint` output records
the method, signed angle convention, amplitude or stiffness, mapping mode, counts, spatial
periodicity, force group and software. Up to 32 terms include the ordered
axes and targets. For all sizes `terms_sha256` hashes the source quartets,
particle quartets and target radians, in that order, as C-order little-endian
int64, int64 and float64 arrays. The wrapped harmonic profile appends
half-widths in radians as little-endian float64 to the digest. Small
records also include the widths. The stiffness in kJ/(mol rad²) and
antipodal branch are recorded at every size. Keep the complete `return_report=True` result
under `report` for replay. Construction does not establish that a caller
attached the force or used it during minimization.

### Counting and adding ions

The OpenMM inventory leg can include
`openmm_native_inventory.isolated_charmm_ions`, a count by recognized
source label among retained groups. Other ions are outside that field.
Count all ions with `get(n_ions=True)`. A selected PSF import records
only retained ions even when the full topology is read first.

`build.add_ions(..., return_report=True, return_recorda=True)` returns
the ordinary dictionary alongside its operation. Read `ion_replacement`
in the operation outputs for the effective method, requested counts,
added populations, charge source, random seed and trials, clearances,
label policy and native atom counts. The native report holds the maps and
the removed water positions. Preserve output suppression under the active
capture policy. See [the journal replay](../tests/build/test_add_ions.py).

### Inspecting OpenMM conversions

For construction from MolSys or OpenMM Topology, read
`openmm_inventory.source_atom_indices` on the conversion leg to recover
the retained source order. A nested conversion of the full projected
topology keeps those indices. Compare `chemical_state_projection` on a
native conversion and `openmm_initial_pose` on Simulation construction.
The pose index belongs to the selected native source or to the supplied
coordinate series as indicated by its source field.

Inspect `openmm_context` or `openmm_simulation` for the effective
platform and position initialization. `openmm_integrator` includes the
step in ps. OpenMM Langevin integrators also supply the bath temperature
in K and friction in inverse ps. For an explicit preflight the operation
outputs include `openmm_preflight`. On strict loss read the fields and
scopes under `rejection`. An ensuing `msm.set` records the selected
particles on the new runtime axis. The [journal checks](../tests/form/openmm_Topology/test_engine_construction.py)
reopen both operations and a strict refusal.

For a PDB path, compare the requested `adapter_indices` with
`pdb_projection.source_structure_indices` and
`openmm_inventory.source_atom_indices` on the recorded conversion leg.
The latter positions refer to the original inventory even if a downstream
builder consumes every atom of the subset. For PDBFixer, the projection
also counts surviving sequences and modified groups.

The shared OpenMM topology constructor records `openmm_parameterization`
when a conversion captures outputs. Compare its engine version, force
field, solvent, standard resources, count of additional resources,
particle and constraint counts and periodicity with the result. Each
nonbonded entry comes from the compiled force. Cutoff and switch distances
use nm and are null when inactive. The record summarizes the construction.
Exact numerical replay still needs the source, any additional resources
and the engine environment. The [PDB controls](../tests/form/file_pdb/test_openmm_exports.py)
reopen the journal and compare its settings with the force itself.

For `third_party.openmm.build_parameterized_system`, `particle_axes` records
both prepared/particle map directions and omitted prepared positions.
Axes longer than 256 positions retain counts. Keep the full native report
for projection. `openmm_parameterization` records the order rule, selected
structure and chemical state, particle and mapped bond counts, force field,
recipe files and supplied XML digests. Its `reaction_field_dielectric` entry
retains `requested`, `effective` and `applicable`. A null request leaves the
provider choice unchanged. A null effective value means this control does
not apply to the recipe, even if the raw force has a stored dielectric.
See the [mapped reaction-field controls](../tests/third_party/openmm/test_reaction_field_dielectric.py).

A requested CHARMM force switch adds `lennard_jones_switch` to the
builder report and `openmm_parameterization`. It identifies the custom
forces, onset and cutoff in nm, special pair and exclusion counts, tables
and correction policy. The recipe digest covers the added field when
present. The System digest covers the expressions and pair data. The
[force checks](../tests/third_party/openmm/test_charmm_force_switch.py)
verify both identities, including unchanged electrostatic settings.

The builder lists `unused_stored_parameters` and records
`stored_parameters_sha256` separately from construction identity version 2.
The digest covers working atom columns and the canonical particle table.
It excludes saved alternatives, settings and assignment reports.
The verifier's `stored_parameters` compares construction and current
digests and reports `changed`. Missing evidence gives null. Changes here
alone do not invalidate a template-built model.

The builder's `openmm_parameterization.identity` binds the selected
prepared chemistry, native and particle coordinates, scope, immediate
map, topology, recipe and OpenMM System to their construction digests.
`third_party.openmm.verify_parameterized_system` records the complete
bounded JSON report as `parameterization_verification`. A missing record
remains unevaluated. A mismatch retains both sets of digests. See the
[identity tests](../tests/third_party/openmm/test_verify_parameterized_system.py)
for independent mutations and the agreement with partition energy axes.

When preparation maps are supplied, `openmm_parameterization` also
records `source_atom_map_sha256`. It binds the upstream source count and
ordered particle-to-source indices separately from the immediate map.
With `reference_molecular_system`, the particle reader verifies that
correspondence and records the digest alongside `reference_chemistry_sha256`,
`reference_chemical_state_index` and `n_reference_atoms`. Compare
`n_extra_particles` with the additional dependent sites. A site already
present in the reference inventory counts toward `n_virtual_sites` only.
Keep the construction report for the actual stages and maps.

For the two [explicit particle transfers](forms_and_conversions.md#transferring-an-openmm-potential)
under `third_party.openmm`, inspect `particle_transfer` on each
`molecular_mechanics` operation. A read includes the comparison with the
prepared source. A build supplies the new System digest. Compare
`particle_parameters_sha256` across operations to follow the complete
table and map. Compare `system_sha256` against the particular System used
at that step. Neither digest establishes physical suitability. The record
also includes the OpenMM version, nonbonded method, particle count, term
counts and torsion kind counts. `n_distance_constraints` counts actual
System rows, including any rigid-water targets. The particle digest binds
the ordered pairs and target distances independently of harmonic terms.
Check `n_virtual_sites` and `virtual_site_kind_counts` across both operations.
The digest also binds site indices, ordered parents and construction rules.
For XML input with a separate 12–6 force, `tabulated_lj` records `n_types`,
`n_inactive_types` and the inactive σ source. `empty_torsion_forces`
counts omitted zero-row force objects by class when present. Both are
source observations. The rebuilt standard force has a different layout.
The arrays stay outside the journal.
With output capture enabled, refused profiles record a bounded reason
under `rejection`. The [journal controls](../tests/third_party/openmm/test_particle_transfer.py)
reopen successful and rejected operations under the caller's policy.

For `molecular_mechanics.potential_energy_minimization`, `minimization`
records method, platform, budget, measured stopping evidence, active force
groups and initial and final energies in kJ/mol. An observed ordinary
L-BFGS run uses the reporter even when `return_report=False`. This adds
state reads, model serialization and callback work. With output capture
disabled, the ordinary path keeps the caller's report choice. Local runs
add `mobile` and `local_model` with bounded
source and particle selections, counts, System and map digests, and
particle position digests before and after optimization. Experimental FIRE
also records the adaptive step settings, rejected trials and velocity
resets. Request a report to retain sampled optimizer history separately.
For an in-place L-BFGS Context, the optional `history_selection` records
the particle scope. `minimization.coordinate_history` summarizes the raw
callback policy, retained indices, omissions and final budget projection.
Keep the returned unit-bearing array separately. The [callback controls](../tests/molecular_mechanics/potential_energy_minimization/test_callback_positions.py)
reopen the journal and compare the coordinates against OpenMM.

The [minimization controls](../tests/molecular_mechanics/potential_energy_minimization/test_recorda.py)
reopen the owning operation by ID. Its `model_selection` identifies
`on_demand`, `recipe`, `provided_engine_model` or `prepared_model`.
`control_origins` describes construction choices made in this call.
A supplied model has no such choices. Use a verified prepared report for
known settings. Never infer the force field from a live Context.

Mapped `model_selection` reports `unused_stored_parameters` on the
current carrier, even when the construction used a different collection
of working values. The builder and minimizer each own their observations.
The minimizer's `parameterization_check.stored_parameters` carries
the separate comparison for an immediate mapped source. A precursor
cannot establish the original working values. A builder without an
identity cannot establish model continuity.

The ordinary path records the System digest, live globals, initial box
and initial and final particle position digests in nm. The mapped path
keeps the original System digest and particle position digests in
`local_model`. Compare `model_selection.working_system_sha256` after
applying the fixed-particle policy. The two digests can differ. Both
paths summarize at most eight standard nonbonded forces with lengths in
nm and an omission count. These summaries cannot reconstruct a System.

`coordinate_update` identifies the actual target form and in-place mode.
For a native result with a mechanical domain, `stored_mechanics` lists
populated setting names, the stored force-field name when bounded, atom-bound
fields and particle and saved-set counts. This describes memory after a
successful update. A separate file operation owns persistence to disk.

On an unsupported mechanical override the minimizer declares a bounded
`rejection` with recognized control names when capturing outputs. The
operation remains failed. Other failures retain provider lifecycle
evidence. Keep exception messages and raw values out of the projection.

For ordinary L-BFGS on a prepared native MolSys, a captured child
conversion carries `openmm_parameterization` on the `conversion_path`
leg that creates the Context. With both operations and their outputs
enabled, inspect that leg for the recipe resources and chemical state
projection. The parent preserves the optimization and model summary
even under a mechanics-only capture policy. Neither step
populates a previously empty mechanical domain. The [trialanine control](../tests/molecular_mechanics/potential_energy_minimization/test_on_demand.py)
checks these observations against the compiled recipe and native storage.

For mapped OpenMM builder inputs, inspect
`view.operations[0]["outputs"]["parameterization_check"]`. The minimizer
owns this comparison. The journal identifies the chosen map, observed
digests and unchecked fields. `verified` covers all nine fields.
`partial` covers only the six export fields when the caller supplied a
precursor. The upstream map remains outside the trusted record.
`unevaluated` marks legacy models without an identity entry. The
[local checks](../tests/molecular_mechanics/potential_energy_minimization/test_local_minimization.py)
reopen the journal on both axes and compare it to the native report.

For [fixed-solute relaxation](development_plan_0_24_0.md#bounded-solvent-relaxation),
inspect `view.operations[0]["outputs"]["solvent_relaxation"]`. This entry
binds the verified initial coordinates to the returned wet pose and
distinguishes the dry mapping, immediate wet mapping, original System
and working copy. It records omitted and retained constraint counts,
initial deviations, fixed displacement, requested mobile threshold and
post-projection mobile physical force RMS. Read the optimizer objective,
effective threshold, budget, stop and final relative constraint error
from `minimization`. Keep both complete maps and the original construction
record with the scientific results. The preparation history describes
placement, while the journal describes the subsequent operation.

For `MolecularMechanics.set_parameters`, inspect
`operation.operations[0]["outputs"]["mechanics_update"]` after requesting
`return_recorda=True`. It records normalized settings with units, assigned
and cleared fields, invalidated assignment reports, the count of unprocessed
keywords and coverage per updated atom column. Keep the native table for
the values themselves. Looking up resource names requires no engine.
`MolecularMechanics.to_openmm_ForceField` records `forcefield_resources`
with the chosen labels, ordered XML files, OpenMM version and loading
outcome. This confirms template loading. System construction has its own
evidence. The [native controls](../tests/native/test_molecular_mechanics_parameters.py)
reopen both records.

When `convert` builds an OpenMM model with a separate mechanics input,
`mechanics_composition` records the ordered source forms, the constructor's
carrier index and the origin of each request. For complementary inputs,
`control_providers` lists the input positions carrying each supported
setting in caller order, even when an explicit argument supersedes them.
The final index supplies the stored value. Ordinary minimization and
recipe inspection keep this evidence under their own capture boundaries.
The usual selection limit applies. For a collection receiving coordinates,
`coordinate_update.target_index` identifies the item and `stored_mechanics`
describes that item when native. A single target has a null index.
Check the [observed forces and constraints](../tests/basic/convert/mult_to_one/test_composed_openmm_settings.py)
separately. On conversion to a parameter dictionary,
inspect `mechanics_projection.omitted_reports` on the conversion path
for discarded assignment evidence. The same conversion leg records
`format_version`, the retained `n_parameter_sets` and
`omitted_parameter_sets`. A typed transfer records version `1.0` in
both directions. Keep arrays and per-set evidence in the transported
domain. The [reopening test](../tests/form/molsysmt_MolecularMechanicsDict/test_versioned.py)
checks these bounded fields in the journal. For a recorded bulk edit use
`MolecularMechanics.set_parameters`. Ordinary `msm.set` has no separate
capture boundary for these fields.

For a particle replacement with `set_parameters` inspect
`mechanics_update.settings.particle_parameters`. The conversion path
records `mechanics_projection.source_particles` and `omitted_particles`
when projecting a working particle table. Both summaries give the total
and extra particle counts and a digest covering the four vectors and the
atom map. The arrays stay in the mechanical domain. Saved set digests
also bind these fields. See the [journal checks](../tests/native/test_particle_parameters.py).

For `check_particle_charge`, inspect `outputs["particle_charge"]` on the
operation. It contains the bounded scientific report, including the selected
convention, working or saved scope, binding status, reference evidence,
tolerance, status and reason. A valid table contributes its digest and
counts. A comparison contributes a signed residual in elementary charge.
An unavailable reference leaves that field null even when the total is
known. The [readback controls](../tests/molecular_mechanics/test_check_particle_charge.py)
compare the reopened record with the report for agreement, disagreement
and missing evidence.

When a pair model is present both summaries include `combining_rule`
and `n_exceptions`. The particle digest includes the rule and all ordered
replacement parameters. In `get_non_bonded_pair_parameters` record
`requested_pairs` on the supplied axis and `non_bonded_pairs` with the
status, reason, model evidence and digest of the complete report. Native
reports distinguish the mapped atom counts from `n_unmapped_exceptions`.
The journal omits both sets of inventories and the per-pair output rows.
See the [reopen control](../tests/molecular_mechanics/test_native_non_bonded_pairs.py).

Declared bonded tables add `n_harmonic_bonds`, `n_harmonic_angles` or
`n_periodic_torsions` to the same particle summaries. Omit counts for
unknown families. A declared empty table contributes zero. For periodic
torsions `torsion_kind_counts` separates proper, improper and unknown
rows. The digest covers every ordered tuple, spatial periodicity flag,
classification and numerical parameter. The
[journal control](../tests/native/test_bonded_terms.py) compares reopened
update and conversion evidence with the receiving particle fingerprint.

Use `n_distance_constraints`, `n_virtual_sites` and `virtual_site_kind_counts`
when the respective inventories are declared. The [geometry control](../tests/native/test_particle_geometry.py)
checks the digest of the full parameters, including ordered parents.
For explicitly requested rigid water, `build_parameterized_system` records
`rigid_water_groups.normalized_group_indices` and the verified counts
under `rigid_water`. The [water control](../tests/third_party/openmm/test_rigid_water.py)
checks the journal and the effective recipe independently.

The native `save_mechanical_parameters` and `get_mechanical_parameters`
operations record `mechanical_parameter_set`. It includes the action,
index, outcome, available source and parameter digests and the reason
for withholding a result. Full charge vectors and atom maps stay in the
native report and H5MSM. The [reopen control](../tests/native/test_mechanical_parameter_sets.py)
matches an initial capture and a stale retrieval through the binding digest.
The [mapped ParmEd control](../tests/form/parmed_Structure/test_amber_parameters.py)
checks the saved state and parameter digests and a subsequent bond edit.

### Reading an Interchange potential

`third_party.openff.get_particle_parameters` owns a `molecular_mechanics`
operation. With output capture enabled, inspect `outputs["particle_transfer"]`
for both provider versions, the selected state, the ordered native and
projected graph digests, the caller map digest, the particle digest,
coverage counts, 1–4 scales and omitted fields. The graph digests can
differ under permutation. They identify each input independently.
`working_partial_charges` counts available native values and discrepancies
above the reported absolute tolerance in elementary charge. This
comparison covers mapped atoms only.

`charge_source` reports `preset_molecular_charges`,
`library_charges_and_site_increments` or
`preset_and_library_charges_with_site_increments`. The validated
`n_preset_charge_atoms` and `n_library_charge_atoms` sum to
`n_mapped_atoms`. The [mixture test](../tests/third_party/openff/test_solvated_methanol.py)
reopens the journal and checks these counts. A site contributes
increments to its parents without adding another atom. For sites, check
`virtual_site_exclusion_policy="parents"`, `n_virtual_sites`,
`virtual_site_kind_counts`, `n_particles` and `n_exceptions`. The
ordinary profile reports a null site policy. `atom_map_sha256` covers
only the atom permutation. The same six atoms can give eight or ten
particles. `particle_parameters_sha256` covers the full assignments,
ordered parents and site geometry. The [water tests](../tests/third_party/openff/test_water_sites.py)
check the two digests and reopen a TIP5P operation.

`constraint_policy="retain_all_assigned_terms"` describes the transfer.
Inspect `n_distance_constraints`, `n_constrained_harmonic_bonds` and
`n_constrained_harmonic_angles`. The last two count retained rows with
directly fixed geometry. The particle digest covers the distances in
nm independently of the equilibrium parameters. A malformed assignment
can produce `invalid_assignment`. A fully constrained harmonic angle with
inconsistent triangle lengths produces `invalid_constraints`.

The [reader](forms_and_conversions.md#reading-openff-interchange-collections)
checks mapped chemistry. The caller establishes the identity of equivalent
atoms. Keep the original model and map outside the journal. The operation
does not assign charges or execute an engine. Inspect any downstream
OpenMM build separately.

With output capture enabled a refusal records a bounded `rejection`.
A conflict between a supplied potential charge and the effective
Interchange value records `charge_disagreement` with the zero-based
`interchange_particle_index`. Atomic discrepancies also include
`interchange_atom_index`. The
[journal tests](../tests/third_party/test_openff_interchange.py) reopen
the successful read and check failed maps and triangles with both output policies.
See the [mapped example](../docs/content/user/cookbook/delivering_coordinates.md#mapping-an-openff-potential).

### Reading AMBER parameters

`third_party.parmed.get_particle_parameters` owns a single
`molecular_mechanics` capture. Inspect `outputs["particle_transfer"]`
for the ParmEd version, source, state index, graph digest, mapped atom
and term counts, number of formal charges compared, cap policy, translation
count and digest, omitted fields and particle digest. Only a local file
contributes `file_sha256`. Never infer a live object's source from its
name. The caller's report carries individual translations. Keep full
maps, coordinates and paths out of this output.

The ParmEd transfer and the mapped OpenMM `amber_import` both include
`lennard_jones`. Inspect the representation, type and pair counts, then
`a` and `b` for the largest relative error, the largest fraction of the
allowed error and the latter's one-based AMBER type pair. ParmEd also
counts live atoms whose radius or well depth differs from the stored
type. If an error exceeds the allowance, inspect `outputs["rejection"]`
for the comparison and available source digest. Preserve capture policy.
Never copy the raw tables, forces or provider exceptions into the journal.

Compare `particle_parameters_sha256` with the working particle update
and `chemical_graph_sha256` with the saved state. The saved set's
`parameters_sha256` also covers settings and atom columns. A rejection
can include a bounded reason and unsupported term family when outputs
are enabled. The [journal tests](../tests/third_party/parmed/test_get_particle_parameters.py)
reopen successes and failures. See the [worked example](../docs/content/user/cookbook/delivering_coordinates.md#checking-amber-assignments-before-saving).

### Exporting a ParmEd Structure

`third_party.parmed.build_structure_from_particle_parameters` owns the
`particle_transfer` output for `method="build"`. A supplied table reports
`binding_status="unbound"`. With a saved set require `matched` and compare
`binding_sha256` with the saved record. Both routes expose the selected
state index and graph digest, declared connectivity completeness, the
canonical particle digest and term counts. `atom_to_particle_sha256`
identifies the supplied forward map in native atom order. The atom IDs
use the same ordered string encoding as the saved binding. Output order,
adjustment and 1–4 carrier counts describe the delivered Structure. Keep
the table and map separately to reproduce it.

An unsupported potential reports the term family. A structural export
limitation reports the affected fields. An obsolete saved set retains its
binding digest and the resolver's reason. Inspect `outputs["rejection"]`
only if output capture is enabled. The [export controls](../tests/third_party/parmed/test_build_structure_from_particle_parameters.py)
reopen journals for both capture policies. The [cookbook](../docs/content/user/cookbook/delivering_coordinates.md#inspecting-the-exported-potential)
compares a supplied table with a saved set.

### Recording OpenMM models and queries

The seven mapped AMBER operations live in `molsysmt.third_party.openmm.amber`.
Both public paths share the original `molecular_mechanics` capture profile
and `molsysmt.molecular_mechanics.<operation>` identities. Preserve one
capture boundary per call. The [import tests](../tests/third_party/openmm/test_amber_namespace.py)
also reopen a rejected request through each path and check for duplicate
records.

For mapped AMBER models, `amber_import` records effective profile settings
and model, carrier, topology and map identities. `amber_inheritance`
summarizes checked terms and differences by kind. `amber_partner_derivation`
links the two validated projections to the parent. `amber_polar_model`
links the original and polar System digests. Retain the per-particle data
and files alongside the models. See the [AMBER checks](../tests/molecular_mechanics/test_import_amber_model.py).

For the [periodic AMBER controls](development_plan_0_24_0.md#verifying-the-periodic-amber-model),
`solvation_request` records the structure, seed, requested chloride count
and lengths in nm. `solvated_amber_model` links dry and periodic identities
to the effective PME settings, added particle ranges, translation, charge
and inherited term counts. `solvated_amber_verification` records the status
and reason, with the recomputed evidence on success. Keep the original
report, particle maps, coordinates and topology alongside the journal.
The verification operation checks the initial configuration only.

When the [periodic source checks](development_plan_0_24_0.md#keeping-the-same-prmtop-during-solvation)
reject construction, inspect the builder's `outputs["rejection"]` if
outputs are enabled. This bounded record includes the normalized request
and a reason. For example, `changed_coefficients` retains the comparison
made by the dry reader, whereas `unsupported_tabulated_lj` follows a
successful dry import. Compare `expected_topology_sha256` with the observed
`topology_sha256` on `changed_topology`. An `unavailable_topology` has no
observed digest. Only include the expected digest when a fresh import
established it. A failed operation has no completed periodic model.
The verifier returns a mismatch for these cases and records it in
`solvated_amber_verification`. The native mismatch remains available
even when the session disables output capture.

For the four queries below, request `return_recorda=True` and inspect
`operation.operations[0]["outputs"]` when the `molecular_mechanics`
profile and outputs are enabled. The [query tests](../tests/molecular_mechanics/test_query_recorda.py)
compare the evidence with the live model and reopen each journal.

- `get_model_recipe` records `model_recipe` with the OpenMM version,
  System XML digest, construction provenance, source structure positions,
  control origins, resources and compiled counts. The first eight
  nonbonded settings use nm. Retain the full recipe for all forces,
  requested values and the default box.
- `get_degrees_of_freedom` records `degrees_of_freedom` with the same
  System identity, conversion arguments when constructing a model,
  mobile and virtual particle counts, total and mobile constraints,
  momentum remover presence, definition, correction and count. Both
  static inspections leave the Context state unread. The count assumes
  independent mobile constraints.
- `get_potential_energy` records `potential_energy` with the actual
  platform, position digest, box, global parameters, model scope,
  requested groups and measured kJ/mol. A null group selection reads
  all groups. An empty list selects none. For a constructed subsystem,
  consult the nested conversion for source indices when its profile is
  enabled. In a decomposition, `isolated_copy` indicates regrouping on
  a private System. The values follow the returned dictionary order.
  Keep that dictionary for the labels. Hash the ordered keys as compact
  JSON and the ordered kJ/mol values as little-endian float64. Above
  32 terms only the count and digests remain.
- `get_forces` records `force_axes` and `potential_forces`. Axis digests
  use ordered little-endian int64 indices. The result digest uses the
  C-ordered little-endian float64 array in kJ/(mol nm), after selection
  and any magnitude calculation. Empty axes give a typed empty output
  without a `force_model`. Otherwise that entry describes the complete
  input model. A repeated live structure reads one State. The
  [streaming adapter](../molsysmt/third_party/openmm/_potential_forces.py)
  hashes all submitted positions in nm and the periodic boxes in nm,
  in evaluation order across chunk boundaries. See the [H5MSM tests](../tests/molecular_mechanics/get_forces/test_native_contract.py).

For an [explicit native potential](CORE_SPECIFICATION.md#parameterization-on-demand),
a nonempty energy or force query records `particle_model`. Check
`source`, `binding_status`, `chemical_state_index`, `chemical_graph_sha256`,
`atom_to_particle_sha256`, `particle_parameters_sha256`, term counts,
`non_bonded_method` and `unused_working_parameters`. A detached table
is `unbound`. A checked set adds `parameter_set_index` and `binding_sha256`.
A stale set records the reason and binding status in `rejection` when
outputs are enabled. The [journal controls](../tests/molecular_mechanics/test_particle_evaluation.py)
verify both capture policies.

Compare `energy_pose.coordinates_nm_sha256` with the submitted atom
coordinates for total or nonbonded energy. For a force series,
`force_model.coordinates_nm_sha256` covers submitted atoms across all
requested structures. Compare the evaluated particle geometry with
`potential_energy.coordinates_nm_sha256`,
`non_bonded_model.coordinates_nm_sha256` or
`force_model.evaluated_coordinates_nm_sha256`. These include the
permutation and recomputed sites. The model and measurement remain
in the owning query operation. Keep the original table separately.

Check `virtual_site_policy` under `potential_energy`, `force_model` and
`non_bonded_model`. A private evaluation uses `recompute`. An existing
Context or Simulation uses `as_supplied`. The energy position digest
covers the evaluated State. For streamed forces, `coordinates_nm_sha256`
continues to cover the submitted positions. A model with virtual sites
also records `evaluated_coordinates_nm_sha256` over the complete positions
returned with the forces after recomputing sites. See the
[repeated structure control](../tests/molecular_mechanics/test_virtual_site_evaluation.py).

For total energy and force queries on an existing Context or Simulation,
`system_sha256` identifies the XML exposed by `Context.getSystem()`.
The engine can still be evaluating an earlier force definition.
`parameter_synchronization="unverified"` keeps this distinction explicit.
Retain the synchronized model and its construction history. For instance,
changing a custom force expression after initialization leaves the original
energy in the live Context until the change takes effect there.

For `molecular_mechanics.get_non_bonded_potential_energy`, inspect
`operation.operations[0]["outputs"]` under the `molecular_mechanics`
profile. The [viewer method](../molsysviewer_molsysmt/_molecular_mechanics.py)
forwards the same operation. Both entries below describe one calculation.

- `non_bonded_model` identifies the unmasked System XML, OpenMM version,
  actual platform, standard force, offset counts and number of other forces.
  The positions digest, box in nm and current global parameters come from
  the same State used to initialize the working Context. Only globals
  declared by this force contribute. Keep up to 32 values with names of
  1 to 128 characters, subject to provider redaction. Larger sets retain
  their count, omission status and digest. Encode nonfinite globals as
  strings before hashing.
- `non_bonded_energy.context_source` identifies an existing Context or
  Simulation, a converted input, `particle_parameters` or a
  `saved_parameter_set`. Internal energies have no columns. Crossed
  queries preserve the effective particle rows and columns, including
  repeated and empty sets. Each axis retains up to 32 partitions and
  256 indices in total. Its digest always covers all ordered lists after
  deduplication within each set. Axis and parameter digests use the
  [compact sorted JSON encoding](../molsysmt/_private/mechanical_identity.py).
  The result records shape, nonfinite count and a finite scalar when
  available. Hash the C-ordered little-endian float64 values in kJ/mol
  before applying the display unit policy. A scalar has shape `[]`.

The experimental MolSysMT evaluator records `evaluator="MolSysMT"`,
`platform="CPU"` and `model_source` in `non_bonded_energy`. Read
`particle_model` for the explicit table or saved binding,
`energy_pose` for the atom coordinates and `non_bonded_geometry` for
the evaluated particle coordinates and virtual-site policy. The
coordinate digest covers the complete mapped particle pose. Particle
and atom axes follow the same size limits as the OpenMM route.
`non_bonded_sum.strategy` identifies `internal`, `empty`, `disjoint`,
`membership_groups` or `separate_set_pairs` for a successful native
calculation. Membership groups are internal to the sum. The recorded
particle axes and energy digest describe the original requested matrix.

With an explicit native model, compare `particle_partitions` with
`non_bonded_energy`. The former records resolved atom sets under
`atom_indices` with the same size limits and digests. Its
`all_parents_for_unmapped_sites` policy explains additional particle
indices in the latter. A split parent set records `partial_virtual_site`
in `rejection.reason` with the source, axis argument, zero-based
partition and site particle indices and number of missing parents.
On failure, find the bounded atom axes in `rejection.particle_partitions`.
Only the rejection is published. No particle energies were calculated.
The [reopened journals](../tests/molecular_mechanics/test_particle_evaluation.py)
check both output policies.

Retain the model, current positions, parameters, complete selections,
particle map and energy matrix for replay. Matching System and position
digests alone allow different global parameter values and boxes. The
[live tests](../tests/molecular_mechanics/get_non_bonded_potential_energy/test_get_non_bonded_potential_energy.py)
check one source State read, private and shared journals, filtered calls,
nonfinite results and failed selections. The [export recipe](../docs/content/user/cookbook/permuting_export_order.md)
compares a live measurement with the mapped calculation.

For `molecular_mechanics.get_non_bonded_partition_energies`, the
`partition_energies` output captures the effective settings, coordinate
digest, coverage, totals and digest of the full oriented report.
Prepared models include the System and prepared map digests. Native
calls use `particle_model` for the selected table, state and atom map,
`energy_pose` for the input structure and `particle_partitions` for
the atom sets. The partition result adds bounded `particle_rows` and
`particle_columns`, the site policy and the full particle position
digest when available. Reuse the atom query's size limits and partial
site rejection evidence. The [journal checks](../tests/molecular_mechanics/test_native_partition_energies.py)
reopen both capture policies after H5MSM transport.

With `return_cell_coverage=True`, the receipt
sets `cell_coverage_requested` and the digest also covers the per-cell
counts. Retain energy and count matrices separately. An unsupported
model supplies null totals and a reason.
The partition query records one operation. For prepared inputs it
reads the mapped force directly through the shared adapter. Older journals
can also contain a nested pair query. Request the pair operation explicitly when a protocol
requires an independent record of the whole inventory.

For `molecular_mechanics.get_non_bonded_pair_parameters`, `requested_pairs`
keeps both ordered columns on the immediate prepared axis, subject to the
same size limit. `non_bonded_pairs` records the system XML digest, the
validated atom map digest when available, force settings, status, reason
and counts. The exception counts are null when the operation cannot
evaluate the model. Retain the returned report for the inventories and
the effective terms. Verify `report_sha256` with the UTF-8 bytes of
`json.dumps(report, sort_keys=True, allow_nan=False)`. The [pair controls](../tests/molecular_mechanics/test_non_bonded_pair_parameters.py)
check the prepared axis after reordering, OpenMM Reference differences
for isolated Lennard-Jones terms and incomplete evidence.

For a single-leg conversion inspect
`view.operations[0]["outputs"]["conversion_path"][0]` when the capture
policy includes outputs. Compare `adapter_indices` with
`openmm_inventory.source_atom_indices` on a selected Simulation to MolSys
conversion. A request for `[3, 1, 3]` yields the inventory `[1, 3]`.
The usual size limit applies to both axes. The inventory also records the
retained count and ordering rule.

For an MDTraj HDF5 path or open reader, compare the atom positions under
`adapter_indices` with `mdtraj_inventory.source_atom_indices` on the
conversion leg into MolSys. The latter keeps each stored atom once.
Independent Structures queries can repeat atoms and use their requested
order. The [HDF5 tests](../tests/form/mdtraj_HDF5TrajectoryFile/test_selected_fields.py)
check the recorded axes and the actual values.

The [MDTraj PDB reader](../tests/form/mdtraj_PDBTrajectoryFile/test_axes.py)
uses the same `mdtraj_inventory` evidence when constructing a selected
topology. The [restart control](../tests/form/mdtraj_AmberRestartFile/test_conversion.py)
checks the `mdtraj_restart` facts on the conversion leg. The field
`has_box` reports cell availability. A time labelled
`provider_value_or_implicit_zero` cannot distinguish an absent header
time from a stored zero. Velocities labelled `unavailable_from_reader`
may still be present in the original restart file.

`openmm_snapshot` records the simulation step, the position and velocity
flags of the State and the fields carried by the target. For a State
projected to XYZ or native Structures, `openmm_snapshot_projection.omitted_fields`
lists selected captured fields outside the target. An empty structure
selection has no omitted observations. `openmm_native_inventory` counts
selected groups whose insertion codes were omitted on import.
`openmm_access.ownership` distinguishes a borrowed Context or System from
unrestricted reuse of the same object. The [journal test](../tests/form/openmm_Simulation/test_runtime_exports.py)
checks these facts against the delivered objects and reopened operation.

### Graphics conversions and CCD disagreements

With `return_report=True` or `strict=True` on a graphics route, inspect
`outputs.graphics_preflight` for source, target, outcome, fields and
audited scopes. For a successful MolSys projection to ViewerJSON,
`outputs.conversion_path[-1].graphics_projection` counts the emitted
atoms, bonds and structures. The [reopening test](../tests/form/molsysmt_ViewerJSON/test_graphics_routes.py)
checks that two selected atoms and three requested structures appear
in these counts. On strict refusal, inspect `outputs.rejection.reason`
for `strict_loss` and `fields` for the observed losses.

For `physchem.get_chemical_template` with a canonical CCD descriptor,
check `report["descriptor"]["search_complete"]` before interpreting the
absence of a compatible match. When a completed comparison rejects all
graph matches on atom criteria, the descriptor's `chemistry_conflicts`
also appears under `outputs.chemical_template.chemistry_conflicts`.
`matches_by_field` counts a map once per differing field. At most 32
distinct examples carry the original atom indices and IDs. Check
`witnesses_truncated` separately from search completeness. The
[CCD tests](../tests/physchem/test_ccd_reference_chemistry.py) compare
reopened evidence with the report, including a truncated witness list.

### Declared peptide chemistry

Pass `return_recorda=True` for a separate view or enable the `physchem`
profile. Reopen with `recorda.inspect_operation(view.journal_path, view.operation_id)`
and inspect `operations[0]["outputs"]["peptide_template"]`. Compare
`graph_definition_sha256` with `template_provenance["checksum"]`.
The record identifies the assembly rule, source snapshot and fragment
hashes, both terminal choices, the effective H policy, indexed and stored
H counts, disulfide count, up to two cap links and checks left open.
The full sequence and atom inventory stay out of the journal. The template's
preparation history retains the original declaration. Each subsequent
application has its own history and maps on the receiving system.

The [7LA9 replay](../devtools/scripts/replay_7la9_cap_assignments.py)
checks the two constructor records independently of four context transfers.
The [MolSysViewer add-on control](../tests/molsysviewer_molsysmt/test_physchem_remainder_tools.py)
also checks forwarding from the peptide and CCD factories and aromatic
normalization. All three delegate capture to the native operation.

### Projecting native coordinates

When converting MolSys or Structures to XYZ, inspect
`outputs.conversion_path[-1].coordinate_projection` for the emitted
`n_atoms`, `n_structures`, `length_unit` (nm) and `positions` (stored).
With preflight enabled, `outputs.xyz_preflight.fields` identifies losses
such as a selected alternate location. On refusal inspect
`outputs.rejection.reason` and `fields`. The
[reopening test](../tests/form/molsysmt_Structures/test_xyz_export.py)
distinguishes `strict_loss` from `missing_conversion_inputs` and checks
the counts for repeated structure positions.

### Replaying rigid placement and merging copies

The [executable example](../docs/content/user/cookbook/aligning_components_by_sequence.md)
uses the public CPU route. The native result has `molecular_system` and a
JSON-compatible `report`. With `return_recorda=True` the outer pair contains
that result and the operation view. Preserve the full report when a downstream
decision depends on every pair. The journal respects output capture policy.

For [#733](https://git.uibcdf.org/MolI/molsysmt/issues/733), the sequence route
checks agreement over the complete selected query amino-acid axis through
`assess_sequence_alignment_region` before matching identical groups by unique
atom names. Examine `alignment.stop_reason` when `status` is `rejected`.
Default calls keep their previous sequence policy and exceptions. The
explicit route accepts ordered atom pairs. Both use the actual native CPU
rotation, center and translation and report RMSD on the fitted anchors in nm
before publication rounding. Coordinates in the original reference and
unmoved populations stay fixed. A successful in-place call has no system
in its result. The [replay controls](../tests/structure/align/test_sequence_alignment_contract.py)
check both branches, including non-consecutive and repeated structures.

For [#734](https://git.uibcdf.org/MolI/molsysmt/issues/734), each native input
position owns one projection. Use the source axes from the same topology
projection that feeds the append and the destination rows created by that
append. Never reconstruct origin from names or IDs. Preserve requested atom
order across stable inventory, chemical states and all structural fields.
The [occurrence controls](../tests/basic/merge/test_occurrence_maps.py) check
overlapping IDs, repeated objects, skipped atoms, both label policies,
alternate sites and missing memberships. Reports require native MolSys
inputs with topology and native MolSys output.

For an integration check, read the original [P60174 file](forms_and_conversions.md)
from #735. Extract chains 0 and 1 independently, translate each by
`[1, -0.5, 0.25] nm`, then align it to the same chain in the original with
N, CA, C and O anchors and `selection_move="all"`. The two fits used 984 and
988 pairs. Merging the results recovered the first 3,719 source coordinates
within 3e-15 nm on Linux with Python 3.14. This checks index and transform
replay only. BindingMT owns candidate composition and Praxis owns admission.

## Validation

Exercise the ordinary call and the recorded call through the same public API.
Check a private and a shared session, the native result with both report
flags, the actual parent-child relationship, a filtered capture, and a failed
or unavailable outcome when relevant. Reopen the operation and check the
scientific facts and their axes. A record with only an operation name is
insufficient evidence of the method or outcome.

```bash
python -m pytest --receptor=llm -n0 \
    tests/basic/test_recorda_call_provenance.py \
    tests/build/add_missing_hydrogens/test_openmm_lineage.py \
    tests/build/test_preparation_recorda.py \
    tests/build/test_model_terminal_segment.py \
    tests/form/mmcif_PdbxContainers_DataContainer/test_tpo_connectivity.py
```

## Atomic radii and steric evidence

The `physchem` profile preserves ordinary results in an active session.
For an independent call use `result, view = msm.physchem.get_protor_vdw_radius(molsys, return_report=True, return_recorda=True)`.
With output capture enabled, compare `view.operations[0]["outputs"]["protor_radii"]`
with `result["report"]`. The `protor_axis` and elemental `radius_axis` retain
up to 256 positions in request order. Type-only calls record `protor_typing`
with rule counts. Elemental lookup records `atomic_radius` in nm. On a
native system the ProtOr lookup reports the requested state and the
resolved chemical state index. A topology alone carries no state index.

The digest covers the five columns `atom_indices`, `radii_nm`, `protor_types`,
`typing_provenance` and `radius_sources`. Compute SHA-256 of the UTF-8 bytes
of `json.dumps(columns, sort_keys=True, allow_nan=False)`. The journal
retains the digest, the full counts and up to eight rows. The
`steric_overlaps` and `side_chain_rotamers` summaries keep the same digest
under `radius_assignment` even when a policy excludes nested operations.
The steric report retains the full lookup on the union of effective axes.
An unsupported default in that lookup supplies no measured overlap.
The elemental definition remains the default and needs only one value
per element. See the [journal checks](../tests/physchem/get_atomic_radius/test_protor_report.py).

### Ensemble geometry and observed peptide links

Use `return_recorda=True` on each operation and examine
`operation.operations[0]["outputs"]`. The distance and orientation
reducers share `ensemble` and `axes` with source axis digests, effective
PBC, support, block size and optional weight digest. The stored peptide
graph reports `peptide_links` and selected `endpoints` separately.
Amide observations use `backbone_nh` and `axes`. The complete site map,
per-observation failures, tensors and quantities stay in native results.

### Mapped OpenMM coupling

Use `return_recorda=True` on the builder and setter separately. The
`softcore_system` output records the source and coupled System hashes,
map hash, profile, exclusions, modified pairs, defaults and generated
force indices. `coupling_axes` follows the ordinary bounded index policy.
The live `softcore_coupling` output records both previous and effective
parameters, platform, version and coupled System identity. Retain a
parameter-bearing OpenMM State for restart. The [provider
controls](pending_proposals/openmm_cross_coupling.md) use the Reference
platform and reopen both operation records.
