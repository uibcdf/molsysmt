# Scientific model census

Operational reference for MolSysMT developers. Review date **2026-12-15**.
Use this inventory to find who handles an operation, which evidence exists in
MolI and why a particular integration is active, under study or deferred.
It covers structure prediction, conformational ensembles, molecular design
and inference about supplied proteins. It confers no API, deployment,
license or membership approval.

## Find a tool or an owner

| Question | Start here |
| --- | --- |
| Where can I find an existing structure, predict a fold or a complex, complete coordinates, predict contacts or obtain an ensemble? | [Structures, contacts and ensembles](structure.md) |
| Who can propose a new molecular identity or evaluate a proposed one? | [Design and specialised assessment](design.md) |
| Who can infer a supplied protein's function or properties and interpret variant scores? | [Protein language models, predictions and variants](protein.md) |
| What would justify ProteinMT if all design work were removed? | [Two predictions for 1S3P](protein.md#two-predictions-for-one-protein) and [the ProteinGym metadata check](protein.md#one-sequence-under-several-measurements) |
| Which implementations, environments, data transfers and result formats matter? | [Execution and evidence](execution.md) |
| How do AtomWorks, Foundry and Chaperone compare with MolI? | [Architecture review, controls and dependency audit](architecture_review.md) |
| Should prediction results have a shared component? | [Three ownership options and the TcTIM comparison](architecture_review.md#does-prediction-output-need-its-own-component) |
| How could a common prediction API coexist with specialised Boltz and AlphaFold modules? | [Proposed ModelMT scope, two uses of one prediction and first checks](architecture_review.md#structural-prediction-and-assessment) |
| What science could a model assessment component own? | [Proposed responsibilities and first acceptance cases](architecture_review.md#scientific-role-for-model-assessment) and [sensitivity to the experimental reference](structure.md#tctim-reference-sensitivity) |
| Can we reopen a scientific result in another process and verify the original atoms and source? | [Reproducible 1VII comparison across four components](continuity.md) |
| Can MolI carry a result through to a reproducible project decision? | [Platform review and remaining gaps](platform_review.md) |
| How would ProteinMT, ProteinDesignMT and DesignMT divide the work? | [Names and scope under discussion](ownership.md#three-ways-to-organise-design) |
| How much of the protein-design problem does PeptideMT already cover? | [Ownership decision and controlled composition test](ownership.md#what-the-composition-test-changes) |
| Do existing components cover the task? When would another repository help? | [Ownership review and repository inventory](ownership.md) |

For a single protein of known sequence, the first comparison is the
[Boltz-2 proposal](../development_plan_0_24_0.md#full-chain-structure-prediction-proposal)
and the [ESMFold family](structure.md#esmfold2-and-esmfold21).
For a precomputed prediction, start with [retrieval](structure.md#retrieval-and-completion).
For a conformational distribution, start with
[LandscapeMT](structure.md#bioemu-and-bioemu2).
A measured gap-filling result, a retrieved database model and a new fold
have different evidence even when all three end up in a MolSys.

## Follow-up from the architecture review

| Finding or decision | Owner and evidence |
| --- | --- |
| The 1VII comparison reopens across processes. Fresh requests can still carry inconsistent atom indices. | [Praxis #26](https://git.uibcdf.org/MolI/praxis/issues/26) contains the minimal reproducer. [MolI #7](https://git.uibcdf.org/MolI/MolI/issues/7#issuecomment-15463) covers the distinction between a stored result and its interpretation. |
| The generated graph agrees with the registry, while the member manifests differ. | [MolSysSuite #141](https://git.uibcdf.org/MolI/MolSysSuite/issues/141) tracks reconciliation and a suggested recurring check. |
| The core scientific sample runs with MolSysViewer imports blocked. Clean installation and interactive compatibility remain separate questions. | [MolSysSuite #142](https://git.uibcdf.org/MolI/MolSysSuite/issues/142) requests an evaluation of the existing cycle. Both packages remain required. |
| Candidate origins survive assessment composition. Molecular correspondence needs independent checks. | [PeptideMT #8](https://git.uibcdf.org/MolI/peptidemt/issues/8#issuecomment-15467) and [MolI #16](https://git.uibcdf.org/MolI/MolI/issues/16#issuecomment-15469) carry the scope comparison. |

## Where to look for evidence in MolI

- **Already exercised.** [MolSysMT and Sabueso](structure.md#retrieval-and-completion)
  illustrate database retrieval and local completion. [PeptideMT and ViableMT](design.md#examples-already-present-in-moli)
  illustrate optional generation, redesign and assessment. The
  [PeptideMT replay](ownership.md#what-peptidemt-can-already-represent)
  isolates the effect of a provider-specific input rule.
- **Under discussion.** Compare [Mol-1](structure.md#mol-1) with
  [Boltz-2](structure.md#boltz-2) on saved structure and confidence records.
  Evaluate [Caliby](design.md#caliby-solublecaliby-and-caliby-packer) separately
  for packing and sequence proposals. [RFD4-Proteina and BoltzGen](design.md#rfd4-proteina-and-boltzgen)
  test the limits of current design ownership.
- **Implementation choice.** [colabfold-cuda](execution.md#colabfold-cuda)
  merits a separate comparison for each supported operation. Check
  [local feasibility](execution.md#local-feasibility) before selecting a route.

## Reading the entries

The unit of review is a **scientific operation with a particular provider
and access route**. A single model can occur in several roles. The named
destination is a recommendation unless a component contract or implementation
is cited. Dates and source revisions are shared through the
[repository review](ownership.md#scope-and-evidence). Upstream links to
moving branches represent material consulted on the review date.

| Evidence in this census | What a reader can conclude |
| --- | --- |
| Implemented | An identifiable code path exists in the named component. Look for the symbol and its actual boundaries. |
| Benchmarked | The linked component record documents a measured exercise within its stated environment and scope. |
| Local observation | An unpublished working tree or a particular installation was inspected. Keep it separate from published source. |
| Proposed | A linked issue or plan describes the operation. Check the owning tracker for disposition. |
| Reviewed | Provider documentation or code was examined. Integration and qualification in MolI remain unconfirmed for that use. |

A recommendation to defer is this review's judgement. Missing evidence stays
unknown. A repository hit for a method name, a successful import, a vendor
benchmark and a saved file each answer different questions. For MolSysMT
implementation and validation claims, consult the
[API registry](../api_stability_registry.md) and the
[scientific evidence matrix](../scientific_evidence_matrix.md).

## Updating an entry

Keep each assessment in its subject page. Edit that entry when evidence changes.
Add another row for a different scientific use or implementation when the
applicability or verdict changes. Give each entry a searchable upstream name and
link. Use this format for new records.

| Provider and version | Scientific input and output | MolI component, route and evidence | Why use or defer it, and what would change the decision |
| --- | --- | --- | --- |
| Name, variant and source | Fixed facts, predicted quantities and axes | Owner or proposed destination, public symbol or issue, revision and date | Benefit, specific limit and decisive check |

For a newly exercised route, link its dated receipt, test or immutable revision.
Record the exact implementation, data, weights, runtime, access conditions and
outcome described in the [evidence checklist](execution.md#evidence-to-keep).
Keep negative results and superseded decisions traceable. Record reassessment
dates if they differ from the census date. Use the [reporting protocol](../reporting_protocol.md)
for actual work items and the owning component for its scientific decisions.
This inventory links to those records. The issue trackers retain the work queues.

The two Tamarind articles motivated this review. The [agent overview](https://www.tamarind.bio/blog/introducing-the-tamarind-protein-design-agent)
describes a hosted workflow. The [implementation comparison](https://www.tamarind.bio/blog/speed-optimized-structure-prediction-and-design-models-available-on-tamarind-bio)
reports provider timings. Their scope differs from the individual projects'
source releases and from execution in MolI.
