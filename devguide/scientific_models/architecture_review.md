# What the Rosetta Commons tools tell us about MolI

Operational review for the [scientific model census](README.md), 2026-12-15.
This is a way to assess a provider and locate the evidence needed for a
decision. [MolI #16](https://git.uibcdf.org/MolI/MolI/issues/16) and
[Praxis #4](https://git.uibcdf.org/MolI/praxis/issues/4) frame the questions.
The [ownership review](ownership.md) covers the wider inventory.

**Finding.** MolI already separates the molecular object, a scientific
operation, a reusable method, a recorded execution and an investigation.
The clearest gap is checking the relationships between those objects
when a provider changes, drops or duplicates part of its input. A second
open question concerns who validates a newly proposed protein identity.
A choice of model distribution or job runner settles neither question.

## Read the three projects together

The comparison uses the linked source revisions. The arrows describe
dependencies and data exchange. They do not prescribe an execution order.

```text
Chaperone    workflow steps, jobs, tables and execution history
    |  \
    |   +--- optional Foundry tools, including container routes
    |                       |
    v                       v
AtomWorks    structure I/O and model-specific data preparation
```

A scientist can use a Foundry tool independently of Chaperone. Chaperone
also integrates other providers. On the MolI side the corresponding
relationships would look like this, using the
[platform responsibilities](https://git.uibcdf.org/MolI/MolI/src/commit/9217ea61859e09933fef5cfecada3c5c9fe6904d/devguide/governance/component_responsibilities.md).

| Question | Where to look in MolI | Evidence to request |
| --- | --- | --- |
| What did the source assert? | Sabueso | Source version, external identifiers, retrieved bytes and unresolved discrepancies. |
| What molecule reached the method? | MolSysMT, with a provider-specific input view | Chemical state, copies, original axes, coordinates, units and the mapping or reason for each loss. |
| What did the method return? | The scientific owner in MolSysSuite | A typed result, applicability limits, complete candidate accounting and checks specific to the operation. |
| Why this method and implementation? | Praxis when a protocol is involved | Versioned protocol, selected implementation, prerequisites, parameters and any reason to abstain. Direct use of the scientific API remains possible. |
| Which work actually ran? | Provider and optional runner, with Recorda and Ackredit | Attempts, native receipts, parent calls, artifacts and resources actually used. Preserve the distinction between observed and unreported steps. |
| What did we learn or decide? | Nextia's intended discovery role | Alternatives considered, contrary results, interpretation and decision. [Nextia](https://git.uibcdf.org/MolI/nextia/src/commit/27acab5c44390babaf454ffa4c51d382e675c7d4/README.md) describes an initial design. No complete campaign engine was demonstrated here. |

Moli can assist across the platform. MolSys-AI specialises in the suite.
The same records should be intelligible to a scientist without either agent.

### AtomWorks

[AtomWorks](https://rosettacommons.github.io/atomworks/latest/) builds on
Biotite. Its I/O layer reads and prepares molecular data. Its ML layer turns
those data into model inputs. The [transform implementation](https://github.com/RosettaCommons/atomworks/blob/a958cc9fdf89137deefce5ca74b7846074e8c3a4/src/atomworks/ml/transforms/base.py)
can check prerequisite transforms, ordering and incompatible predecessors.
That is useful when a numerically valid tensor could represent the wrong
molecular object.

The [configuration](https://github.com/RosettaCommons/atomworks/blob/a958cc9fdf89137deefce5ca74b7846074e8c3a4/src/atomworks/io/config.py) and
[processing path](https://github.com/RosettaCommons/atomworks/blob/a958cc9fdf89137deefce5ca74b7846074e8c3a4/src/atomworks/io/_pipeline.py) at `a958cc9f`
illustrate the risk. Defaults include water removal and atom completion.
There is a minimal preset. A branch supplies unit occupancy when the
annotation is absent. The configuration explicitly rejects preserving
standard annotations through certain index-changing transformations.
These are meaningful input policies. An inferred value of one and an
experimental occupancy of one can have identical bytes.

**Implication for MolSysMT.** Keep the original observation and its
availability distinct from any effective provider value. A reusable
converter is justified when the representation itself can round-trip with
documented losses. When a specific model needs a filtered, padded or
reordered view, preserve the correspondence and effective settings with
that operation. Reuse the native hub for structural conversion where it
passes the same tests. Preserve features with no native equivalent as
linked provider data. This analysis establishes no AtomWorks adapter.

### Foundry

The [Foundry 1.0.0 source](https://github.com/RosettaCommons/foundry/blob/a8d461d230a1707e2f50ed11dd61817d2afb0f53/README.md#L120-L133) at `a8d461d2`
makes an important distinction. One distribution ships multiple tools.
Each owns a local `_core` and checkpoint registry. The shared Python
namespace was retired, while a [common checkpoint command](https://github.com/RosettaCommons/foundry/blob/a8d461d230a1707e2f50ed11dd61817d2afb0f53/src/foundry_cli/download_checkpoints.py)
and AtomWorks remain. The model-local
[RF3](https://github.com/RosettaCommons/foundry/blob/a8d461d230a1707e2f50ed11dd61817d2afb0f53/models/rf3/src/rf3/_core/inference_engines/base.py) and
[RFD3](https://github.com/RosettaCommons/foundry/blob/a8d461d230a1707e2f50ed11dd61817d2afb0f53/models/rfd3/src/rfd3/_core/inference_engines/base.py) engines
also show the maintenance cost of very similar infrastructure in two places.

The outputs give a more useful boundary than the packaging. [RF3Output](https://github.com/RosettaCommons/foundry/blob/a8d461d230a1707e2f50ed11dd61817d2afb0f53/models/rf3/src/rf3/inference_engines/rf3.py#L104-L115)
pairs a structure with prediction confidence and sample identifiers.
[RFD3Output](https://github.com/RosettaCommons/foundry/blob/a8d461d230a1707e2f50ed11dd61817d2afb0f53/models/rfd3/src/rfd3/engine.py#L116-L122)
carries structure, design metadata and optional intermediate arrays. A
shared atom representation alone establishes neither a fixed input identity
nor the meaning of a confidence value.

**Implication for the suite.** Keep dependencies optional and testable per
operation. Record the actual code, model asset digest and effective settings.
A registry entry or an installed package is insufficient to establish which
weights were used. Extract a shared implementation only after independent
consumers encounter the same maintenance problem. Model training, dataset
curation and accelerator management have no demonstrated requirement for
a new MolSysSuite member in this review.

### Chaperone

At `86f7aca6`, [lazy block discovery](https://github.com/RosettaCommons/chaperone/blob/86f7aca63db6102a16fba673fd0f35922d77296a/src/blocks/__init__.py),
[configuration](https://github.com/RosettaCommons/chaperone/blob/86f7aca63db6102a16fba673fd0f35922d77296a/src/chaperone/block_config/base.py),
[resource settings](https://github.com/RosettaCommons/chaperone/blob/86f7aca63db6102a16fba673fd0f35922d77296a/src/chaperone/orchestration/job_args.py) and
[Foundry containers](https://github.com/RosettaCommons/chaperone/blob/86f7aca63db6102a16fba673fd0f35922d77296a/src/blocks/networks/foundry/container.py)
are separable. The [data schema](https://github.com/RosettaCommons/chaperone/blob/86f7aca63db6102a16fba673fd0f35922d77296a/src/chaperone/data/schema.py)
includes design and parent IDs, sequence and structure references and metrics.
The [data handler](https://github.com/RosettaCommons/chaperone/blob/86f7aca63db6102a16fba673fd0f35922d77296a/src/chaperone/data/handler.py) tracks producing
steps, while the [manifest](https://github.com/RosettaCommons/chaperone/blob/86f7aca63db6102a16fba673fd0f35922d77296a/src/chaperone/manifest.py) records
completed steps and their table paths. A candidate parent, an upstream
step and the caller of a recorded operation answer different questions.

The [execution engine](https://github.com/RosettaCommons/chaperone/blob/86f7aca63db6102a16fba673fd0f35922d77296a/src/chaperone/engine/base.py#L664-L713)
uses block configuration, input content and, where applicable, chunk layout
for cache identity. One [invalidation path](https://github.com/RosettaCommons/chaperone/blob/86f7aca63db6102a16fba673fd0f35922d77296a/src/chaperone/manifest.py#L146-L170)
considers all later entries downstream by order. In a branched investigation,
changing one branch can therefore invalidate independent cached work on
that path. A cached result can also outlive the study's acceptance criteria.

**Implication for Praxis.** A method may delegate a complete job or consume
an archived result. Preserve the external step IDs and the limits of its
telemetry. Keep one authority for retries at each level. A failed job, a
valid output that fails a scientific check and a later decision to reject
a candidate must remain distinguishable. Reassessing a saved result should
leave the original observation intact. See the independent
[PeptideMT review](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/devguide/protein_peptide_design_engines.md).

## Exercise the boundary on saved records

These are paper cases for comparing architectures. They describe expected
checks, without claiming an implemented provider API. Hold the structural
file constant and change the scientific question.

| Saved case | Meaning and owner | A control that should change the outcome |
| --- | --- | --- |
| Two predicted structures for supplied sequence S | One supplied identity, two samples. MolSysMT [#755](https://git.uibcdf.org/MolI/molsysmt/issues/755) provides an experimental archive reader. | Reorder the sample table. Resolve by recorded identity and output index. A mismatch at a mapped position requires a discrepancy, even with high confidence. |
| A proposal T derived from S with two alternative structures | One proposed child and two samples. PeptideMT owns the peptide case. General protein ownership is open. | Reuse the first file with a different parent or change a protected position. A fresh checksum can still describe an invalid proposal. Check parent, actual differences and constraints independently. |
| Add a supplied partner to the second case | An association hypothesis about the declared copies. BindingMT can assess that hypothesis without taking ownership of the proposed sequence. | Exchange two labelled copies with identical sequence. Verify their occurrence maps. Keep a proposed pose separate from an independent assessment. |
| Reinterpret the two structures as a population | LandscapeMT would need evidence for sampling, weights and any time interpretation. | Duplicating a saved proposal must not become evidence of increased population. Candidate rank alone supplies no population measure. |
| Substitute an implementation or change a review criterion | Praxis can compare methods and retain the original assessment. Recorda can link the actual attempts. | Changing weights under the same path must remain visible. Changing only a review criterion can justify reanalysis of preserved outputs without rerunning the provider. |

The smallest useful common record identifies the request, actual
implementation and assets, inputs, effective configuration, attempt outcome
and references to returned artifacts. Each owner still needs its own result.
For example, a sequence discrepancy can invalidate a fixed-sequence
prediction yet describe the intended change in a proposal. Both files
may parse correctly.

### Where the architecture could fail as it grows

Imagine two methods both return T. One succeeded on its second attempt.
A later review uses two structures of T, then changes its acceptance rule.
Assume the chemistry also agrees. There is one proposed molecular identity,
two routes to it, three attempts and two review decisions. Deduplicating the
structure bytes is reasonable. Deduplicating the scientific records by
sequence, filename or job ID would erase part of the investigation.

For that case, check four relationships separately.

- **Molecular correspondence.** Can the consumer map each occurrence to
  the right atoms, groups and structural sample after a reorder?
- **Candidate ancestry.** Can both proposals retain their own parents,
  methods and assumptions even when the proposed identities agree?
- **Execution history.** Can the reviewer distinguish a retry, a reused
  output and two independent calls? Does each referenced artifact still
  resolve to the recorded content?
- **Scientific interpretation.** Can the original decision be reconstructed
  after the second review, including any negative or incomplete evidence?

This is where MolI needs an end-to-end check. A task scheduler can explain
which job followed another. Only the scientific owners can check the first
two relationships. Preserving the fourth across an investigation is the
specific value of Nextia. These checks also apply when all methods are
classical and all calls are local.

The [two-process 1VII exercise](continuity.md) tests the molecular and
execution links on a local example. The [PeptideMT composition
exercise](ownership.md#what-the-composition-test-changes) tests preservation
of distinct candidate origins. A project decision spanning both exercises
remains outside the tested scope.

## Does prediction output need its own component?

**Assessment, 15 December 2026.** Give prediction results an explicit
identity. Shared readers alone provide a weak case for a new member.
Compare [assessment alone](#scientific-role-for-model-assessment) with
[prediction and assessment together](#structural-prediction-and-assessment).
The latter is the preferred direction for investigation. This assessment
informs [MolI #16](https://git.uibcdf.org/MolI/MolI/issues/16) and
[MolSysMT #755](https://git.uibcdf.org/MolI/molsysmt/issues/755).
Neither a new member nor a shared schema has been approved.

### What survives projection

A researcher opening three requested candidates might obtain two compatible
structures and one diagnostic. One MolSys can expose the two structures,
their mappings and applicable quality measurements. A separate record
must still explain the missing candidate. Conversely, reading one saved
structure twice should produce two requested rows while preserving one
candidate identity. The [native control](../development_plan_0_24_0.md#a-molecular-system-as-the-result)
exercises both cases. Neither the structure count nor a file hash can
recover the number of independent predictions.

**Local observation with a deposited result.** On Linux and Python 3.14.10,
MolSysMT `f69589ef8` and [Sabueso `8cc326d0`](https://git.uibcdf.org/MolI/sabueso/src/commit/8cc326d07cc713e67739223aa19ea3027d3b23b0/sabueso/core/prediction_confidence.py)
read the same TcTIM AlphaFold DB model, AF-P52270-F1 v6. The three input
hashes matched the [Sabueso receipt](https://git.uibcdf.org/MolI/sabueso/src/commit/8cc326d07cc713e67739223aa19ea3027d3b23b0/devguide/evidence/prediction_confidence_receiving_20261211.md).
Google DeepMind and EMBL-EBI provide the [AlphaFold DB data](https://alphafold.ebi.ac.uk/entry/P52270).

1. Read the local ModelCIF and PAE with `sab.get_prediction_confidence`.
   Read the same CIF with `msm.convert(path, to_form="molsysmt.MolSys",
   get_missing_bonds=False)`. Verify the target letters against the saved API
   entry and verify chain A and the ordered group labels 1 through 251.
2. Map the original `tile.plddt("A")` positions to atoms by group membership.
   The generic reader's `b_factor` values expressed in Å² match these
   dimensionless scores numerically on all 1,925 atoms within 1e-9.
   The ModelCIF declares the local metric explicitly. The generic import
   alone would invite a mistaken interpretation as physical displacement.
   Preserve original fields and inspect the declared model and source
   convention before interpreting them. A numeric range or equality test
   alone cannot establish a field's meaning.
3. The ModelCIF global metric is 97.32. The saved API record gives 97.31.
   Preserve both source assertions. This comparison does not establish
   the cause of the discrepancy or a model performance difference.

The same Sabueso receipt records 372 tokens in an AlphaFold Server example.
Two modified residues have several tokens each. A universal one-score-per-group
reader would lose information there. Check mappings before exposing a
projection and preserve the original arrays when no lossless projection exists.

### Compare three ownership choices

| Choice | Benefit | Cost and failure mode |
| --- | --- | --- |
| Each member owns its results and uses MolSysMT for molecular exchange | Shortest dependency path. The scientific owner can validate the output and evolve its API independently. | Multiple teams may maintain the same format revisions, rank rules, file associations and offline checks. |
| A MolSysSuite support library reads and verifies saved prediction results | One place to test provider revisions, candidate identities, linked files, original score definitions and axes. Lightweight readers can outlive engine installations. | Adds packaging, compatibility and maintenance work. A common schema can erase method-specific information. Avoid a dependency cycle by letting the library expose data and references, with molecular conversion in MolSysMT. |
| One component owns engines, execution and results across scientific tasks | A single operator interface could manage compatible runtimes, assets and execution policies. | Couples installation and releases across unrelated engines, risks pulling heavy dependencies into readback and duplicates parts of Praxis and Recorda. A common engine cannot validate every task it serves. |

There is already overlapping work. [BindingMT](https://git.uibcdf.org/MolI/bindingmt/src/commit/6adac5755f153fa18f81b3d619276d5e357dfb32/bindingmt/site_ensemble.py)
checks manifests for existing site ensembles. Its
[Boltz complex proposal](https://git.uibcdf.org/MolI/bindingmt/issues/55)
is a possible second consumer, still pending. [PeptideMT](ownership.md#what-peptidemt-can-already-represent)
has working assessment records. [ProteinMT](https://git.uibcdf.org/MolI/proteinmt/src/commit/0b56c8602e88171e16e6b5d0641393984a907cf4/devguide/records.md)
specifies evidence needs. Sharing a checksum routine alone would be weak
justification for a prediction-specific package.

### Decision experiment

Compare a saved single-chain result with a saved complex from the same
provider and a second provider's archive. Include a result that has no
coordinates, such as a PeptideMT assessment, to test the proposed boundary.
Verify relocation, duplicate and missing candidates, reordered files,
mixed score axes, a changed artifact and a reassessment of unchanged data.
Use existing authorized files. No live execution is needed.

- If the shared work ends at structure and confidence conversion, extend
  MolSysMT's form adapters. Sabueso retains external assertions.
- If two scientific members can use the same independent reader for
  candidate identity, raw evidence and verification, test it as a support
  library with engine imports blocked. Compare the provider-specific code
  and dependencies each member would shed against the new integration cost.
  Keep [Recorda references](https://git.uibcdf.org/MolI/recorda/src/commit/90017534c0d4019111f143f5b25c0301a901bb5a/README.md)
  for actual calls and preserve each owner's scientific decisions.
- Reconsider a scientific component if it would answer an independent
  question such as how well a confidence measure predicts observed error
  across providers on matched references. That needs its own validation
  data, uncertainty estimates and scope limits. Reading scores alone gives
  no evidence of calibration or comparability.

## Scientific role for model assessment

**Assessment-only option, 15 December 2026.** Consider **ModelQualityMT**
as a working name for this narrower scope. Its question would
be *which aspects of a structural model are supported by the available
evidence, over which molecular scope, and with what uncertainty?* A user
could bring a predicted monomer, a comparative model, a repaired structure
or several proposed complexes. A provider confidence file would be optional.

The [CASP16 assessment study](https://pubmed.ncbi.nlm.nih.gov/40810260/)
distinguishes global and local accuracy estimation and selection from a
large pool of alternatives. [CAMEO](https://cameo3d.org/) illustrates
evaluation on newly available references. Both suggest scientific work
that remains useful when the source program and its weights are unavailable.
The [TcTIM comparison](structure.md#tctim-reference-sensitivity) gives a
small local example of why reference choice itself deserves a result.

### What a user could ask

| Question | Proposed operation | Essential check |
| --- | --- | --- |
| What did the provider claim? | Inspect the original candidates, ranking, metrics, units, maps, failed attempts and omissions. | A reused file and two independent predictions have different histories. A missing measurement cannot count as zero. |
| Where is a model internally inconsistent? | Combine independent geometry and chemistry checks into a local assessment with affected groups, uncertainty and coverage. | Report unassessed chemistry. Passing a geometry check alone gives no estimate of structural accuracy. |
| Where do alternatives agree? | Compare models on matched scopes, identify shared and divergent regions, and report dependence on common inputs or methods. | Duplicating a candidate must not increase independent support. Agreement among related methods can preserve a common error. |
| How does a model compare with available observations? | Assess global and local agreement, including alternative references, missing observations and sensitivity to the comparison method. | Hold correspondence fixed while changing one reference. Report each result and the reference spread. |
| Which candidate ranks first for this question? | Compare on a declared region and endpoint, alongside a whole-model comparison and coverage. Report ties, incomparability and rank changes. | An omitted difficult region cannot win a comparison by shrinking the denominator. Report common-scope and input-specific coverage. |
| Does confidence predict observed agreement? | Compare estimates and observations across a defined cohort. Measure calibration, ranking performance and uncertainty separately. | Reserve independent targets and report leakage risks. Repeated chains and random seeds from one target do not supply independent targets. |

### Result and responsibilities

The new scientific product would be **a versioned assessment**. Retain the
candidate and reference identities, mappings, selected scope, metric
definition, raw measurements, denominators, excluded positions with reasons,
uncertainty, limitations and links to evidence. Give a new assessment its
own identity when the reference or method changes. Keep the original
prediction intact. A provider's reported confidence, a computed discrepancy
and a decision to use a model answer three separate questions.

- **MolSysMT** retains molecular systems, supported conversions, selection,
  correspondence, general measurements and construction. It can expose a
  scoped metric when the meaning, mapping and validity are known. It should
  remain usable without importing the proposed component.
- **ModelQualityMT** would consume public measurements and assess their
  meaning across models and references. Provider readers could expose
  the full set of outputs and project compatible structures to MolSysMT.
  Start with one-way consumption of MolSysMT. Evaluate a separate shared
  reader only if independent consumers need it. Avoid adding a mandatory
  reverse dependency to expose a convenience conversion.
- **BindingMT** supplies partner assignments and interface measurements.
  **ProteinMT** and **PeptideMT** own sequence hypotheses and functional
  endpoints. **LandscapeMT** owns ensemble populations and sampling
  interpretation. Structural agreement alone establishes none of those claims.
- **Sabueso** keeps external assertions, **Recorda** records actual
  operations, and **MolSysViewer** could display assessments on mapped
  structures. **Praxis** defines how a study uses the evidence. Retain the
  study decision separately even when one candidate consistently ranks first.

The component would also need its own validation evidence under the
[MolSysSuite #144 discussion](https://git.uibcdf.org/MolI/MolSysSuite/issues/144).
Each member remains responsible for validating its own operations. A suite
release audit, general machine-learning infrastructure and a central
prediction runner are outside the proposed remit.

### Decision before admission

Start with saved files and two distinct users. The first needs a local
comparison of a monomer against more than one observation. The second
needs a comparison of candidate complexes with participant mappings from
BindingMT. Reopen both assessments without the predictor, change one
assumption and recover both versions. Require a negative case with a wrong
copy map and a case with no experimental reference. The latter may support
internal checks and agreement only. A future independently validated
estimator would have to identify its estimates explicitly.

Proceed as a scientific member if both cases need a common, independently
testable assessment beyond raw measurements. If the only common output
is a converted molecular system, retain the existing form route. If the
only common work is file verification, prefer the smaller support-library
option. Keep any claim of calibrated accuracy pending independent evaluation.

## Structural prediction and assessment

**Preferred design for review, 15 December 2026.** Use **ModelMT** as a
working name for a scientific component that generates structural models
of supplied molecular identities and evaluates structural models from any
source. Its two questions are *which structures does this method propose
for these inputs?* and *what evidence supports each part of a model?*
Either operation should be useful independently. The second can also
apply to a structure repaired in MolSysMT. This is a proposal under
[MolI #16](https://git.uibcdf.org/MolI/MolI/issues/16) and
[MolSysMT #755](https://git.uibcdf.org/MolI/molsysmt/issues/755).
The names below illustrate the design. No package or API has been approved.

### One implementation per technology

| Entry point under consideration | Responsibility |
| --- | --- |
| `modelmt.predict_structure` | Accept a supplied sequence or molecular input and an explicit engine. Check support for the requested task before dispatch. |
| `modelmt.boltz`, `modelmt.alphafold` | Offer versioned, technology-specific operations for checking inputs, running supported predictors and reading their native outputs. Preserve settings and evidence that have no equivalent in other technologies. |
| `modelmt.open_prediction` | Reopen a saved prediction, verify its artifacts and resolve each candidate without running a predictor. |
| `modelmt.assess`, `modelmt.compare` | Evaluate a declared scope, compare matched alternatives and retain the evidence for each assessment independently of generation. |

The common call delegates to the same implementation used by a specialist
call. Matching requests must resolve to the same effective settings. Reject
an unsupported option before execution and explain which capability is
missing. Distinguish reading a format, running a specific implementation
with identified weights and supporting a particular molecular input.
An AlphaFold DB identifier resolves a deposited prediction. It says
nothing about the availability of local AlphaFold inference.

**One result with several uses.** Both routes would return a prediction
record with candidate identities, maps, attempts, original scores and
references to native files. Keep a candidate's coordinates and evidence
together even after sorting. A caller could request a native MolSys by
candidate ID, or project several compatible candidates onto the structure
axis. A failed slot stays addressable without inventing coordinates.
Retain whole-model scores with the original candidate and expose mapped
observations only where their scope remains valid. A different reference
creates another assessment of that candidate. It requires no new inference.

### One joint prediction used twice

Consider two copies of the same supplied protein. BindingMT defines the
partner occurrences and asks the provider for a joint model. ModelMT runs
the selected predictor once and preserves the correspondence from each
input occurrence to the output groups, atoms and confidence axes. BindingMT
uses that record to study the interface. A second consumer can compare the
two copies to a reference using the same candidate, even after a chain
reorder. Keep the provider's own interface score identifiable in both
analyses. Reusing it twice supplies just one source of evidence.

ModelMT would depend on the public MolSysMT API for molecular representation,
conversion, correspondence and measurements. BindingMT could opt into
ModelMT and continue to own complex prediction as a binding operation,
including partner roles, placement evaluation and affinity interpretation.
Keep this dependency direction even when providing convenience calls.
ProteinMT and PeptideMT retain proposals of new identities and functional
judgements. LandscapeMT interprets populations. MolSysMT retains local
reconstruction on an existing structure, including PATCHR. A shared engine
name alone gives no reason to move those operations.

Sabueso supplies external records. Praxis chooses protocols and admission
criteria. Use optional Recorda capture to distinguish an observed run, an
import, a projection and a subsequent assessment. Link them by stable IDs
and digests. A common call delegating to a specialist must record just one
inference. Keep engine imports optional and local to execution. Reading
saved files must work offline without predictor weights. Never initiate
downloads, remote sequence submission or a fallback run as part of a read.

### First checks before committing to the boundary

1. Reuse the [single-chain archive controls](../../tests/build/test_load_structure_prediction.py)
   to compare common and specialist readback. Match candidate IDs, missing
   slots, coordinates, maps and directed confidence data after relocation.
   Keep the existing MolSysMT reader usable throughout this comparison.
2. Check an independent technology's saved output. Require explicit score
   axes and scales. A missing metric must stay unavailable. Demonstrate a
   provider-specific field surviving common readback without reinterpretation.
3. Exercise the two-copy case with BindingMT. Switch a declared occurrence
   map while holding the original atom mapping fixed. Reject the discrepancy
   even when the sequences match. If evidence cannot distinguish copies,
   report the ambiguity. Recover both assessments after moving
   the archive and count the original run only if there is execution evidence.
4. Test dispatch with a recording substitute. Check that equivalent requests
   reach the same implementation once per call and unsupported options never
   start it. Qualify live inference separately under the
   [first provider profile](../development_plan_0_24_0.md#feasibility-and-acceptance).

The main maintenance risk is divergence between the common API and each
technology module. Keep provider-specific controls in their modules. Promote
an option only when its meaning and failure cases are explicit across the
supported profiles. Central scheduling, general machine-learning runtimes
and every other use of the same external software remain separate concerns.

## Check the installation boundary separately

**Manifest comparison only.** Evaluated the declared AtomWorks requirements
with Python `packaging` 26.3, including availability of the requested extras.

| Inspected distribution | AtomWorks requirement | 3.0.4 | 3.1.2 |
| --- | --- | --- | --- |
| [Chaperone 1.0.0](https://github.com/RosettaCommons/chaperone/blob/86f7aca63db6102a16fba673fd0f35922d77296a/pyproject.toml) | `atomworks[ml,catcif]>=3.0.1,<4` | Admitted | Admitted |
| [rc-foundry 1.0.0](https://github.com/RosettaCommons/foundry/blob/a8d461d230a1707e2f50ed11dd61817d2afb0f53/pyproject.toml) | `atomworks[ml]>=3.0.2,<3.1` | Admitted | Excluded |

[AtomWorks 3.0.4](https://github.com/RosettaCommons/atomworks/blob/1a9fa25fec3709b73493edfaba31d131dabddbbc/pyproject.toml) pins Biotite 1.6.0,
while [3.1.2](https://github.com/RosettaCommons/atomworks/blob/a958cc9fdf89137deefce5ca74b7846074e8c3a4/pyproject.toml) pins 2.0.0.
The latter [checks the exact version at import](https://github.com/RosettaCommons/atomworks/blob/a958cc9fdf89137deefce5ca74b7846074e8c3a4/src/atomworks/__init__.py)
because it patches internal behaviour. A shared interpreter would have to
respect the intersection. A separately packaged external runner has its
own dependency graph. The table proves neither full environment resolution
nor runtime compatibility. Direct optional Python engines in MolSysMT use
the active environment. No alternate interpreter or deployment was added.

## Recheck the MolI side

### Executed controls

**Contract-tested on Linux, Python 3.14.10.** The 216 selected tests below
passed using pytest-receptor. Praxis and Recorda ran from temporary exports
of the cited revisions, with imports checked against those trees. The
Praxis examples use controlled fixtures. MolSysMT ran in its checkout.

| Revision | Tests and observations |
| --- | --- |
| [Praxis 34f6c23](https://git.uibcdf.org/MolI/praxis/src/commit/34f6c23ef485d294a06fc2aaba0aa5e8609cad85/tests/test_methodology_growth.py) | 72 across `test_execution`, `test_analysis_replay`, `test_support_integrations`, `test_methodology_growth` and `test_catalog`. Includes changed prerequisites, nested method identity, branching, interruption, reanalysis, Recorda scope and Ackredit. |
| [Recorda 9001753](https://git.uibcdf.org/MolI/recorda/src/commit/90017534c0d4019111f143f5b25c0301a901bb5a/tests/test_references.py) | 22 reference checks, including unavailable, omitted and modified artifacts. |
| MolSysMT `5aeb793b8` | 122 across [composed maps](../../tests/element/atom/test_compose_atom_maps.py), [permutations](../../tests/basic/test_permute_atoms.py), [assembly persistence](../../tests/form/file_h5msm/test_validated_bioassembly.py) and [mutation reports](../../tests/build/mutate/test_mutation_report.py). Ten structural attribute drop warnings concerned `atoms_ff` (eight) and occupancy plus B factor (two). Check the actual attribute policy before claiming preservation. |

These controls establish specific local behaviours. No Rosetta Commons
project was installed or executed. No model weights were downloaded and
no sequences were submitted. Scientific accuracy, end-to-end interchange,
large-scale scheduling and recovery of an entire campaign remain untested.

### Dependency graph audit

The [suite registry](https://git.uibcdf.org/MolI/MolSysSuite/src/commit/e0685579f48ba90cfea17d23f1df297fd62957cc/suite.toml)
at `e068557` identifies 22 members, 20 with the Python package capability.
Compare its [generated graph](https://git.uibcdf.org/MolI/MolSysSuite/src/commit/e0685579f48ba90cfea17d23f1df297fd62957cc/devguide/component_dependencies.md)
with member metadata. From the MolSysSuite root, with clean sibling
checkouts under the parent directory, the two read-only checks are

```bash
python devtools/scripts/dependency_graph.py --check
python devtools/scripts/dependency_graph.py --workspace ..
```

The first passed. The second failed against the published main manifests
on 2026-12-15. The review used a temporary workspace containing the
versioned manifests to avoid including local work. The graph listed 47
required member-to-member edges. All 47 appeared in the 19 available
Python manifests, which declared 56 in total. The seven additional extra
relationships below count each extra and provider separately.

| Snapshot | Required providers missing from the registry | Other findings |
| --- | --- | --- |
| OpenCASTp `848f37c14` | ArgDigest | The viewer extra names MolSysMT and MolSysViewer. The processes and scientific-export extras each name PyUnitWizard. |
| MembraneMT `605a7d57c` | ArgDigest, DepDigest, MolSysMT, SMonitor | The test extra names pytest-receptor. See [suite #135](https://git.uibcdf.org/MolI/MolSysSuite/issues/135) for admission context. |
| ViableMT `2138441ea` | ArgDigest, DepDigest, PyUnitWizard, SMonitor | The test extra names pytest-receptor. |
| AlloMT `a2af8ce93` | None | The test extra names pytest-receptor. |
| LandscapeMT `515da10de` | Unknown | No root `pyproject.toml` at this revision. [Suite #129](https://git.uibcdf.org/MolI/MolSysSuite/issues/129) covers LandscapeMT and ViableMT admission. |

The [graph policy](https://git.uibcdf.org/MolI/MolSysSuite/src/commit/e0685579f48ba90cfea17d23f1df297fd62957cc/devguide/dependency_graph_policy.md)
explains how to reassess metadata and an incubating member's status.
The differences matter for environment and release planning. They give
no evidence of a scientific error in a member.

Both graphs have one multi-member cycle, MolSysMT and MolSysViewer.
Including transitive requirements, the manifest graph connects six other
members to MolSysMT. A heavy mandatory dependency there would reach
BindingMT, ElastNetMT, MembraneMT, MolSysViewer, PharmacophoreMT and TopoMT.

A graph-only experiment omitting the MolSysMT requirement on MolSysViewer
removed the cycle. In a separate local check a fresh process intercepted
imports of `molsysviewer`. Reading the bundled caffeine SDF through MolSysMT,
writing H5MSM and reopening it made zero such import attempts. All 24 atom
IDs and every coordinate matched exactly, with 25 bonds on each side.
Installed metadata remained visible. This narrow check leaves interactive
usage, add-ons, installations and compatibility open. The
[required package contract](../dependency_contract_audit.md) is unchanged.

### Which kinds of coupling matter?

Follow-up inspection used the published main revisions of the members,
keeping other developers' working trees separate. A scan for explicit Python
imports in package and add-on sources located candidate interactions. Review
of each selected call distinguished three different costs. Dynamic imports,
non-Python packages and unvisited optional paths limit this sample.

| Relationship | Evidence | What to test when changing it |
| --- | --- | --- |
| Mandatory installation in both directions | [MolSysMT](../../pyproject.toml) and [MolSysViewer](https://git.uibcdf.org/MolI/molsysviewer/src/commit/4ddeea3d7be8bcc0d0fb0c15b684acf0ba923acf/pyproject.toml) | A model-only environment and the full interactive pair have different acceptance criteria. Check both before changing their packaging. |
| Optional exchange in both directions | [BindingMT](https://git.uibcdf.org/MolI/bindingmt/src/commit/05deea07f60e890d841bd2d46769301f96da4240/bindingmt/_private/site_pharmacophore.py) delegates hypothesis decoding. [PharmacophoreMT](https://git.uibcdf.org/MolI/pharmacophoremt/src/commit/1afc18c5a08e0e78744c8a91280f2a1b1d623531/pharmacophoremt/_private/binding_site.py) reads a saved BindingMT association. | Review each delegated operation and replay the exchange through the exact pair. An optional reverse call does not establish a mandatory installation cycle. |
| One-way optional consumption | [PeptideMT](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/round_docking.py) uses BindingMT to check a saved pose and MolSysMT for the corresponding atoms. [ElastNetMT](https://git.uibcdf.org/MolI/elastnetmt/src/commit/fe78fcf995776a97b733b0f68d2a8f25cb1f499e/elastnetmt/membrane.py) accepts a MembraneMT lattice. [ViableMT](https://git.uibcdf.org/MolI/viablemt/src/commit/2138441eac76d0208d05c05ae90b7e551b7af562/src/viablemt/_private/local_engines.py) checks the availability of specific MolSysMT chemistry operations. | Check the exact operation and preserve the consumer's access to unrelated functions when the provider is absent. Confirm qualification in the owner before adding a source relationship to the registry. |

**Import control.** At MolSysMT `65a088086`, the four MolSysMT test files
listed above passed again in one fresh Python process with a leading
`sys.meta_path` finder refusing the `molsysviewer` namespace. All 122 tests
passed with the same ten warnings, zero intercepted requests and no loaded
MolSysViewer module. They are the same tests under a different condition.
Five top-level import statements found in the MolSysMT distribution were
in four add-on panel modules. The core also imports MolSysViewer inside
functions on selected routes.

This makes the MolSysMT to MolSysViewer direction worth studying first.
An actual package split would require a clean installation without the
provider or its metadata, ordinary imports, headless workflows, explicit
diagnostics on visual calls, add-on discovery and installed interactive
tests with the pair. The scan and import control provide no release waiver.

## How to use these findings

1. Reconcile the suite dependency inventory before estimating how many
   components an installation change would affect.
2. Compare the first two saved cases through direct scientific APIs and
   existing Praxis bindings. Initially keep evaluation separate from
   generation. A model that uses an assessment during generation and an
   independent assessment have different provenance.
3. Compare the [design responsibilities and names](ownership.md#three-ways-to-organise-design)
   using a saved protein proposal with and without a partner. Check whether
   its validation is independently useful. Keep peptide binder design and
   functional evaluation in PeptideMT. A general molecular design member
   needs a common scientific operation demonstrated across molecular classes.
4. Consider an optional runner or shared adapter only when two independent
   owners repeat a concrete technical task. Compare the cost of adapting
   Chaperone against that duplication, including failure recovery and
   preservation of native outputs. Keep scientific APIs usable independently.
