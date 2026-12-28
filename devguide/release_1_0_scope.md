# Frozen MolSysMT 1.0 Scope

**Role:** normative release-scope decision
**Accepted:** 2026-10-05 by the maintainer
**Tracking:** uibcdf/molsysmt#334

The maintainer froze the 1.0 feature scope at source
`d609187ae17af089ef976116252e5a64b6331210` with the bounded stabilization
queue below. The [execution ledger](release_1_0_status.md) records completion
and evidence. The [exact-candidate release gate](release_gate.md) defines
the conditions for tagging a qualified release.

For the order of work after 0.25.0, follow the [current engineering
priorities](release_1_0_status.md#resume-from-here). The dated milestones
below record earlier decisions.

## Architectural simplification before editorial review

On 27 December 2026 the maintainer admitted a bounded
[consolidation phase](pending_proposals/release_1_0_execution_plan.md#architectural-simplification-and-consolidation).
Review existing conversions, reads, writes and iterators together. Simplify
duplicate implementations where comparison supports it and retain the
specialized paths needed for fidelity, performance or resource ownership.
The scope includes the developer tools and regressions needed to make
those decisions. Public compatibility, native domain ownership and
scientific tolerances remain in force. New feature families, changes to
the support floor and release operations keep their existing review rules.

## Development target — 2026-12-02

The maintainer selected **MolSysMT 0.24.0** as the next development
milestone and deferred the coordinated 1.0 review. The
[0.24.0 development plan](development_plan_0_24_0.md) supersedes the
November decision to defer that intermediate MolSysMT version. A
MolSysViewer version can be selected in its own release process.

## Coordinated target — 2026-11-11

The agreed release target at that checkpoint was **MolSysMT 1.0.0 /
MolSysViewer 1.0.0**. The owners had yet to agree on the producer commits,
builds and artifact identities. The maintainer deferred the proposed
intermediate MolSysMT 0.24.0 / MolSysViewer 0.25.0 pair and directed the
work toward the pre-1.0 polishing review below. The
[execution ledger](release_1_0_status.md#resume-from-here) retains the
preparation and publication decisions for 1.0.

## Documentation-review handoff objective — 2026-11-12

The maintainer selects a finite destination: deliver a technically qualified
MolSysMT 1.0.0 / MolSysViewer 1.0.0 pair with only his editorial/scientific
documentation review outstanding. The [handoff plan](technical_handoff_for_1_0_documentation_review.md)
defines the work order, evidence criteria and review-to-publication sequence.
It does not claim that this destination has already been reached.

This narrows the discretionary polishing admission below. Correctness,
data integrity, materially misleading documentation and existing release/client
obligations remain in scope. New optional capabilities, redesigns and efficiency
improvements default to post-1.0 unless the maintainer explicitly admits them
or evidence makes them necessary to fix an admitted blocker. #728 is retained
as a nonblocking proposal, with implementation deferred by this cutoff.
Continue issue intake without requiring every open issue to close.

The final-pair agreement, exact-candidate gates and documented uncertainty
boundaries remain required. Candidate/hosted/publication pauses are unchanged.
Changes following the maintainer's review require final-reference qualification
under the existing release gate; documentation edits are not an exception.

## Pre-1.0 polishing admission — 2026-11-11

The 12 November handoff cutoff above now limits discretionary additions under
this earlier admission. The maintainer explicitly requests incorporating
worthwhile polishing and corrections, and attending issues that merit resolution
before 1.0. This
supplements the stabilization queue: review code, scientific meaning, data
integrity, public contracts, documentation and usable workflows as work
advances. An existing post-1.0 label does not exempt a finding from review.

Prioritize incorrect results, silent losses, unsafe resource use, misleading
scientific claims and failed supported workflows. Also admit bounded
improvements to clarity, examples, diagnostics and maintainability when their
benefit justifies the change and they can be verified before release. Preserve
experimental limits and attribution; a useful polish opportunity does not by
itself establish a new scientific validation claim. Larger changes still need
an explicit scope and impact review before implementation.

The [polishing queue](pre_1_0_robustness_audit_20261106.md#pre-10-polishing-queue--2026-11-11)
records each admitted item, its owner, evidence, next action and closure
condition. Review incoming issues and PRs at meaningful phase checkpoints and
record a reason and revisit condition for deferred work. The original
scorecard's weights and acceptance criteria remain unchanged: additional fixes
are visible work, not automatic milestone credit. Final source, installed-pair,
platform and publication requirements retain their own evidence and authority.

## Historical pre-1.0 checkpoint — 2026-10-06

On 2026-10-06 the maintainer selects **MolSysMT 0.23.0 / MolSysViewer 0.24.0**
as the next pre-1.0 version checkpoint. Prepare and qualify their packages
before deciding whether the evidence supports 1.0.0. The feature freeze and
stabilization admission rule below remain in effect; this checkpoint does not
reopen feature development or declare experimental contracts stable.

The maintainer has separately authorized candidate construction and upload to
staging. This authorization does not authorize a public tag, GitHub Release or
main-label promotion. Preserve source/artifact receipts with their original
versions, producers and digests, and execute the applicable exact-candidate
gates. Publication requires separate final approval. The
[execution ledger](release_1_0_status.md#resume-from-here) owns the selected
source identities, staged-file evidence and remaining qualification work;
historical package receipts do not qualify a different candidate.

## Admission rule

Admit a change before 1.0 when it fixes incorrect results, lost information,
inconsistent public contracts, an installability/policy defect, or a failed
workflow within the accepted scope. Documentation and tests for those changes
are part of the fix. A missing capability is not automatically a defect in a
method that explicitly excludes it.

New methods, chemistry coverage, forms, storage capabilities and performance
redesigns require an explicit maintainer scope change. Otherwise preserve them
in an owned post-1.0 issue. A measured performance defect that prevents an
accepted workflow may be promoted with evidence; an opportunity to be faster
alone does not expand the release queue. Public experimental APIs remain
experimental unless a separately justified stability decision changes the registry.

## Mechanical persistence and stable-format admission — 2026-11-08

The maintainer promotes bounded mechanical persistence to pre-1.0 under #256
and selects H5MSM 1.0 as the first stable-format target alongside MolSysMT 1.0.
This supersedes the earlier post-1.0 mechanical-persistence schedule. Format
and library versions continue to evolve independently; a later library major
does not automatically require another format major.

Development source now reads and writes 1.0, and public writers default to it.
The admitted domain covers implemented typed mechanical parameters, assignment
reports and declared associations, including conservative unknown-report
transport and refusal of unsupported scientific use. It does not certify
stored assignments, expand force-field physics or stabilize the entire
MolecularMechanics API. Explicit 0.5 remains mechanics-free; explicit 0.6 is
experimental. The [format contract](h5msm_format.md) and
[#256 implementation/acceptance record](archive/resolved_proposals/h5msm_0_6_molecular_mechanics_persistence.md#revised-implementation-plan--2026-11-08)
own exact schema and limits. Independent default-specific MolSysViewer source
receiving is accepted on 2026-11-11 under #256. BindingMT's original-packet
default-save/migration receiving and the first-stable source/wire decision are
accepted on 2026-11-15. Exact candidate and installed-pair qualification remain
pending under #334/#524. This admission does not authorize a package, tag,
promotion or publication.

## Group-name scheme admission — 2026-11-04

After the source study and explicit pros/cons discussion for #549, the maintainer
accepts scheme-aware interpretation with original-label preservation, explicit
source context, group-aligned Topology declarations and H5MSM/native-dictionary
persistence. The group-level public one-letter helper becomes the canonical
entry point. Supported scheme identifiers, differences, defaults and coverage
must be documented. The
[owning phase plan](archive/resolved_bugs/reconcile_legacy_amino_acid_name_mappings_with_native_protonation_labels.md#implementation-sequence-and-exit-evidence)
records the accepted scope and completed D0–D7 source receiving. Installed,
platform and exact-candidate qualification remain under #334.

This admits the bounded naming-contract correction before 1.0. It does not admit
general atom/group renaming, new chemical-state selection, new protonation or
geometry methods, online dictionary enrichment, or an unreviewed complete CCD
implementation. Physical encoding/schema revisions and all ordinary scientific,
documentation and release gates still need review and execution. The design
acceptance is not implemented runtime behavior or publication authorization.

## Chemical-domain separation planning admission — 2026-10-28

The maintainer explicitly accepts completing the separation of ChemicalStates
from Topology before 1.0 and requests a detailed written plan before runtime
work begins. [The #255 execution plan](archive/resolved_proposals/retire_topology_bonds_after_1_0_in_favor_of_chemicalstates.md)
records the accepted scope, phase dependencies and exit criteria. Implementation
had not started at admission. Its final 2026-11-02 source closeout now records
the complete isolated-branch cutover, local/eight-cell qualification and client
handoffs. Current contracts live in CORE_SPECIFICATION.md and
chemical_states_migration.md. The maintainer subsequently authorizes main
integration; installed-candidate/release qualification remains separate and no
existing artifact is relabeled. This replaces
the earlier post-1.0 scheduling for #255.

Scope includes removal of Topology's public/private chemical facades, explicit
ChemicalStates ownership of bonds/components, domain-aware native/basic/form
queries and lifecycle, the nine existing graph tools' canonical chemical_states
namespace, faithful conversion/persistence and coordinated client migration.
Chains, their labels/memberships and sequence/hierarchy operations remain in
Topology/topology. Existing scientific criteria and coverage stay bounded;
#447/#375/#323 expansions and mechanics persistence are not admitted by this plan.

Published source/package evidence remains historical to its exact producer.
The new candidate requires later #254/#334 recertification; no existing tag,
artifact, release identity, platform claim or publication authorization changes.

## Explicit atom-permutation admission — 2026-10-24

The maintainer selects completion of #223 followed by #369. Admit the bounded
experimental full-bijection atom operation, its native-domain remappers,
provenance/index reports and complete validation/documentation lifecycle.
Keep all non-atom axes fixed and extraction semantics unchanged. Unsupported
extensions and oversized resident output reject explicitly. This changes the
previous post-1.0 scheduling for #369 only; publication and installed-candidate
qualification retain their separate authorization and exact-source requirements.

## Included behavior

### Bounded API composition admission — 2026-10-20

The maintainer explicitly selects #390, #348, #188 and #120, in that order,
during the continued publication pause. Scope covers explicit template atom
stereo handoff, state-aware selected covalent connectivity, programmatic
capability reports and lightweight native representations. Reuse existing
chemical-state resolution, registries and summary data; preserve defaults and
strict chemical admission. #128, #121 and #113 require a separate pause and
design study before implementation. No release artifact or publication
authorization changes.

### Native query admission — 2026-10-21

After the prior #128 design study, the maintainer authorizes the common native
get/info pattern with basic-tool arguments and outputs. Scope covers resident
MolSys, Topology, Structures, ChemicalStates, Interactions and MolSysBuilder,
shared validated execution, current explicit-index query optimization and
preservation of specialized methods. Existing MolSys positional arguments stay
in place; new options are keyword-only. Related builder boundary and nullable
selected-count defects are tracked as #391/#392. The
[native contract](native_queries.md) records the delivered boundary and fallback.
The maintainer's subsequent continuation admits the bounded dictionary study
and direct stored-atom reads in TopologyDict/MolSysDict, preserving conversion
for inferred/defaulted fields and hierarchy. Broader dictionary reconstruction,
encoded payloads, mechanics and file-access redesign remain separate study
scope. #121/#113 retain their prior-study requirement.
This admission does not select replacement artifacts or authorize publication.

### Scoped summary admission — 2026-10-20

During the continued publication pause, the maintainer authorizes bounded
improvements. The selected uibcdf/molsysmt#206 extends basic/native info with
optional keyword-only masks, using the existing selection owner and element
axes. Original positional calls and output modes are preserved. The related
uibcdf/molsysmt#389 repairs incorrect set intersections with duplicate indices;
it does not introduce another selection engine. These changes receive local
source qualification and documentation, without replacing frozen artifacts or
authorizing publication. The execution ledger owns their evidence and the
remaining exact-candidate obligations.

### Bounded geometry admission — 2026-10-10

The maintainer explicitly admits `structure.get_vectors` under
uibcdf/molsysmt#375 after reviewing its name, distance-like endpoint/center and
structure-pair semantics, and Rust execution requirement. Admission covers the
experimental general geometry tool and its documented composition with existing
fixed-state donor-H recognition. It does not admit an acceptor lone-pair model,
environmental hydrogen refinement, GPU execution or another detector. Frozen
installed candidates retain their original identity; this source addition needs
later qualification under uibcdf/molsysmt#334 before inclusion in a new candidate.

The maintainer subsequently admitted `interactions.hbonds.get_hbond_site_directions` in
the same discussion. This bounded experimental source addition covers observed
indexed donor-H directions and ideal carbonyl, pyridine-like N and nitrile N
hypotheses, with explicit unsupported/undefined outcomes. It composes existing
chemical and geometric owners; broader lone-pair models, environmental
refinement and another detector remain outside the exception. See the
[normative site-direction contract](hbond_site_directions.md). This admission
does not change frozen artifacts or authorize publication.

### Existing scope

- The existing form-agnostic public API, supported form tiers, strict-loss and
  accepted-debt contracts remain authoritative. No universal conversion coverage
  claim or new optional backend is added.
- `MolSys` retains independent topology, chemical-state, structure and named
  interaction domains, including supported partial combinations. `ChemicalStates`
  owns chemical assignments and bonds. The maintainer-approved #255 plan now
  completes the pre-1.0 removal of Topology chemical facades and component
  ownership. The #255 source cutover is complete and integrated into main:
  Topology has no chemical facade. New installed candidates still require their
  own qualification; historical artifact receipts do not certify this source.
- Public writers emit H5MSM 1.0. Preserve supported domain associations, named
  analyses, original producers, quantity records and preparation history. Read
  legacy 0.3/0.4 with the documented warning and migration route, as well as
  modular 0.5 and experimental 0.6. Structures-only
  files must load as partial `MolSys` and support explicit index extraction.
  Unsupported compositions must fail before silently losing information.
- The implemented sparse `Interactions` contract includes roles and compound
  participants, parallel observations, occurrence indices, explicit evaluated
  coverage/search scope, atom/structure queries, source maps, units, evidence,
  periodic images, execution provenance and typed persistence. Preserve invalidation
  on supported coordinate/chemistry edits, compatible structure replacement,
  bounded resident export and explicit compaction. This is not a general mutable
  observation editor or direct detector-to-file stream.
- Keep the nine implemented interaction families and their documented methods
  within their current experimental profiles, including exact one- and two-water
  paths and broad metal-distance candidates. New families, metal-specific physics,
  longer water networks and scientific superiority claims are outside this release.
- Preserve the implemented experimental SDF/PDBQT and chemical-preparation tools
  within their explicit profiles: declared maps/templates, fixed chemical states,
  readiness/coverage, optional RDKit H placement, named charge/type models and
  bounded native covalent inference. Unknown bond orders, unresolved H names,
  ambiguous geometry and unsupported encodings must remain visible. There is no
  promise to prepare every ligand/receptor or reproduce every OpenMM edge.
- Preserve optional lazy Ackredit attribution in the interaction pilot, original
  bibliography and producer versions. Portable-provider migration and whole-library
  instrumentation remain #292/#27; provider absence must not lose completed science.
- `MolecularMechanics` remains minimal and experimental. Supported stored data
  survives H5MSM 1.0 and explicit experimental 0.6; explicit 0.5 refuses stored
  mechanics. Persistence does not certify parameterization or an effective
  simulation recipe.

The symbol stability registry and owning normative documents define exact
signatures and semantics. This scope decision does not redefine their methods.

## Finite stabilization queue

These six packages identify decisions and evidence still needed, not six proven
runtime failures. Complete each package against a named source before selecting
the final release candidate.

| Package | Owning issues | Exit condition |
| --- | --- | --- |
| S1. Triage old reported defects | #25, #30, #112 | Reproduce or inspect the original naming, GRO/MDTraj topology and empty-alternate claims against current source. Classify each as fixed with an addressable guard, an accepted convention/limitation with justification, or a reproduced defect requiring repair. An old title alone is neither proof nor dismissal. |
| S2. Close the existing native/result contracts | #250, #251, #252, #254 | Reconcile acceptance criteria against current code and guards for independent domains, remap/invalidation, typed results and supported H5MSM round trips. Obtain explicit MolSysViewer feedback on the updated result, coordinate images, selections and saved-session workflow under uibcdf/molsysviewer#114. No new interaction family or arbitrary editor is required. |
| S3. Qualify the current experimental preparation/form profiles | #334, with evidence from #214, #215, #304 and resolved preparation work | Test/review the already implemented public paths, original atom/structure axes, units, state/history persistence and conservative exclusions. Repair correctness defects in that scope. Broad parser chemistry, H aliases, terminal/disulfide inference and new preparation engines remain their post-1.0 extensions. |
| S4. Reconcile public claims and documentation | #186, #192, #199 | Verify actual README/landing-page claims, experimental labels, suite positioning and affected exported views. Close obsolete reports with existing evidence or correct the current affected surfaces. User Guide, Cookbook, course, doctests and the required documentation build must reflect included behavior; a global warning-clean rewrite is not required. |
| S5. Reconcile dependencies, Python and policy | #237, #244, #245, #286 | Audit public dependency floors and source/install routes, finish required Python 3.11–3.14 workflow/admission obligations, and record support-library/developer-tool reviews or permissible bounded exceptions. Review current coverage evidence and its accepted badge absence; do not run a separate full suite solely for the badge. Old pre-1.0 exceptions do not authorize 1.0 omissions. |
| S6. Qualify and approve exact artifacts | #334; release gate and Viewer-owned gates | Choose exact provider/Viewer candidates, execute every required scientific/full-suite, source, wheel, Conda/installed-pair and documentation gate, retain artifact identities/digests and resolve failures. Publication requires separate final approval. Complete public-artifact and Zenodo verification afterwards. |

MolSysMT requires the agreed MolSysViewer provider integration. The Viewer team
owns canvas, browser/Qt and session presentation; MolSysMT owns scientific and
persistence fidelity. TopoMT, DockingMT and PharmacophoreMT integrations remain
valuable follow-up evidence without becoming additional 1.0 integration gates.
Existing tests or consumer feedback may expose a provider correctness defect;
such a defect is triaged under the admission rule regardless of who found it.

S1 and S4 are review work, not authorization to close issues without evidence.
S5 includes reconciling the old 3.13 scientific routes with the accepted 3.14
policy under #237. A partial full matrix or a historical installed pair does
not, alone, establish that updated requirement. No heavy matrix is
executed by this scope decision.

## Preserved post-1.0 work

Milestones classify the **remaining work of an issue**, not whether code already
implemented under that issue ships in 1.0. For example, #304 stays open for
broader chemistry while its bounded engine/policy contract remains included.
Do not close an issue merely to clear a milestone or move an unresolved
current-profile correctness defect into an extension backlog.

The 2026-10-05 read-only board snapshot contained 75 open issues. Four additional
extension issues now preserve previously discussed work independently of the
1.0 result contract. Together with #334, this classification covers that snapshot
and the five new issues. Future reports use the same admission rule.

| Deferred theme | Owning issues | Preserved boundary / next question |
| --- | --- | --- |
| General APIs, forms and older request reconciliation | #1, #9, #12, #22, #28, #47, #95, #106, #113, #114, #119, #121, #123, #124, #134, #135, #173, #206, #242, #243 | Evaluate remaining additive APIs/format coverage and reconcile already delivered portions before implementing anything. Existing output/CI/copy capabilities are not declared missing merely because their old issue is open. |
| Performance and backend experiments | #7, #8, #110, #122, #125, #128, #130, #132, #151, #154, #155, #205 | Profile relevant workloads before choosing graph/dataframe/search, unit-boundary, compilation or packaging changes. Preserve scientifically correct current behavior. |
| Chemical preparation, states and docking correspondence | #177, #219, #220, #223, #225, #226, #229, #230, #249, #304, #308, #310, #323, #327 | Keep environment-dependent pKa, conformer/state enumeration, mapped lossy exports/poses, additional native PDB chemistry, native ligand H, symmetry correspondence and constrained repair/refinement as separately qualified extensions. #304 retains H-name/terminal/group/disulfide/declaration/performance work and the original-input disagreements. |
| Broader adapter/form qualification | #181, #214, #215 | Preserve the delivered experimental profiles; defer exhaustive conversion-edge coverage and new unsupported PDBQT/SDF encodings or wider chemistry. |
| Accepted delivery/documentation debt | #139, #144 | Maintain truthful supported tiers, existing ratchets and documentation integrity. Broader lower-tier remediation and global Sphinx cleanup remain visible; newly broken included workflows are not accepted debt. |
| Attribution expansion | #27, #292 | Keep the pilot intact; review portable provider compatibility/publication and wider instrumentation separately. |
| Scientific interaction extensions and comparison | #262, #271, #337, #338 | Extend formal-charge motifs, compare cation-pi definitions, study metal-specific coordination and assess longer water paths. No automatic implementation or improved-accuracy claim. |
| Manuscript/evidence presentation expansion | #190, #191 | Define manuscript claims and extend the experimental claimed-evidence view before the relevant publication. Current software claims must already be truthful under S4. |
| Individual interaction editing | #335 | Add/remove individual observations and optionally prune unused definitions with explicit occurrence/relation-handle semantics, immutable snapshots and bounded costs. Structure replacement/invalidation/compaction are already implemented. |
| Streaming and resumable H5MSM | #336 | Direct detector-to-file accumulation, append with topology/named analyses, transactional visibility and crash recovery. Existing numeric-window export and narrowly supported topology-free append remain available. |

The original deferred #256 mechanical-persistence entry is superseded by the
explicit pre-1.0 admission above, not resolved by deferral. Its remaining format
acceptance stays in the pre-1.0 work order. The #255 native/functional separation
likewise follows its explicit admission and delivered source cutover.

At the scope-freeze checkpoint, the public board uses `1.0.0` for S1/S2/S4/S5 owner issues and #334, and
`Post-1.0` for the extension/debt issues above. The associated proposal/bug
documents retain their actual lifecycle status; deferral is not resolution.
Subsequent triage may move an extension-only remainder to `Post-1.0` or close
a verified defect. The execution ledger records those decisions; the original
snapshot is not a requirement to keep completed reviews in the release queue.

## Stop and publication decisions

1. Stop adding capabilities now; complete S1–S5 and repair admitted defects.
2. Once the supported contracts and client feedback agree, freeze exact candidate
   sources and artifact plans for S6. There is no new calendar deadline or
   unsupported progress percentage in this decision.
3. A gate failure returns only its affected scope to stabilization. A feature
   request goes to the backlog unless the maintainer explicitly changes scope.
4. A source scope freeze is distinct from candidate qualification, publication
   approval, artifact availability and archival sign-off.

The older 99% number in the execution ledger belongs to the completed historical
weighted campaign. It must not be used as an estimate of how much current
stabilization or recertification remains after the subsequent API changes.
