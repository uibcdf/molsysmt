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
| Two predicted structures for supplied sequence S | One supplied identity, two samples. MolSysMT [#755](https://git.uibcdf.org/MolI/molsysmt/issues/755) is the proposed monomer route. | Reorder the sample table. Resolve by recorded identity and output index. A mismatch at a mapped position requires a discrepancy, even with high confidence. |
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

## How to use these findings

1. Reconcile the suite dependency inventory before estimating how many
   components an installation change would affect.
2. Compare the first two saved cases through direct scientific APIs and
   existing Praxis bindings. Initially keep evaluation separate from
   generation. A model that uses an assessment during generation and an
   independent assessment have different provenance.
3. Test the [PeptideMT extension](ownership.md#three-ways-to-organise-design)
   against the position and copy checks. A separate protein design member
   gains support if its scientific validation survives removal of any partner
   and does not fit peptide contracts. A wider molecular design member needs
   a common scientific operation demonstrated across molecular classes.
4. Consider an optional runner or shared adapter only when two independent
   owners repeat a concrete technical task. Compare the cost of adapting
   Chaperone against that duplication, including failure recovery and
   preservation of native outputs. Keep scientific APIs usable independently.
