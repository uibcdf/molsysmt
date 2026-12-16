# Structures, contacts and ensembles

[Scientific model census](README.md) · Operational review, 2026-12-15.
The [ownership review](ownership.md) distinguishes current responsibilities
from candidate placements. Here **single** means a supplied isolated sequence.
**Joint** means declared partners and copy counts in BindingMT. The
[ModelMT proposal](architecture_review.md#structural-prediction-and-assessment)
considers a shared predictor implementation for both tasks.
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

## TcTIM reference sensitivity

**Offline comparison, 15 December 2026.** How much can a local agreement
score change when the same deposited model is compared with two observed
copies? This is a test of the [proposed assessment responsibility](architecture_review.md#scientific-role-for-model-assessment).
It uses the [TcTIM prediction files](architecture_review.md#what-survives-projection)
and the bundled [1TCD](../../molsysmt/data/pdb/1tcd.pdb) from the
[Protein Data Bank](https://www.rcsb.org/structure/1TCD). No inference ran.

The predicted chain contains 251 positions. Both 1TCD DBREF rows map
positions 3–251 to P52270. Chain A has observed alpha carbons at 4–251,
chain B at 3–251. All corresponding residue names agree. The comparison
uses the same 248 positions in both copies and leaves three target positions
outside the shared assessment. The mean reported pLDDT across those 248
positions is 97.68 on the 0–100 scale. This differs from the source's
whole-chain mean because the covered positions changed.

For each position use the fraction of local Cα distance differences below
0.5, 1, 2 and 4 Å, averaged over the four tolerances and all other selected
positions closer than 15 Å in the reference. Use strict inequalities and
scale by 100. This is a restricted Cα comparison following the
[distance test](https://github.com/google-deepmind/alphafold/blob/main/alphafold/model/lddt.py).
It omits side chains, other chains and physical plausibility corrections.
The means below give each position equal weight. Pair counts are unordered.

| Reference scope | Pairs | Mean local agreement | Positions changing by more than 5 points between A and B |
| --- | ---: | ---: | ---: |
| A, own neighbours | 6,612 | 99.58 | 30 of 248 across the two neighbourhoods |
| B, own neighbours | 6,548 | 96.77 | Same comparison |
| A, common neighbours | 6,442 | 99.56 | 28 of 248 with the same pairs |
| B, common neighbours | 6,442 | 97.04 | Same comparison |

The five-point difference describes the spread in this exercise. It has
no admission meaning. Holding the neighbours fixed checks whether the
change is explained solely by a different denominator. Even on identical
pairs, 28 local comparisons differ by more than five points. Reporting
only the better reference would hide that uncertainty.

These copies share one experiment. The observed differences could reflect
different conformations, experimental modelling, or limitations of the
prediction. This exercise cannot distinguish them, determine training
overlap, or establish calibration. Even the restricted Cα score depends on
the selected positions. Do not interpret it as measured pLDDT or estimate
a predictor's general accuracy from these two copies.

<details>
<summary>Reproduce the comparison from the pinned files</summary>

The check used Linux, Python 3.14.10, NumPy 2.5.5, MolSysMT checkout
`185397828` and the Sabueso confidence reader at `8cc326d0`. The editable
package version strings differed from the checkout revisions. The imported
MolSysMT Rust extension had SHA-256
`0a0d24ae5f1c15c47eae91b22a089ff2f2f5f25a66762825437786f6e3e4a78a`.
Point `SAMPLE` at the Sabueso shared dataset
`validation/prediction-confidence-164-20261211`. The files are read locally.
See the [dataset receipt](https://git.uibcdf.org/MolI/sabueso/src/commit/8cc326d07cc713e67739223aa19ea3027d3b23b0/devguide/evidence/prediction_confidence_receiving_20261211.md)
for version and source credits to Google DeepMind and EMBL-EBI.

```python
import os
from hashlib import sha256
from pathlib import Path

import molsysmt as msm
import numpy as np
import sabueso as sab

root = Path(os.environ["SAMPLE"])
cif = root / "AF-P52270-F1-model_v6.cif"
pdb = Path(msm.systems["TcTIM"]["1tcd.pdb"])
digest = "5f33a9bc769eed6f07d4e775431d714137fbc7f5a0d1bfcf1609c79683d66c41"
assert sha256(cif.read_bytes()).hexdigest() == digest
assert sha256(pdb.read_bytes()).hexdigest() == "6a67597ad4d07d36fad72c7059a80b2297dc1218291b06261cae1f072e3c204d"
tile = sab.get_prediction_confidence({
    "provider": "AlphaFold DB", "model_id": "AF-P52270-F1",
    "version": 6, "accession": "P52270",
    "artifacts": {"coordinates": {"path": cif, "sha256": digest}},
})
model, crystal = [
    msm.convert(str(p), to_form="molsysmt.MolSys", get_missing_bonds=False)
    for p in (cif, pdb)
]

def axis(system, chain):
    atoms = msm.select(system, selection=f'atom_name=="CA" and chain_id=="{chain}"')
    data = msm.get(system, element="atom", selection=atoms, group_id=True,
                   group_name=True, output_type="dictionary")
    rows = zip(data["group_id"], atoms, data["group_name"], strict=True)
    index = {int(label): (atom, name) for label, atom, name in rows}
    assert len(index) == len(atoms)
    return index

axes = [axis(model, "A"), axis(crystal, "A"), axis(crystal, "B")]
for index, start in zip(axes, (1, 4, 3), strict=True):
    assert sorted(index) == list(range(start, 252))
    assert all(index[p][1] == axes[0][p][1] for p in index)
positions = sorted(set.intersection(*map(set, axes)))
scores = tile.plddt("A")["items"]
assert [x["reference_position"] for x in scores] == list(range(1, 252))
print(np.mean([scores[p-1]["value"] for p in positions]))

def distances(system, index):
    selected = [index[p][0] for p in positions]
    d = msm.structure.get_distances(system, selection=selected,
                                    structure_indices=0, pbc=False)
    return msm.pyunitwizard.get_value(d, to_unit="angstrom")[0]

pred, a, b = [distances(m, index) for m, index in
              zip((model, crystal, crystal), axes, strict=True)]
def local(reference, mask):
    count = mask.sum(axis=1)
    assert (count > 0).all()
    errors = abs(pred - reference)
    hits = sum(((errors < t) & mask).sum(axis=1) for t in (0.5, 1, 2, 4))
    return 25 * hits / count

other = ~np.eye(len(positions), dtype=bool)
ma, mb = other & (a < 15), other & (b < 15)
assert (local(pred, other & (pred < 15)) == 100).all()
for left, right in ((ma, mb), (ma & mb, ma & mb)):
    x, y = local(a, left), local(b, right)
    print(left.sum() // 2, right.sum() // 2, x.mean(), y.mean(),
          np.count_nonzero(abs(x-y) > 5))
```

This mapping uses the checked numbering and identities of these exact
files. A new target needs an independent correspondence check. In a
separate control, the distance matrices agreed with direct Euclidean
distances to within 3 × 10⁻¹⁴ Å. A scalar loop reproduced every local score.
Self-comparison gave 100 at every position. Deliberately reversing the
predicted axis without changing the correspondence reduced mean agreement
against A to 26.66. Score magnitude alone cannot validate a mapping.
The check is an analysis of saved inputs. It did not capture a prediction
operation in Recorda.

</details>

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
