# Design and specialised assessment

[Scientific model census](README.md) · Operational review, 2026-12-15.
The distinction in this catalogue is whether the user supplies the identity,
instructs a specific edit or asks a model to propose an identity. Editing a
specified residue is an operation in MolSysMT. Choosing which residue to
substitute on scientific grounds is a design decision. The same external
package can contribute to both activities.

## Priority cases

### Caliby, SolubleCaliby and Caliby Packer

The [Caliby project](https://github.com/ProteinDesignLab/caliby) illustrates
why the scientific result needs a separate label from the package. All
three uses below are **reviewed**. No live MolI use was established.

| Provider | Scientific result | Candidate destination and judgement |
| --- | --- | --- |
| Caliby | A sequence model conditioned on a structure or structural ensemble | General protein design remains unassigned. PeptideMT could evaluate a peptide application within its scope. Preserve which conformations supplied evidence, including their correspondence. |
| SolubleCaliby | Alternative weights with a different training population | Keep a separate profile for peptide or general design review. A training-set restriction gives no measured solubility. The [published variants](https://github.com/ProteinDesignLab/caliby#download-model-weights) also differ in monomer and interface coverage. |
| Caliby Packer | Side-chain coordinates associated with an existing backbone | Worth evaluating in MolSysMT for a fixed sequence. First check whether unchanged atoms, modified groups and exact group mappings survive the provider's structure handling. |

The [Python API](https://github.com/ProteinDesignLab/caliby/blob/main/python_api.md)
also exposes distilled sequence models. Preserve distilled versus ensemble
identity in any comparison. For packing, compare against the native
[rotamer sampler](../../molsysmt/build/sample_side_chain_rotamers.py) on a
declared movable set. Its [tests](../../tests/build/test_sample_side_chain_rotamers.py)
exercise controls including unchanged coordinates. The native sampler
records the movable scope, search limits and outcome through Recorda when
enabled. Such evidence remains pending for a learned packer.

### RFD4-Proteina and BoltzGen

**Reviewed for scientific ownership.** Both projects can propose molecular
identities and associated structures. Their cases expose the limits of a
fixed-identity complex result. An output may include a putative partner and
an associated pose with no independent support for that association.

| Provider | Scope | Assessment |
| --- | --- | --- |
| [RFD4-Proteina](https://github.com/RosettaCommons/RFD4-Proteina) | Joint sequence and structure design | Reference case in [MolI #16](https://git.uibcdf.org/MolI/MolI/issues/16). The upstream [installation profile](https://github.com/RosettaCommons/RFD4-Proteina/blob/main/docs/installation.rst) targets Python 3.12 and lists tested GPU families starting at Ampere. Hardware fit on the reviewed Turing system remains unknown. |
| [BoltzGen](https://github.com/HannesStark/boltzgen) | Design protocols with several distinct provider stages | Relevant to PeptideMT for peptide-specific use. General protein use raises the same ownership question. Attribute every invoked stage separately, including external estimates and optional resource downloads. Distinguish this project from the Boltz-2 predictor. |

Use saved examples for the [Praxis contract comparison](https://git.uibcdf.org/MolI/praxis/issues/4).
The key question is whether a candidate can be reopened with its proposed
identity, preserved inputs, parent references, disposition and evidence
intact. An embedded score shares provenance with the design and cannot
provide an independent experimental result.

### The Proteina family and Chaperone

Two announcements came two days apart. On 19 October 2026, Rosetta Commons
[introduced Chaperone](https://rosettacommons.org/2026/10/19/introducing-chaperone-a-unified-framework-for-protein-design-workflows/)
for composing and executing tools. On 21 October, NVIDIA and the Institute
for Protein Design [announced RFD4-Proteina](https://nvidianews.nvidia.com/news/healthcare-and-life-sciences-leaders-build-on-nvidia-to-advance-drug-discovery-and-expand-patient-care).
The [Baker Lab and NVIDIA model](https://github.com/RosettaCommons/RFD4-Proteina)
can propose a sequence and structure together.

Two related names matter when reading a saved result. NVIDIA's
[Proteína](https://research.nvidia.com/labs/genair/proteina/) generates
protein backbones. [Proteina-Complexa](https://github.com/NVIDIA-BioNeMo/Proteina-Complexa)
is a complex design model. The [Chaperone inventory](https://github.com/RosettaCommons/chaperone)
lists Proteina-Complexa. That entry alone gives no evidence of an RFD4-Proteina
run. Identify the model and its version separately from any workflow runner.
All four entries are **reviewed** here. See the [execution comparison](execution.md)
and the [three design alternatives](ownership.md#three-ways-to-organise-design).

## Other design methods

The providers below are **reviewed**. Peptide-specific design fits
[PeptideMT](https://git.uibcdf.org/MolI/peptidemt/issues/8). Wider protein
design remains an [ownership question](ownership.md#when-to-reconsider-a-repository).
BindingMT can evaluate an association once the identities are declared.

| Provider | Scientific result | Why retain it in the inventory or defer a route |
| --- | --- | --- |
| [RFdiffusion](https://github.com/RosettaCommons/RFdiffusion) | Generated protein backbones | Historical reference for structural generation. A partial backbone requires explicit missing-identity and missing-atom semantics before it can enter an all-atom workflow. |
| [RFdiffusion3, RFD3](https://github.com/RosettaCommons/foundry) | Atomic design candidates | Useful for distinguishing generated matter from supplied atoms. The same distribution includes RF3 for structure prediction. Model identity and output chemistry both matter. |
| [BindCraft](https://github.com/martinpacesa/BindCraft) | A design workflow producing candidates and evaluations | Composite workload with several independently versioned dependencies including PyRosetta. Review their terms and distinguish embedded evaluations from independent tests. Avoid treating the workflow as a single predictor. |
| [ProteinMPNN](https://github.com/dauparas/ProteinMPNN) | Sequences proposed for a supplied backbone | A simple test of inverse-folding semantics. Require position correspondence, preserved positions and distinction between native probabilities and physical quantities. |
| [SolubleMPNN](https://github.com/dauparas/ProteinMPNN) | ProteinMPNN sequence proposals from a soluble-protein weight family | Track the actual weights, especially when embedded in another workflow. It supplies no assay-specific solubility prediction. |
| [LigandMPNN](https://github.com/dauparas/LigandMPNN) | Sequence proposals with local molecular context | Context motivates a separate chemistry check. Keep ligand identity and any dropped atoms traceable, and keep model confidence separate from binding affinity. |
| [OpenDDE-v2](https://github.com/aurekaresearch/OpenDDE) | Some checkpoints support new identities as well as joint prediction | Record which question was requested and which identities could change. The [fixed-identity case](structure.md#other-structure-providers) belongs to BindingMT. Checkpoint support differs within v2. |

## Examples already present in MolI

These entries establish useful precedents for specialised providers.
**Implemented** refers to inspected source. Their end points, supported
input domains and scientific validation remain component-specific.

| Tool | Where and how | Why the boundary matters |
| --- | --- | --- |
| HydrAMP | PeptideMT [generate_hydramp](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/hydramp.py) and [redesign_hydramp](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/analogue.py) | Existing peptide candidates and records provide a concrete comparison for any proposed extension. The local HydrAMP checkout alone would be insufficient evidence of use. |
| Macrel | PeptideMT [assess_macrel](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/macrel.py) | Eligibility limits belong to a particular assessment. See the [profile comparison](ownership.md#what-peptidemt-can-already-represent) with synthetic inputs. |
| CPP2Vec | PeptideMT [cpp2vec_method](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/cpp2vec.py) | A versioned classification of cell penetration, with a provider-specific descriptor contract. |
| LightCPP | PeptideMT [lightcpp_method](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/lightcpp.py) | Live execution and importing an existing assessment have different dependency and provenance requirements. |
| PerseuCPP | PeptideMT [assessment and receiving](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/perseucpp_receiving.py) | Preserve the distinction between a classification and conditional efficiency. Their meaning is specific to the method. |
| ADMET-AI | ViableMT [get_admet_profile and get_admet_profiles](https://git.uibcdf.org/MolI/viablemt/src/commit/2138441eac76d0208d05c05ae90b7e551b7af562/src/viablemt/prediction.py) | The small-molecule implementation reports eight exploratory endpoints. Application to a protein or peptide would require its own evidence. |

The PeptideMT source at `f2a0d160b` also includes separate execution and
receiving tests. An owner can make saved evidence useful without requiring
the inference stack in every consumer. This is the relevant precedent for
a future structure reader in MolSysMT.
