# Structures, contacts and ensembles

[Scientific model census](README.md) · Operational review, 2026-12-15.
The [ownership review](ownership.md) distinguishes current responsibilities
from candidate placements. Here **single** means a supplied isolated sequence
in MolSysMT. **Joint** means declared partners and copy counts in BindingMT.
A joint prediction may move every participant. It can represent a hypothesis
even when an independent binding measurement is unavailable.

## Retrieval and completion

| Provider or route | Scientific result | MolI evidence | Assessment |
| --- | --- | --- | --- |
| [AlphaFold DB](https://alphafold.ebi.ac.uk/) | Previously deposited coordinates and available confidence data | **Implemented.** MolSysMT [identifier form](../../molsysmt/form/string_alphafold_id/) and [tests](../../tests/form/string_alphafold_id/). Sabueso [candidate and bundle API at 87dbb4f3](https://git.uibcdf.org/MolI/sabueso/src/commit/87dbb4f3a4024e801731b4ebdd443b56e9678f0a/sabueso/tools/db/alphafold.py). | Use Sabueso for reference identity and acquisition. Verify accession, fragment, model version and file digest explicitly. The MolSysMT [PDB path](../../molsysmt/form/string_alphafold_id/to_file_pdb.py) takes the first returned row, so a parsed identifier alone is weak evidence of exact fragment selection. |
| [PATCHR](https://github.com/DeepFoldProtein/patchr) with Boltz-2 | Fill a specified gap with observed flanks and retain the rest of the structure | **Implemented and benchmarked.** [model_missing_loop](../../molsysmt/build/model_missing_loop.py), [controls](../../tests/build/test_model_missing_loop.py) and [paired trials](../development_plan_0_24_0.md#paired-loop-minimization). | Keep the optional route for reconstruction. The selected engine, geometry checks, attempts and refinement matter. It has a different information budget from a full-chain predictor. |
| [TMol](https://github.com/RosettaCommons/tmol) | Local refinement of an existing pose with a different scoring model | **Benchmarked** in a [separate pilot](../development_plan_0_24_0.md#tmol-cartesian-refinement-pilot-14-december-2026). | Adjacent comparator. Preserve score units, force-field identity and movable atoms. The pilot does not establish equivalence to OpenMM minimization. |

**Local observation.** The Praxis working tree based on `34f6c23ef` calls
Sabueso's `get_prediction_candidates` and `open_prediction_bundle` from a
local `_target_sources.py` (SHA-256
`dad2cfe2682c922149f3fadc2d3224cc8af87c892ac002c8c5f02be5a3f5ec92`).
That file was untracked at review. The published
[Praxis #25](https://git.uibcdf.org/MolI/praxis/issues/25) concerns monomer
modelling from traceable templates. A deposited model can be an input to a
method without establishing a live predictor in Praxis.

## Priority comparisons

### Boltz-2

**Implemented for offline transport of single-chain results.** The
[reader](../../molsysmt/build/load_structure_prediction.py) and
[synthetic controls](../../tests/build/test_load_structure_prediction.py)
cover the archive boundary. A provider-produced archive and live inference
remain pending.

[MolSysMT #755](https://git.uibcdf.org/MolI/molsysmt/issues/755)
and [BindingMT #55](https://git.uibcdf.org/MolI/bindingmt/issues/55) have
different acceptance questions. The first needs one exact input sequence,
candidate identity, positional coverage and offline readback. The second
needs each partner and copy, their chemistry, interfaces and any relative
placement uncertainty. The [upstream project](https://github.com/jwohlwend/boltz)
also exposes affinity prediction. A protein–ligand model score needs its own
endpoint, applicability and calibration in BindingMT. It cannot validate an
arbitrary protein–protein association.

Keep the [whole-chain plan](../development_plan_0_24_0.md#full-chain-structure-prediction-proposal)
as the reference experiment. MolSysMT already holds
[identified structure assets](../shared_development_data.md) for PATCHR, but
the same import name can refer to different distributions. Confirm the
distribution and weights behind each call and ensure saved coordinates and
confidence can be read independently. Separate a missing alignment, an
explicit single sequence and a supplied alignment when comparing results.

### ESMFold2 and ESMFold2.1

**Reviewed for single-sequence prediction.** The [Biohub implementation](https://github.com/Biohub/esm),
[ESMFold2.1](https://huggingface.co/biohub/ESMFold2.1) and
[ESMFold2.1-Fast](https://huggingface.co/biohub/ESMFold2.1-Fast) provide a useful
comparison when an alignment is unavailable. The [CUDA port](https://github.com/sokrypton/colabfold-cuda/blob/main/ef2/README.md)
also exposes smaller experimental variants. Its default uses a different
language model and confidence head from the full release. Preserve the exact
variant and calibration revision. Never merge a Tamarind result labelled
ESMFold2 with a 2.1 result solely by family name.

Compare coordinates and confidence independently, with explicit coverage of
disordered or unobserved regions. A change in confidence can affect downstream
selection even when the predicted fold is unchanged. The single-sequence route
is attractive for privacy. Verify all asset acquisition before calling it
offline. Full and Fast require separate resource measurements.

### Mol-1

**Reviewed for single and joint prediction.** [Mol-1](https://github.com/molence/Mol-1)
can represent proteins, nucleic acids, ligands, ions, modifications and
declared covalent bonds. Its most useful first test is an offline read of a
heterogeneous saved result. A map through the provider's tokens must survive
conversion, including cases where one group spans several tokens.

The [output schema](https://github.com/molence/Mol-1/blob/main/docs/output_format.md)
uses 0–100 for overall pLDDT, 0–1 for chain and atom pLDDT, and ångströms
for token-pair PAE. The full data file is optional. Keep atom-to-token and
token-to-chain assignments, frame validity, native seed and within-seed rank.
An absent matrix has unknown values. Neither zero filling nor assigning a
single matrix row to every residue faithfully represents these outputs.
The live route has [interpreter, network and memory constraints](execution.md#local-feasibility).

### BioEmu and BioEmu2

**Reviewed for LandscapeMT.** The [original BioEmu project](https://github.com/microsoft/bioemu)
directs development to [BioEmu2](https://github.com/microsoft/bioemu2).
The latter offers distinct folded structures, ensemble samples and propagation
at a specified lag. The distribution and the meaning of time are the central
scientific products for LandscapeMT. MolSysMT supplies molecular
representation, atom correspondence, I/O, geometric descriptors and
structure iteration. An isolated prediction could still be assessed against
the single-chain contract if there is demand.

[LandscapeMT at 515da10de](https://git.uibcdf.org/MolI/landscapemt/src/commit/515da10de0e455d6c31a1edb7deef8197397fd3d/README.md)
names BioEmu as an objective. The unpublished scientific plan inspected on
the review date (SHA-256
`3acf05d15c541ad48b12dc4fe788d2dfc2c61a8fa3c8a5ed8387e66929764e25`)
places the analysis of saved samples before generation. The version-2
placement here is a recommendation. No installed LandscapeMT adapter was
verified.

| Result | Evidence to ask of LandscapeMT |
| --- | --- |
| Independent samples | Preserve sample IDs and source conditions. Measure conformational coverage against a separate reference. Input order supplies no physical lag. |
| Estimated equilibrium population | State the reference ensemble, weights, dependence and uncertainty. Distinguish observed model frequency from evidence for a physical population. |
| Propagated trajectory | Retain starting state, physical lag, units and segment boundaries. Check kinetic observables against independent dynamics before inferring rates. |

## Other structure providers

All entries below are **reviewed**. The destination identifies the scientific
question worth testing. No live MolI route was established by this review for
these versions.

| Provider | Output and destination | Value and reason to defer broad adoption |
| --- | --- | --- |
| [AlphaFold2 and Multimer](https://github.com/google-deepmind/alphafold) | Single and joint protein structures | Historical comparators. Keep monomer and multimer weights, alignment sources, templates, search dates and relaxation separate. A stored AlphaFold DB entry cannot demonstrate local execution. |
| [AlphaFold3](https://github.com/google-deepmind/alphafold3) | Single and joint heterogeneous structures | Reference for complex chemical input. Check [parameter and output terms](https://github.com/google-deepmind/alphafold3/blob/main/WEIGHTS_TERMS_OF_USE.md) for the intended use and record the exact variant. Access to code leaves weight eligibility unresolved. |
| [Chai-1](https://github.com/chaidiscovery/chai-lab) | Joint structures with optional templates or restraints | Useful independent provider. Check implicit downloads, chain identity and restraint provenance. A template-informed run and an unconditioned run have different evidence. |
| [Protenix v2](https://github.com/bytedance/Protenix) | Single and joint structures | Complementary comparison with explicit release and training cutoff. Pin the exact checkpoint, since the project also exposes lighter variants. Evaluate retained chemistry independently of speed. |
| [IntelliFold v2](https://github.com/IntelliGen-AI/IntelliFold) | Single and joint predictions from an AF3-style description | Useful interchange test. Its JAX route has its own weights and optional steering. Check modified groups, links and implicit downloads before treating similar JSON as equivalent. |
| [RoseTTAFold3, RF3](https://github.com/RosettaCommons/foundry) | Structural predictions from supplied identities | A separate family for comparison. Foundry also distributes design models. The [CUDA port](https://github.com/sokrypton/colabfold-cuda/blob/main/af3/README.md) documents a diffusion-only restriction for RF3. Qualify the exact route. |
| [OpenFold3](https://github.com/aqlaboratory/openfold-3) and [OpenBind-0](https://openbind.uk/news/blog-openbind-0-advancing-open-molecular-structure-prediction/) | Joint predictions with a protein–ligand focus for OpenBind-0 | OpenFold3 is an implementation and OpenBind-0 a weight release. The default changed with version 0.5.0. Track both and check training overlap in any independent comparison. |
| [OpenDDE and OpenDDE-v2](https://github.com/aurekaresearch/OpenDDE) | Joint structures, plus a distinct design use in v2 | Useful test of identity preservation versus generation. Record variant, checkpoint and conditioning. Version 2 has separate model terms and different capabilities across checkpoints. |

## Contacts as inputs and predictions

| Reviewed tool | Result and likely destination | Distinguishing control |
| --- | --- | --- |
| [MarinFold](https://github.com/Open-Athena/MarinFold) | Sequence-derived contact hypotheses for MolSysMT | Preserve sequence coverage and score definition. Keep predicted contacts separate from distances measured by `structure.get_contacts`. |
| [MSA Pairformer](https://github.com/yoakiyama/MSA_Pairformer) | Alignment-derived representations and contact predictions. General maps in MolSysMT, partner-specific interpretation in BindingMT | Preserve alignment coordinates, pairing and gaps. Check what a missing pair means, and avoid pooling unrelated contact definitions. |
| [Helico](https://github.com/Open-Athena/helico) | Coordinates conditioned on a supplied contact map, a candidate for MolSysMT | Report the map source and unknown pairs. A contact obtained from the evaluation structure makes a reconstruction control, with different evidence from a blind prediction. |
