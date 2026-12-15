# Execution and evidence

[Scientific model census](README.md) · Operational review, 2026-12-15.
Separate the operation, model and weights, implementation, and access route.
The [optional engine policy](https://git.uibcdf.org/MolI/MolSysSuite/issues/44)
distinguishes a Python library, executable, remote service, saved result and
local implementation. Each route has its own evidence.

## Implementations and coordination

| Tool or service | Function | MolI assessment |
| --- | --- | --- |
| [ColabFold](https://github.com/sokrypton/ColabFold) | Protein folding and alignment workflows | **Reviewed.** Distinguish local inference from remote alignment services. Record the method, search source and database revision. |
| [colabfold-cuda](https://github.com/sokrypton/colabfold-cuda) | Native executables for several model families | **Reviewed.** Promising implementation comparison. Treat it as an alternative for each specific owner and operation. See below. |
| [AtomWorks](https://rosettacommons.github.io/atomworks/latest/) | Structure handling and preparation of model inputs | **Reviewed.** Its [preparation policies](architecture_review.md#atomworks) can change indices and the interpretation of missing fields. Verify the input view and its correspondence to MolSysMT data. |
| [Foundry](https://github.com/RosettaCommons/foundry) | One distribution for multiple model families | **Reviewed.** [Version 1.0](architecture_review.md#foundry) separates model runtimes. Detect the specific model and actual available route separately. |
| [Chaperone](https://github.com/RosettaCommons/chaperone) | Provider blocks, data handling and workflow execution | **Reviewed.** [Praxis #4](https://git.uibcdf.org/MolI/praxis/issues/4) treats this as an engineering reference. Compare [artifact exchange and failure handling](architecture_review.md#chaperone) before considering an optional adapter. |
| [Tamarind Protein Design Agent](https://www.tamarind.bio/blog/introducing-the-tamarind-protein-design-agent) | Hosted coordination of several scientific tools | **Reviewed.** A useful comparison for Moli, MolSys-AI and Praxis. A hosted submission requires explicit authority over data, execution and cost. No MolI service integration was established. |

### colabfold-cuda

The project supplies related but separate ports for [AF2](https://github.com/sokrypton/colabfold-cuda),
[AF3-family models](https://github.com/sokrypton/colabfold-cuda/blob/main/af3/README.md),
[ESMFold2](https://github.com/sokrypton/colabfold-cuda/blob/main/ef2/README.md),
BioEmu2, RFD4-Proteina and contact predictors. A native executable can
reduce in-process dependency conflicts. It also introduces a binary, compiler,
kernel and often converted-weight identity to verify. The project documents
Linux, NVIDIA compute capability 7.5 or later and a CUDA toolkit. The RTX
2080 Ti belongs to this architecture range. The particular implementations
and memory envelopes still need local evidence.

[Tamarind's comparison](https://www.tamarind.bio/blog/speed-optimized-structure-prediction-and-design-models-available-on-tamarind-bio)
covers 62 matched production reruns across 11 tools on L40S GPUs. Its median
speedup was 5.8×. The timing excludes alignment generation. The comparison
used small, heterogeneous sets, lacked reference structures and included
run-to-run stochastic variation. Confidence changed for some models.
The hosted builds also refused some options, including the Mol-1 constraint
model and Boltz-2 inference-time potentials. Those are observations about
that deployment. Neither the speed ratio nor the option list transfers
automatically to another binary or to Ixtlilton.

A meaningful comparison holds input chemistry, alignment, templates, model
variant and requested outputs fixed. Distinguish startup from steady-state
cost and retain peak memory, variability, failures and unsupported options.
Compare to independent observations as well as to the original implementation.
Use a new profile if changing precision, weights or unsupported settings
changes the scientific question.

## Local feasibility

**Local observation.** On the review date `MolI_dev@3.14` exposed Python
3.14.10 and NumPy 2.5.5. The installed distribution metadata contained no
Torch package or distribution exporting `boltz`. The rows compare package
metadata with this snapshot. They are neither solver results nor performance
tests. Preserve MolSysMT's [dependency contract](../dependency_contract_audit.md)
and keep the selected Python engine in the environment running MolSysMT.

| Provider metadata consulted | Immediate implication for this installation |
| --- | --- |
| [Boltz 2.2.1](https://github.com/jwohlwend/boltz/blob/v2.2.1/pyproject.toml) | Requires Python below 3.13 and NumPy below 2. The [existing plan](../development_plan_0_24_0.md#feasibility-and-acceptance) describes the separate 3.12 evaluation and the import collision with PATCHR. |
| [Mol-1](https://github.com/molence/Mol-1/blob/main/pyproject.toml) | Python 3.12 or 3.13 and NumPy at least 2.0. This rules out a single unchanged NumPy environment with that Boltz release. The [644-token example](https://github.com/molence/Mol-1) reports about 14 GB of GPU memory, beyond one 11 GiB card. Smaller cases remain unmeasured locally. Protein alignment search can submit input to an external service by default. |
| [Biohub ESM](https://github.com/Biohub/esm/blob/main/pyproject.toml) | Python at least 3.12 and Torch at least 2.11 in the inspected metadata. Check the actual wheel, model variant, confidence head and device support. |
| [BioEmu2](https://github.com/microsoft/bioemu2/blob/main/pyproject.toml) | Requires Python at least 3.12 and NumPy below 2.5. The [reference implementation](https://github.com/microsoft/bioemu2) documents Linux and NVIDIA GPU requirements. A declared architecture floor cannot establish per-case memory fit. |
| [Caliby](https://github.com/ProteinDesignLab/caliby/blob/main/pyproject.toml) | Python at least 3.12 and NumPy from 1.26 up to but excluding 2.2. The installed NumPy is outside that range. |
| [RFD4-Proteina](https://github.com/RosettaCommons/RFD4-Proteina/blob/main/docs/installation.rst) | Python 3.12 in the installation guide. Its documented tested hardware, model assets and optional components need independent review. |
| [BoltzGen](https://github.com/HannesStark/boltzgen) | Automatic acquisition can involve several large models. Confirm the selected components and their separate storage, runtime and license obligations before any installation. |

## Evidence to keep

1. **Identity.** Record the scientific question, owner, provider and release,
   immutable implementation revision, imported distribution or binary digest,
   weight and reference-data hashes, terms and attribution. Code, data,
   model parameters and permitted outputs may have different terms.
2. **Inputs.** Preserve the input digest, declared chemistry, copies,
   structure and chemical state, mappings and which pieces were supplied or
   inferred. Record alignments, templates and their acquisition policies.
   Keep local execution free of implicit sequence submission and downloads.
3. **Execution.** Preserve effective options, seed, device, precision, limits,
   attempts and failures. Identify requested candidates independently of
   provider ranking. Keep failed and rejected rows when there is no usable
   result. Never change provider silently.
4. **Result.** Bind each artifact and digest to its candidate. Declare map
   direction, units, scales, missing values and confidence axes. Keep
   observations, confidence, sampled frequencies, physical times and binding
   endpoints distinct. Check offline readback without the engine and check
   negatives such as missing files, altered maps and swapped candidates.
5. **Use.** Link the owner's tests and the consumer's actual revision and
   receipt. Document limitations, evidence for choosing or deferring a
   route, and the conditions under which to reconsider it. Retain a bounded
   [Recorda](../recorda_provenance.md) summary with artifact references
   where supported, and actual scientific attribution through Ackredit.
   Place reusable non-Git inputs in [shared storage](../shared_development_data.md).
   Follow the [resource lifecycle](../local_resource_lifecycle.md) for caches.

The review used documentation, code, issue records and installed metadata.
It performed no prediction, model installation, weight download, external
sequence submission or GPU benchmark.
