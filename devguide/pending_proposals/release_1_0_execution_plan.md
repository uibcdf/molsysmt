# MolSysMT 1.0 Execution Plan

**Role:** pending operational plan
**Decision date:** 2026-07-26
**Target:** a clean, Rust-only MolSysMT 1.0 release satisfying Python 3.11–3.14 policy
**Status:** feature scope frozen on 2026-10-05; bounded stabilization and current
exact-candidate qualification remain open. Historical F1–F5 evidence is retained
in the execution ledger; it does not certify the changed current source.

## Purpose

This document is the ordering guide for the remaining work toward 1.0. It does
not replace the detailed bug reports, proposals, or the normative
[`release_gate.md`](../release_gate.md). It links them into one executable
sequence and defines when work may advance to the next segment.

The plan deliberately separates:

- work that blocks an honest 1.0 release;
- expensive work that can continue after 1.0;
- independent investigations that must not destabilize the release candidate.

## Current coordination

Follow the [engineering checkpoint](../release_1_0_status.md#resume-from-here).
The [27 December audit follow-up](../release_1_0_status.md#engineering-priorities-after-the-audit-on-27-december-2026)
tracks conversion fidelity and access on each form independently. The
[consolidation phase](#architectural-simplification-and-consolidation)
is complete. Apply
the [Segment A triage rules](#segment-a--restore-conversion-fidelity-coherence)
to regressions. Keep the scientific scope, documentation review and
installed qualification distinct. The maintainer paused editorial work again on 31 December. Final producer agreement remains paused
under [MolI/molsysmt#49](https://git.uibcdf.org/MolI/molsysmt/issues/49).

## Provider imports and native alternatives on 2 January 2027

1. Trace the first 181L read in an isolated interpreter.
2. Identify the provider import that changes the search order.
3. Preserve import precedence at the CIF, BinaryCIF and CCD boundaries.
4. Compare the two 181L readers and verify chemistry and capture.
5. Check GRO, PDB and HDF5 direct topology exports against the MolSys route.
6. Preserve missing serials and chain IDs without changing literal labels.
7. Profile the first MolSysViewer form lookup and first scientific query.
8. Defer getter preparation and share the three adapter implementations.
9. Verify detector identity, empty and loaded views, discovery and conversion.
10. Repeat the measurements, run the targeted controls and record the limits.

See [CIF import precedence](native_cif_and_binarycif.md#provider-import-precedence),
[reader equivalence](execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#native-bridges-for-mdtraj-readers)
and [MolSysViewer discovery](first_conversion_triggers_full_form_registry_loading.md#molsysviewer-form-discovery-on-2-january-2027).

## Reader conversion integrity on 2 January 2027

The [reader review](execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#mdtraj-reader-projections-on-2-january-2027)
covers the following ten milestones.

1. Check the editable, native extension and the 181L control in isolation.
2. Preserve the GRO reader inventory and provider graph in MolSys.
3. Align the unique atom axis with repeated or empty structure selections.
4. Record the source map, graph scope and strict rejection in Recorda.
5. Compose a GRO reader and its MDTraj topology in either order.
6. Reject incompatible complete inventories before selecting atoms.
7. Report the omitted domains for GRO inventory and geometry projections.
8. Check selected PDB edges, empty selections and the shared cell.
9. Distinguish absent and omitted HDF5 topology on disk and open handles.
10. Check the full rhodopsin inventory, the focused suite and user examples.

## Component labels and selected inventories on 2 January 2027

The [component profile](native_cif_and_binarycif.md#component-labels-on-2-january-2027)
checks group order, incomplete memberships and repeated peptide sequences.
The [reader comparison](execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#selected-reader-conversions-on-2-january-2027)
checks the difference between repeated observations and a unique inventory.
The next access review should verify native alternatives against their direct
routes for the actual target domain. A graph path alone cannot establish that
a topology survives an intermediate conversion.

## Connectivity and provider inventory on 1 January 2027

The [CIF bond profile](native_cif_and_binarycif.md#bond-assembly-and-normalization)
and [MDTraj checks](execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#pdb-and-gro-provider-inventories)
cover ten milestones.

1. Measure bond accumulation, table creation and native normalization separately.
2. Map deposited template endpoints once and retain partial coverage.
3. Store metadata independently for each unordered pair and preserve remapping.
4. Prove canonical order before skipping duplicate checks and sorting.
5. Compare ordered and reversed stereo references, directional roles and conflicts.
6. Check complete inventory digests and reopen the conversion evidence.
7. Reproduce missing group queries on the two resident MDTraj readers.
8. Expose atom and group labels and their selected source memberships.
9. Check PDB chain and bond rows against the provider topology and model axis.
10. Verify inventory snapshots, cursor ownership, read-only behavior and the
    updated field declarations against the user references.

## Inventory and trajectory checks on 1 January 2027

The [CIF comparison](native_cif_and_binarycif.md#name-resolution-in-the-inventory)
and [reader checks](execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#joint-queries-and-embedded-inventory)
cover ten engineering milestones.

1. Profile the installed 4V4Z inventory and identify repeated column discovery.
2. Resolve the preferred atom and group name columns once per projection.
3. Compare full inventory digests on 1L2Y and 4V4Z and exercise missing labels,
   alternate sites, formal charges, insertions and repeated models.
4. Reopen the conversion evidence under a parent call and verify capture policy.
5. Iterate selected atom, group and component rows on a borrowed MDTraj HDF5 reader.
6. Repeat from the path and verify that no reader remains open between blocks.
7. Reject missing and inconsistent embedded topologies when labels are requested.
8. Check bond indices, types and orders through the public iterator and its validators.
9. Read the selected TRR and H5MD vectors, steps and metadata together, including
   repeated positions, missing values and empty axes.
10. Read the GRO coordinate, time and cell series together, checking cursor ownership
    and one coordinate-bearing reader per block.

## Engineering follow-up on 1 January 2027

See the [assembly and legacy H5MSM results](../release_1_0_status.md#engineering-work-on-1-january-2027)
and the [projection and hierarchy results](../release_1_0_status.md#atom-sites-and-resident-hierarchies-on-1-january-2027).
Extend #771 through construction of the deposited operators and verify the
atom maps of copies with different chain scopes. Under #29, check actual
delivery from a path and a borrowed handler before advertising a getter.
Keep dense legacy labels distinct from complete alternate site observations.

Profile 1L2Y and 4V4Z, then compare the [Rust atom-site projection](native_cif_and_binarycif.md#atom-site-projection-on-1-january-2027)
with the Python projection on identical decoded columns. Verify alternate
sites, chemistry and selected axes before considering a provider change.
Continue #29 with [resident hierarchies](execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#resident-hierarchy-on-1-january-2027).
Use a crossing bond to distinguish stable membership from connectivity.

## Engineering milestones on 31 December 2026

Keep the 0.26.0 tag as the editorial baseline. The maintainer requested
technical work before resuming either review. These milestones order
engineering work. They do not automatically add eleven blockers to
the 1.0 release contract.

1. **Chemical integrity**. Validate the 1RX2 folate selection (#826),
   the interpretation of ModelCIF confidence (#755) and the distinction
   between RDKit map numbers and native IDs (#828). Keep per-source
   reports, strict refusals and bounded Recorda evidence.
2. **Outstanding receipts**. Reconcile #74, #80, #746, #781, #782 and
   #823 against their limited acceptance criteria. Keep consumer decisions
   and missing confirmations separate from provider tests.
3. **Spatial selection**. Reproduce #829 with the shared pentalanine
   trajectory. Check the original indices against direct distances, two
   unit policies, exact boundary, periodic cells and repeated calls.
   Leave browser timing to MolSysViewer. Profile #12 and #76 separately.
4. **Access by form**. For #29 run conversion, getters, setters and
   iterators as four independent checks. Distinguish read-only or absent
   axes from unsupported projections and actual defects. Start with the
   four CIF forms and the unadvertised getters. Keep PyTraj on hold.
5. **Native conversion paths**. Compare direct external edges with
   paths through the owning native domains. Measure loss reports, order,
   units, state identity, memory and latency before removing a converter.
   Apply #762 to the mechanics boundary.
6. **Scientific data provenance**. Check historical charge assignments
   under #764 beyond 181L. Preserve uncertainty on the primary sources
   for #61 and #62. Keep measured and inferred attributes separate.
7. **Mapped OpenMM coupling**. For #827 start with independent disjoint
   selections, endpoint forces and energies, unchanged exceptions and
   unchanged source System. Reject unsupported models before mutation.
8. **Trajectory statistics and peptide geometry**. Address #791–#794
   with bounded reductions, explicit peptide graphs, virtual N–H
   directions and second-rank order. Retain maps and undefined values.
9. **Preparation chemistry**. Review stereo and peptide caps (#655)
   against public controls. Keep #723 open until the published Praxis
   revision can repeat the terminal reconstruction with its evidence.
10. **Loop modelling**. Extend the measured range of #689. Compare
    proposals and independent post-release geometry for PATCHR and
    minimization methods. Keep experimental FIRE separate from L-BFGS.
11. **Complete CIF and BinaryCIF rewrite in Rust**. Start alongside
    milestones 1 and 4. Follow the [codec and projection plan](native_cif_and_binarycif.md)
    for #771 and #23. Preserve scientific scope, existing forms and an
    independent reader throughout the transition.

Record progress in the [execution status](../release_1_0_status.md#resume-from-here).
Recheck incoming issues and pull requests between blocks. Reserve the
complete suite for the end of the plan and wait for explicit resumption of #49.

### Third engineering pass on 31 December

The [development results](../release_1_0_status.md#third-engineering-pass)
extend the CIF work under #771 and exercise the resident providers under
#29. Keep the editorial and joint release checkpoints on hold.

1. Prove repeated model inventories equal before reusing an extraction in CIF and BinaryCIF.
2. Write retained biological assembly operations and chain scopes in the four coordinate file forms.
3. Reject ambiguous or incomplete operator references and check transformation order independently.
4. Iterate over selected OpenMM Modeller inventory rows in occurrence order.
5. Capture a repeatable Modeller structure snapshot independent of later edits.
6. Validate coordinate replacements and their provenance for Modeller and PDBFixer.
7. Derive the OpenMM hierarchy on the full source before selecting labels.
8. Align the four providers' field declarations with actual delivery, including missing chain names.
9. Check grouped reads and iterator chunks against single fields and per-occurrence nucleotide counts.
10. Respect explicit bond inference choices on both native targets and record source and retained counts.

### Second engineering pass on 31 December

See the [measured outcomes](../release_1_0_status.md#second-engineering-pass).
Complete these checks before returning to the wider engineering queue.

1. Review #765 and measure discovery, opening and the first scientific call together.
2. Reproduce both original ATLAS datasets, preserving the scope of #830.
3. Extend the #764 charge audit to 187L, following atom maps for every role.
4. Share inventory reads for masked group and chain queries under #12.
5. Read the required inventory fields with the bundled CIF and BinaryCIF codecs (#771).
6. Project the stable inventory and chemical evidence through the shared molecular reader.
7. Support local selection, split models and reports for both native inventory targets.
8. Preserve independent bounded Recorda evidence and test the projection against the provider.
9. Check entity identity on the complete MDTraj and OpenMM inventories under #29.
10. Qualify nucleotide counts, their write refusal and their iterator axes on those forms.

### Ten implementation checkpoints on 31 December

These are the next bounded deliveries within the engineering milestones.
See the [receipts and remaining scope](../release_1_0_status.md#ten-implementation-checkpoints).

1. Reduce repeated label storage in BinaryCIF tables and compare peak RSS.
2. Project selected Structures without intermediate PDBx objects.
3. Write native coordinate fixtures through both Rust codecs and gzip.
4. Exercise direct and public export, strict losses, access and iteration.
5. Reduce ordered distances with bounded centered sums and counts (#791).
6. Recognize observed peptide links and bounded graph distances (#792).
7. Distinguish indexed and virtual amide directions (#793).
8. Measure weighted second-rank order on aligned atom pairs (#794).
9. Allow explicit absolute configurations in peptide templates (#655).
10. Control ordinary OpenMM interactions between mapped selections (#827).

Keep #771 active for the remaining native inventory and codec work.
The independent consumer checks and the release decision have different
owners. The maintainer has kept the editorial and pairing reviews paused.

## Architectural simplification and consolidation

The maintainer admitted this [bounded phase](../release_1_0_scope.md#architectural-simplification-before-editorial-review)
under [MolI/molsysmt#49](https://git.uibcdf.org/MolI/molsysmt/issues/49).
It belongs to the technical preparation for F4. It leaves the historical
Segment A result, A–F weights and exact-candidate gates unchanged. Use
the [ledger](../release_1_0_status.md#resume-from-here) for progress and
[MolI/molsysmt#29](https://git.uibcdf.org/MolI/molsysmt/issues/29) for the
conversion execution work.

### Order of work

| Step | Work | Evidence to retain |
| --- | --- | --- |
| 1. Establish the inventory | Generate the [combined report](../conversion_execution.md#comparing-conversion-and-access-coverage) for all registered forms. Include sources whose outgoing conversions already have assigned cases. | Revision, profile, outstanding directions, read paths, write owners and both iterator axes. Identify unsupported and untested cases separately. |
| 2. Verify a family | Start from a pinned input and independent expected values. Run [four checks per form](../forms_and_conversions.md#four-checks-per-form). Prioritize silent loss, incorrect axes, unintended edits and client blockers. | Named tests for direct and public conversions, single and grouped reads, edit and readback or refusal, inventory and structure traversal. Classify missing providers and unverified claims. |
| 3. Compare implementations | Compare direct conversion with the smallest compatible native composition on the same input. Include the options the caller actually uses. Separate a registered shortcut from a second implementation of the same logic. | Source comparisons, differences, timings, memory and a decision for each route reviewed. Preserve counterexamples. |
| 4. Simplify the owner | Consolidate proven duplicates in one adapter or shared domain operation. Keep format policy in its adapter. Share dispatch and validation where the semantics coincide. | A focused change, paired before/after results, a regression that detects the original failure or ambiguity, and a way to revert the change independently. |
| 5. Stabilize the contract | Recheck affected forms, their callers, dependency loading and the [public API registry](../api_surface.md). Update affected examples and support limits with the change. | Record the remaining exceptions, consumer impact and deferred work before editorial review. |

Run steps 2–5 by family. A newly reported integrity defect takes priority.
Return to the interrupted family and its unfinished checks afterwards.
Cover the whole registry in the inventory. Reuse dated evidence for
unchanged paths with the same inputs and contract. Start new comparisons
with the identifier readers, resident graphics and dictionary edits, and
the MDTraj pose exports. Expand to other families when the four checks
expose a gap in the supported scope or a proposed change affects them.
The remaining graph alternatives form a review queue. Only a proposed
replacement needs a full equivalence and cost comparison.

### Deciding between a direct and a native route

Use the [native ownership rules](../forms_and_conversions.md#choosing-a-native-route).
Try Topology for inventory, Structures for coordinates, ChemicalStates for
assignments with the required context, and MolSys for joined domains.
Preserve separately mapped mechanics and the dedicated H5MSM writer.
The graph enumerates candidate paths. Inspect required inputs, source
selection, writer options and actual dispatch before comparing them.

Compare both results independently with the input. Include repeated
structure indices, nontrivial IDs, units, absent fields, stored zeroes,
chemical state and maps where applicable. Exercise failure before writing,
source isolation, handle lifetime, reported loss and [Recorda](../recorda_provenance.md).
Use the same boundaries for timing, including both native steps. Measure
resident and streamed workloads separately. Follow the [benchmark contract](../performance_and_jit.md#benchmark-evidence)
and measure process memory or provider reads for decisions involving large
inputs. A small warm example cannot establish bounded memory.

| Finding | Decision |
| --- | --- |
| The direct route preserves extra information, avoids another dependency, streams, or has a measured resource advantage. | Keep it and guard the distinguishing property. |
| Two adapters implement the same rule. Callers need both entry points. | Delegate to one implementation and test both entry points. |
| The native composition preserves the promised behavior and costs are acceptable. | Consider removing the duplicate implementation. First verify that public dispatch, preflight, options, errors and discovery still work without it. Keep a thin adapter if needed. |
| A required input, provider, comparison or consumer check is missing. | Retain the current route and record the missing evidence. Apply Segment A triage to any known defect. |

### Responsibility and exit

Keep `basic` responsible for public argument and selection handling,
cross-form orchestration and result assembly. Review format-specific
branches in conversion, grouped reads and staged writes against the
adapter's existing ownership. Compare the read, write and cursor owners
before sharing a helper. A writable snapshot, a live view and a borrowed
file can require different policies. Use existing declarations and
adapter hooks to generate the capability view. Avoid a second hand-edited
registry, speculative intermediate conversions or automatic promotion
of a getter to a setter.

For each family record the source revision, fixture, form and operation,
selected axes, expected behavior, observed outcome, test or receipt,
decision and any outstanding owner. Close this phase in the ledger when
every admitted family has a recorded
decision, implemented changes pass their focused checks, and every remaining
gap has a stated impact and owner. Resolve or explicitly reject advertised
cases with silent loss, corrupt state or wrong axes. Keep diagnostic and
post-1.0 work visible with its reason for deferral. Removing a particular
number of adapters earns no credit. Recheck the issue and PR queues, record
the stable scope and wait for the maintainer to resume the editorial
walkthrough. The final producer agreement and full qualification follow
that review.

## Historical coordination — 2026-11-11

The agreed final pair is **MolSysMT 1.0.0 / MolSysViewer 1.0.0**; exact
replacement sources, builds and artifact identities are not yet frozen.
On 2026-11-11 the maintainer chooses to wait for that final pair, deferring
an intermediate MolSysMT 0.24.0 / MolSysViewer 0.25.0 milestone. Continue the
[admitted polishing review](../release_1_0_scope.md#pre-10-polishing-admission--2026-11-11)
and its [tracked queue](../pre_1_0_robustness_audit_20261106.md#pre-10-polishing-queue--2026-11-11)
while the final pair is prepared. Use the
[current resume entry](../release_1_0_status.md#resume-from-here) and
[completion handoffs](../pre_1_0_completion_handoffs_20261110.md) for the finite
remaining work. The publication pause includes new candidate construction and
qualification campaigns until their scope is agreed. The following dated
checkpoint and its authorization apply to their original artifacts only.

## Historical pre-1.0 checkpoint — 2026-10-06

The maintainer selects **MolSysMT 0.23.0 / MolSysViewer 0.24.0** before deciding
on 1.0.0. Candidate staging is authorized; public publication still requires
final approval after the applicable gates. Use the
[execution ledger's next steps](../release_1_0_status.md#resume-from-here)
for current source identities, artifact evidence and installed-pair qualification.
The feature freeze below remains in force.

## Current scope freeze — 2026-10-05

The maintainer's [accepted scope decision](../release_1_0_scope.md), tracked by
uibcdf/molsysmt#334, takes precedence over earlier extension scheduling in this
plan. Retain the implemented experimental/native/H5MSM profiles and complete its
finite S1–S6 stabilization queue. New methods, chemistry coverage, forms and
performance redesigns remain in owned post-1.0 issues unless explicitly promoted
by a current-profile correctness defect or maintainer decision.

This freezes feature scope, not a release candidate or publication approval.
Existing platform, dependency, scientific and exact-artifact gates are unchanged;
the old source/interpreter campaign still requires current-policy reconciliation.
The scope decision also preserves previously discussed editing, streaming,
metal-specific and longer-water extensions in #335/#336/#337/#338. The execution
ledger remains the only current completion/evidence record.

## Maintainer Decisions

### 1. MolSysMT 1.0 Will Not Maintain Two CPU Kernel Implementations

The long-term runtime is Rust. Numba is a temporary migration oracle, not a
second supported backend.

The previous plan proposed shipping 1.0 with `kernel="auto"` and removing Numba
later. That decision is superseded. The 1.0 target is now:

- the Rust extension is installed with MolSysMT and is the only CPU kernel
  implementation;
- Numba is not a hard, soft, test, documentation, or build dependency;
- the runtime has no `numba` fallback;
- `configure.kernel`, the `kernel=` override, and backend-selection code are
  removed unless they are redesigned as a genuinely backend-independent future
  device contract;
- JIT warmup, cache management, and Numba diagnostics are removed;
- the scientific and property tests, rather than a second implementation,
  become the permanent correctness authority.

There is no deprecation window because MolSysMT has not released a stable 1.x
contract and has no external user base requiring a compatibility transition.
The migration must nevertheless preserve scientific behavior and update every
declared public contract before the 1.0 tag.

### 2. Packaging Is a Precondition for Deletion

Numba must not be deleted first and replaced with an unproven packaging
assumption. Rust-only installation must work before the fallback disappears.

The preferred distribution is one MolSysMT wheel containing a private extension
such as `molsysmt._rust`, rather than a separately versioned public
`msm_rust_kernels` package. A single wheel avoids version skew and presents one
installable product. This preference must be confirmed by an implementation
spike because the repository currently uses setuptools while the pilot crate
uses maturin.

If an embedded extension proves unsuitable, a required, exactly compatible
kernel wheel is the fallback packaging design. It is not acceptable to publish
MolSysMT successfully while leaving users to discover at runtime that its
required kernels are absent.

### 3. Removing Numba Includes the CUDA Surface

Removing the CPU fallback while retaining eleven Numba-CUDA modules would not
remove Numba as a maintenance front.

The generic concepts `use_gpu`, `gpu_mode`, and a future device backend are not
intrinsically tied to Numba and may remain only if they have an executable,
supported implementation. Before the cut:

1. audit the current CUDA and Taichi capability by public operation;
2. remove the Numba-CUDA backend and the `"cuda"` value that denotes it;
3. retain a generic GPU API only if the remaining backend meets declared
   scientific, dependency, failure, and fallback contracts;
4. otherwise remove the unfulfilled GPU surface before 1.0 and reopen GPU
   acceleration later as a focused capability proposal.

Numba must not survive merely to preserve an experimental GPU claim.

## Starting Evidence and Scope

This section preserves the 2026-07-26 baseline that justified the execution
plan. It is historical input, not current repository state. Segments A–E and
F1–F4 are now complete; the live status, current counts, and exact-commit
evidence are maintained only in
[`release_1_0_status.md`](../release_1_0_status.md).

The expensive mathematical port is already substantially complete:

- all 97 recorded CPU Numba kernels have Rust counterparts;
- high-level consumers are wired through the coexistence seam;
- the Rust suite records 175 passes and 3 documented skips;
- forced Rust and forced Numba full-suite runs produced the same 9,489 passes
  and the same 48 unrelated WIP failures at the 2026-07-24 checkpoint;
- parity is exact on many inputs and tolerance-bound where compiler,
  accumulation, or eigensolver behavior necessarily differs;
- the Rust implementation deliberately corrects known behavior in triclinic
  minimum image, broadcast dihedral editing, and principal-axis signs.

The remaining removal surface is still broad:

- 48 Python files currently import Numba;
- 101 `@lazy_njit` sites remain;
- 11 Numba-CUDA modules remain;
- Numba appears in package, development, test, documentation, and conda
  dependencies;
- warmup, diagnostics, configuration, API registry, tests, and active guides
  still describe JIT behavior;
- the crate still lives under `experiments/rust_kernels/`;
- multiplatform production wheel CI is not implemented.

These counts are an audit checkpoint, not a permanent manifest. The cut must
create an executable zero-Numba validator rather than relying on these numbers
remaining current.

## Progress Accounting

Progress must be reported at the end of every segment using the exit gates
below. A green test count alone does not complete a segment whose packaging,
documentation, or installed-product evidence is still missing.

| Segment | Weight | Completion rule |
| --- | ---: | --- |
| A — conversion-fidelity coherence | 25% | all four conversion stages and their audit gate are green |
| B — final Numba oracle | 10% | inventory, parity artifact, and deliberate divergences are complete |
| C — Rust packaging | 20% | every declared wheel and source artifact installs and passes |
| D — Rust-only cut | 20% | zero-Numba validator and API cleanup are green |
| E — scientific and ecosystem validation | 15% | full scientific, suite, wheel, and consumer gates are green |
| F — lifecycle and release candidate | 10% | sum of the six independently gated F stages below |

Segments A–E retain binary segment-level credit because their internal stages
share one final integration gate. Segment F is different: its lifecycle stages
produce independent, durable release artifacts, so its 10% is partitioned:

| F stage | Weight | Completion rule |
| --- | ---: | --- |
| F1 — course structure | 1% | numbering, toctrees, semantic labels, manifest, and validator are green |
| F2 — notebook execution | 2% | the complete applicable course scope passes from clean kernels |
| F3 — support tiers and guide lifecycle | 1% | public functions are classified and completed proposals are archived |
| F4 — documentation lifecycle | 2% | affected documentation, demos, API reference, and course narrative are reconciled |
| F5 — exact-commit release gates | 3% | fast, full, wheel, and documentation gates pass on the candidate commit |
| F6 — release candidate and tag | 1% | the verified candidate is approved and tagged |

The weighted total is the sum of completed A–E segment exit gates plus completed
F stage exit gates. F is worth at most 10% and is never counted again when the
segment closes. Partial work inside any individual stage earns no credit. Update
the table or a dated checkpoint after every stage, including evidence links and
the exact commit tested.

These weights measure closure of the **remaining 1.0 plan**, not total historical
MolSysMT development. The completed Rust port and earlier consolidation are
prerequisite evidence and must not be misreported as zero progress on the
library itself.

Every segment report must contain:

- segment and local stage status;
- evidence and exact commands;
- failures or accepted omissions;
- files or contracts changed;
- regressions and downstream impact;
- completed weighted total;
- the next approved action.

The living state and evidence log are maintained in
[`release_1_0_status.md`](../release_1_0_status.md). Update that ledger rather
than inserting transient status throughout this plan.

## Critical Path to 1.0

### Segment A — Restore Conversion-Fidelity Coherence

**Status:** completed. The text below preserves the decision boundary and exit
criteria that governed the work.

Segment A is **not** a requirement to make every registered conversion
exhaustive before any other 1.0 work can continue. Conversion routes must be
triaged by contract and impact:

1. **Systemic blockers:** audit machinery, scope semantics, strict-mode
   correctness, selection/structure alignment, and silent corruption. These
   block Segment A.
2. **Advertised Tier 1 routes:** fix the contractual direction, explicitly
   reject unsupported input, or narrow the advertised contract. Silent loss is
   not acceptable, but full native fidelity is not required when the target
   model cannot represent it.
3. **Accepted non-exhaustive debt:** known losses with executable reporting,
   stable baseline classification, and no regression. These do not block 1.0.
4. **Tier 2/3 or low-priority edges:** defer explicitly unless they expose a
   shared correctness defect. They must not consume the critical path merely
   because the conversion graph contains them.

The gate is therefore **contract coverage plus zero new unclassified debt**, not
“all conversion edges are lossless.” A route that cannot be supported honestly
before 1.0 may be narrowed or removed from the advertised Tier 1 surface.

Follow
[`conversion_fidelity_wip_contract_gaps.md`](../archive/resolved_bugs/conversion_fidelity_wip_contract_gaps.md)
in its declared order:

1. establish the audit-scope contract;
2. implement exhaustive native-dictionary auditing and strict loss handling;
3. resolve the independent schema and adapter defects;
4. resolve PDB fidelity as its own workstream.

**Exit gate:**

- the fidelity audit imports and executes;
- the formerly failing WIP modules are tracked and green;
- no systemic or advertised Tier 1 correctness failure remains;
- tracked conversion contracts remain green;
- the WIP can be partitioned into reviewable commits;
- normal pytest remains the result authority.

This segment is first because deleting a compute backend while unrelated tests
are red makes it harder to distinguish migration regressions from pre-existing
conversion failures.

### Segment B — Freeze Numba as the Temporary Oracle

Once Segment A is green:

1. forbid new Numba kernels and new direct Numba consumers;
2. produce a generated inventory of Numba imports, JIT sites, CUDA modules,
   configuration, public API, diagnostics, dependencies, docs, and tests;
3. map every CPU kernel to:
   - its Rust implementation;
   - its high-level consumers;
   - parity tests;
   - independent scientific or property evidence;
4. record every deliberate numerical divergence and its tolerance;
5. run the final two-backend comparison and preserve the result as a dated
   migration artifact.

Numba may be corrected during this segment only when necessary to make the
oracle scientifically valid. It must not receive new features or performance
work.

**Exit gate:**

- no CPU consumer lacks a Rust route;
- no Numba-only CPU capability remains;
- every deliberate divergence has independent justification;
- the final parity artifact is reproducible;
- the inventory is complete enough to detect residual Numba after deletion.

### Segment C — Productize Rust Packaging

This segment must finish before runtime deletion.

1. Move production Rust source out of `experiments/` to its accepted permanent
   location.
2. Spike and select one packaging design:
   - preferred: mixed Python/Rust MolSysMT wheel with private
     `molsysmt._rust`;
   - fallback: required version-locked private kernel distribution.
3. Build `cp311-abi3` wheels for:
   - Linux x86_64 and aarch64;
   - macOS arm64;
   - Windows x86_64 as an experimental, non-blocking artifact.
   Linux and macOS are the supported 1.0 release platforms. A Windows wheel is
   useful portability evidence, but it does not become a supported platform
   until a functional matrix comparable to Linux and macOS exists.
4. Test each artifact in a clean environment rather than the development
   worktree.
5. Exercise Python 3.11–3.14 and the supported NumPy range.
6. Define the source-distribution policy explicitly. An sdist that requires a
   Rust compiler is acceptable only when documented and when supported binary
   wheels cover the release platforms.
7. Add wheel-build and installed-wheel smoke tests to CI.
8. Preserve all current Python-package behavior during the build-backend
   change:
   - versioning derived from Git tags;
   - native MolSysViewer integration without the retired MolSysMT addon
     (uibcdf/molsysmt#354); original older artifact metadata remains historical evidence;
   - bundled `molsysmt.data` resources and `py.typed`;
   - lazy public imports and form discovery;
   - hard/soft dependency declarations.
9. Build with the committed `Cargo.lock` and a pinned Rust toolchain. Run
    formatting, Clippy, Rust unit tests, and dependency, security, and license
    audits in CI.
10. Select and test explicit binary compatibility floors, including the Linux
    manylinux/glibc target, macOS deployment target, the experimental Windows
    runtime, and a portable CPU instruction baseline. Do not build
    developer-machine-specific instructions into release wheels.

### Rust–Python Boundary Contract

Before the extension becomes mandatory, every exported binding family must
define and test:

- accepted NumPy dtype, dimensionality, shape, and contiguous/non-contiguous
  layouts;
- whether inputs are borrowed, copied, or made contiguous;
- output dtype, ownership, mutability, and shape;
- behavior for empty arrays, missing optional arrays, non-finite values, and
  invalid indices;
- preservation of the configured single/double precision contract;
- typed Python exceptions for invalid input or internal failure;
- containment of Rust panics so no panic unwinds across the Python boundary;
- GIL-release behavior for expensive kernels and safety of borrowed arrays
  while the GIL is released;
- Rayon thread-pool behavior under `num_threads`, xdist, BLAS, and nested
  MolSysSuite callers, including oversubscription tests;
- deterministic behavior where the public scientific contract requires it.

Public wrappers remain responsible for units, digestion, selection alignment,
and user diagnostics. Rust bindings receive prepared unit-free arrays and must
not create a second public validation vocabulary.

**Installed-wheel smoke contract:**

- `import molsysmt` succeeds;
- `convert`, `get`, `select`, representative PBC operations, distances, RMSD,
  PCA, SASA, and topology component discovery execute;
- no repository checkout, local `target/`, or development installation is
  visible;
- the extension is private and version-compatible with the Python package;
- a missing or unloadable required extension fails at import or installation
  with an actionable error, never by silently selecting another algorithm.
- wheel contents include the required package data, typing marker, metadata,
  and entry points;
- execution does not depend on an in-tree shared library, `LD_LIBRARY_PATH`, or
  a developer Rust installation.

**Exit gate:** every target platform produces and installs a passing artifact.

Conda publication is a separate delivery lane. It must reproduce the same
Rust-only runtime before the Conda package is published, but sibling-package
availability on the `uibcdf` channel does not block scientific consolidation,
wheel validation, the 1.0 source/tag decision, or manuscript work.

### Segment D — Perform the Rust-Only Runtime Cut

Make the cut as a reviewable series, not one opaque deletion.

#### D1. Remove CPU Dispatch Ambiguity

- make high-level consumers call the Rust implementation directly;
- remove the `auto`/`rust`/`numba` resolution seam and fallback imports;
- remove `configure.kernel` and the uniform `kernel=` override;
- preserve `parallel_mode`, `num_threads`, and workload thresholds only when
  they have backend-independent Rust semantics and tests;
- remove Numba-only global runtime state.

#### D2. Delete the CPU Numba Implementation

- delete CPU JIT kernel modules or reduce mixed modules to genuinely reusable
  Python preparation code;
- delete `_private/jit.py` and `make_numba_signature.py`;
- remove `lazy_njit`, compilation registries, cache handling, and JIT warning
  machinery;
- retire parity tests only after their final artifact is recorded;
- retain and strengthen independent property, analytical, curated-system, and
  external-oracle tests.

#### D3. Resolve the GPU Boundary

- remove the Numba-CUDA modules and availability checks;
- remove `"cuda"` from active configuration and digestion;
- retain Taichi or another backend only if its public scope passes the same
  scientific and failure-contract gate;
- otherwise narrow or remove the GPU API for 1.0 and preserve the desired
  future design in a post-1.0 proposal.
- update every affected public signature, docstring, API classification,
  User Guide page, Cookbook recipe, course module, and GPU-specific test in the
  same lifecycle-complete change.

#### D4. Remove Runtime and Packaging Residue

- remove Numba, Numba-CUDA, and direct `llvmlite` requirements from
  `pyproject.toml`, conda recipes, development, test, docs, and production
  environments;
- remove `warmup(numba=...)`, `warmup_numba()`, Numba cache controls, and
  Numba-specific diagnostics;
- retain or redesign `warmup()` only for backend-independent lazy module loading
  if that behavior remains useful and contract-tested;
- update the public API stability registry before 1.0;
- remove active documentation and course instructions that prescribe JIT
  warmup;
- keep historical Numba measurements only in clearly archived records.

**Zero-Numba gate:**

- an executable validator finds no active Numba imports, decorators,
  configuration values, diagnostics, dependencies, or release documentation;
- the validator also rejects direct active `llvmlite` and Numba-CUDA coupling;
- allowed occurrences are restricted to archive history and the dated
  migration record;
- a clean environment without Numba installs and passes the Rust-only tests;
- no public operation has a hidden fallback to a removed implementation.

### Segment E — Rust-Only Scientific and Ecosystem Validation

Run validation after deletion, not only before it:

1. Rust unit and property tests;
2. focused scientific-truth suites for every kernel family;
3. the complete MolSysMT suite through pytest-receptor, with normal pytest as
   authority;
4. the release fast gates;
5. installed-wheel tests on the complete Python and platform matrix, with
   sibling dependencies preinstalled from controlled sources when the Conda
   channel is not yet current;
6. smoke workflows in direct MolSysSuite consumers, applying release gates in
   proportion to consumer maturity:
   - MolSysViewer is a foundational MolSysSuite component and its direct
     MolSysMT integration smoke is blocking;
   - earlier-stage consumers such as TopoMT and PharmacophoreMT are diagnostic
     probes. Their workflows must be executed and incompatibilities classified,
     but consumer-local adaptation debt does not block MolSysMT 1.0;
7. cold-start, steady-state, memory, and thread-count benchmarks;
8. explicit verification that there is no JIT warmup or cache creation.
9. Rust `fmt`, Clippy, unit, dependency, and panic/error-boundary gates.
10. oversubscription checks under serial execution, xdist, and representative
    nested MolSysSuite workloads.

Numerical expectations must be updated only when supported by independent
scientific evidence. The former Numba result is not sufficient evidence by
itself after the oracle is retired.

**Exit gate:** the Rust-only runtime is scientifically green, wheel-green, and
usable by the foundational MolSysSuite consumer. Earlier-stage direct
consumers have been probed and any incompatibility is assigned to the owning
project rather than silently transferred to MolSysMT.

### Segment F — Complete the Remaining 1.0 Lifecycle Work

After the conversion and Rust-only blockers are green:

1. resolve the Four Paths numbering defect and add its structural validator;
2. execute the Common Core and every course notebook affected by current API or
   behavior changes;
3. clarify function support-tier policy without creating a competing registry;
4. archive completed proposals and move durable rules into normative guides;
5. complete [architectural consolidation](#architectural-simplification-and-consolidation)
   and rebuild demos and documentation affected by conversion or runtime changes;
6. run the exact release procedure in [`release_gate.md`](../release_gate.md);
7. tag only the clean commit that passed the full Python 3.11–3.14 matrix and
   installed-wheel tests.

## Candidate pre-1.0 API decision: interaction detection

[`uibcdf/molsysmt#250`](https://github.com/uibcdf/molsysmt/issues/250) and
[its local proposal](organize_interaction_detection_by_family_before_1_0.md)
record the accepted namespace migration. The 1.0 slice includes
`molsysmt.interactions` with family modules for the existing hydrogen-bond
methods and disulfide **candidate** detection, while
`molsysmt.build.get_disulfide_bonds` remains available as a build-oriented
entry point. Distance-only contacts remain in `structure`; recorded covalent
bonds belong to `ChemicalStates`, with `Topology.bonds` retained as a
compatibility facade.

The public `Interactions` result contract (#251), native `MolSys` ownership,
H5MSM 0.5 persistence, and MolSysViewer integration (#114) are required
before the 1.0 candidate freeze. Implementation is tracked by #252. These
changes require scientific, documentation, course, consumer, API-registry, and
exact-commit release recertification. The operational status belongs in
[`release_1_0_status.md`](../release_1_0_status.md). Additional interaction
families were separately approved and are implemented within their bounded
experimental profiles. The [family proposal](organize_interaction_detection_by_family_before_1_0.md)
records all nine implemented families and their method limits; the frozen scope
retains them. Specific metal rules and water paths beyond two waters remain
post-1.0 extensions under #337/#338. Integrations with TopoMT, PharmacophoreMT
and DockingMT may follow after 1.0.

The integration gate includes four concrete checks: a `MolSys` with named
interaction results survives copy and valid selections without losing source
index meaning; edits remap or explicitly invalidate affected observations;
the next versioned H5MSM schema round-trips the same data and rejects
unsupported interaction layers without silent loss; and MolSysViewer can
query a single structure, nonconsecutive structures, and atom selections against
both native and H5MSM-loaded results. Large-trajectory reading and writing
must use bounded memory. H5MSM 0.5 is the accepted pre-1.0 format target:
topology, chemical states, structures, and interactions are optional sibling
layers. The numeric 0.4.1 extension candidate is withdrawn. Native
chemical-state ownership has been implemented separately under
`uibcdf/molsysmt#254`: `MolSys.chemical_states` owns the native domain and
`Topology.bonds` remains a compatibility facade. File layout alone is not
evidence of native ownership; both contracts have their own guards.

The minimal pre-1.0 `MolecularMechanics` object is experimental. H5MSM 0.5
does not store it; nonempty mechanics data must fail conversion rather than
be silently discarded. Mechanics persistence is deferred to a separately
designed H5MSM 0.6 after MolSysMT 1.0, as tracked by
[its proposal](../archive/resolved_proposals/h5msm_0_6_molecular_mechanics_persistence.md)
(`uibcdf/molsysmt#256`). That codec is outside the 1.0 release gate.

The prerequisite provider handoff to `uibcdf/molsysviewer#114` has been met:
the runnable result contract and H5MSM-loaded examples enabled the client's
`view.interactions` work. Concrete feedback on both the result and H5MSM routes
must remain resolved before stabilizing `Interactions` or freezing the MolSysMT
1.0 candidate. The [design proposal](../archive/resolved_proposals/design_a_sparse_public_interactions_result_and_serialization_contract.md)
defines the review packet and acceptance evidence.

The first provider handoff is complete at commit `0d1a2bf0a`: MolSysViewer
reports five focused tests passing against the synthetic native/H5MSM fixtures
and accepts the experimental Python result contract for starting
`view.interactions`. This satisfies the handoff prerequisite, not the Viewer
integration or stabilization gate. A real canvas test with parallel
observations, periodic images, frame changes, selection, scene rebuild, and
export is still required. The client will first load named analyses in memory;
public file-backed query requirements will be decided from combined coordinate
and interaction measurements.

The 2026-10-01 local consumer checkpoint supersedes the early pending-Python
integration statement: real Viewer geometry, queries and complete/analysis-only
H5MSM plus MSV session round trips passed against clean provider `e21f03d99`.
Original bibliography and producer versions also survive the client workflow
without crediting readers as new calculations. The
[implementation record](../archive/resolved_proposals/implement_experimental_sparse_interactions_results_and_queries.md#consumer-and-attribution-checkpoint--2026-10-01)
identifies source checkouts, workload limits and remaining exact-candidate gates.
It is not a new browser/GPU certification. Optional Ackredit attribution does
not make the provider a hard runtime dependency or add whole-library attribution
as a 1.0 gate.

## Work That Must Not Block 1.0

The following remain valid post-1.0 work unless they reveal a correctness
defect:

- new native PDB, XTC, DCD, or other third-party-independent parsers;
- Arrow or optional-column memory experiments;
- reactive chemical states and additional interaction families or datasets
  beyond the accepted 1.0 boundary;
- fused Rust multi-observable passes and speculative GPU redesign;
- broad Tier 2 and Tier 3 adapter expansion;
- H5MSM 0.6 persistence for `MolecularMechanics`, after its native parameter
  model and index associations are defined;
- further kernel micro-optimization after release thresholds are met;
- paper extensions that do not alter the released scientific contract.

The coordinated publication of sibling dependencies and MolSysMT on the
`uibcdf` Conda channel is an independent delivery track. It may run during
manuscript writing or review. It blocks only the claim that the Conda package
is available and validated; it does not block the library, source release,
scientific validation, or article.

These items may proceed in separate branches or with independent collaborators,
but they must not be merged into the release candidate without satisfying the
same review and test gates.

## Commit and Integration Discipline

The current dirty tree is not a release artifact. Each segment must be landed in
coherent commits whose subject identifies the contract being closed.

Recommended commit boundaries:

1. conversion scope contract;
2. native dictionary exhaustive audit;
3. each independent schema or adapter repair;
4. PDB fidelity causes in focused groups;
5. permanent Rust crate layout and packaging;
6. each CPU consumer family cut;
7. Numba CPU deletion;
8. GPU boundary decision and deletion;
9. dependencies, warmup, diagnostics, API registry, and documentation cleanup;
10. release lifecycle and gate updates.

Do not mix unrelated dirty files merely to reduce the working-tree count. A
temporary compatibility seam may exist between commits on a feature branch, but
every commit merged to the release branch should have an interpretable test
result.

## Required Design Checkpoints

Implementation must pause for an explicit concept and plan review before:

- changing the root build backend or choosing a separate required Rust wheel;
- fixing the permanent crate/module location and public/private naming;
- deciding whether any GPU API survives the Numba-CUDA removal;
- removing or changing public warmup, kernel, GPU, parallel, or precision
  arguments;
- accepting a numerical divergence or changing a scientific tolerance;
- narrowing a platform, architecture, Python, NumPy, or installation contract.

These reviews are decisions, not invitations to reopen the Rust-only direction.
Their purpose is to choose the safest implementation of that direction.

## Stop Conditions

Stop the cut and investigate before continuing if:

- an installed Rust wheel cannot reproduce a result that passes in the
  development worktree;
- a target platform cannot build or import the required extension;
- scientific truth fails outside an explicitly justified tolerance;
- Rust-only execution loses a Numba-only public capability that was intended
  for 1.0;
- a direct MolSysSuite consumer requires undocumented internal Numba symbols;
- pytest-receptor and normal pytest disagree on verdict, counts, or exit code.

Rollback means reverting the current focused migration commit while preserving
the final parity evidence. It does not mean restoring a permanent runtime
backend switch.

## Definition of Done

MolSysMT is ready for the 1.0 release candidate only when:

- the [consolidation decisions](#responsibility-and-exit) and remaining
  limitations are recorded against the supported contracts;
- conversion fidelity is coherent and the release audit executes;
- the Rust extension ships and installs on every declared platform;
- Numba is absent from the active runtime, dependencies, build, tests,
  diagnostics, public API, and current documentation;
- the Rust–Python array, error, GIL, and threading boundary is executable and
  documented;
- the wheel preserves versioning, entry points, data resources, typing metadata,
  and lazy discovery;
- CPU and any retained device capabilities have independent scientific
  evidence;
- the full suite and release gates pass on the exact committed candidate;
- applicable User Guide, Cookbook, API, demo, and Four Paths material is
  accurate and verified;
- the working tree is clean and no release blocker remains open.
