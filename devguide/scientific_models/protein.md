# Protein inference beyond design

[Scientific model census](README.md) · Operational review, 2026-12-15

**Recommendation for discussion.** Prefer **ProteinMT** over
ProteinDesignMT if the suite takes responsibility for making and assessing
predictions about supplied proteins. A user could bring a sequence without
an accession, ask which functions it might have and inspect the evidence
without proposing a single sequence change. The same user could compare
existing variants under a defined measurement. Neither question needs a
design campaign.

Two observations motivated this recommendation. The [same function](#two-predictions-for-one-protein)
can be predicted from different evidence. The [same sequence](#one-sequence-under-several-measurements)
can also have several distinct experimental endpoints. In both cases a
protein specialist could preserve the meaning of each result. Demand for a
new package, the accuracy of any predictor in MolI and an installation
suitable for the suite all remain open. No repository, package name or API
has been approved.

## Which question belongs where?

| User request | Scientific responsibility |
| --- | --- |
| What does a source say about this protein, domain or substitution? | Sabueso retrieves the record and preserves its assertions, including externally computed predictions. |
| Which positions, atoms and structures correspond? What does this structure show? | MolSysMT owns sequence projection, alignment, molecular correspondence and geometric measurements. The [single-chain prediction proposal](../development_plan_0_24_0.md#full-chain-structure-prediction-proposal) also keeps structure generation for a supplied sequence here. |
| What functions or protein properties does a model infer for this supplied sequence? | Candidate ProteinMT remit. Report the task, input coverage, prediction, evidence and limits. A sequence without a database identity is a valid starting point. |
| What is the predicted effect of a supplied variant? | Name the endpoint first. General protein sequence compatibility and folding stability fit the proposed remit. Binding changes go to BindingMT. Allosteric response belongs to AlloMT. |
| Should the project advance this candidate? | A developability assessment belongs to ViableMT within its qualified scope. Praxis owns study methodology. Nextia can retain the decision and evidence. |
| Who proposes a new identity? | See the [design comparison](ownership.md#three-ways-to-organise-design). PeptideMT retains peptide design, including binders with no additional activity requirement, and peptide functional prediction. General protein design could join the proposed protein specialist. |

**Example.** Predicting the Gene Ontology term for calcium ion binding is
a functional classification. Predicting the pose or affinity of a specified
protein and ion is an association question. The word *binding* alone cannot
assign both operations to BindingMT.

### What is already present in MolI?

**Local observation.** Across the [43 checkouts](ownership.md#scope-and-evidence)
a case-insensitive search examined 13,124 tracked Python, Python stub, Rust,
TypeScript, TSX and TOML files. It skipped 62 paths that were unavailable,
symlinks or larger than 2,000,000 bytes. Search terms included the ESM
families, ProtTrans, InterPro, GO identifiers, DeepFRI, DeepGO, ProteInfer,
goPredSim, NetSurfP, DeepLoc, metapredict, VESPA, AlphaMissense, ProteinGym,
MaveDB and general protein language model, function prediction and variant
effect terminology. Selected hits were checked against source. This was a
working-tree survey, with the findings below checked at fixed revisions.
An unmatched name cannot rule out private deployments, plugins or aliases.

- **Implemented in Sabueso.** [InterPro acquisition](https://git.uibcdf.org/MolI/sabueso/src/commit/04020cce055e8fe542cd55623f862641e193b8db/sabueso/core/interpro_acquisition.py)
  explicitly records source access separately from running an analysis.
  [AlphaMissense retrieval](https://git.uibcdf.org/MolI/sabueso/src/commit/04020cce055e8fe542cd55623f862641e193b8db/sabueso/tools/db/alphamissense.py)
  already covers precomputed canonical human substitutions.
- **Implemented in specialists.** [AlloMT](https://git.uibcdf.org/MolI/allomt/src/commit/a2af8ce93809be37d9e2e95414d2c06001748395/src/allomt/mutation_sensitivity.py)
  compares observed modulator responses. [ViableMT](https://git.uibcdf.org/MolI/viablemt/src/commit/2138441eac76d0208d05c05ae90b7e551b7af562/README.md)
  describes a current small-molecule scope. Its qualification cannot be
  extended to protein developability by analogy.
- **A misleading search hit.** The [PeptideMT worker](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/_perseucpp_worker.py)
  explicitly blocks `esm` imports in that route. Several other `esm`
  matches describe JavaScript modules. We found no verified general protein
  inference API in the inspected paths.

## Language models and representations

**Reviewed.** A representation is useful on its own when callers can name
the protein positions it describes and reproduce its meaning. Keep internal
model features private when only a single predictor consumes them.

| Provider or artifact | What a user receives | What to check before considering it |
| --- | --- | --- |
| [ESM-2](https://huggingface.co/biohub/esm2_t6_8M_UR50D) and the [historical extractor](https://github.com/Biohub/esm-archive/blob/2b369911bb5b4b0dda914521b9475cad1656b2ac/scripts/extract.py) | Per-token features or a pooled vector, with a chosen layer. | A compact reference for a future comparison. The script defaults to truncating at 1,022 residues. A mean can therefore describe only a prefix. Report actual input positions and distinguish special tokens. |
| [ProtT5](https://github.com/agemagician/ProtTrans/blob/27c02f07e65feff8a3e7875f52b8b51225eb3c1c/Embedding/prott5_embedder.py) | Residue features or a whole-protein embedding. | The example removes gaps, rewrites symbols and replaces both slashes and periods in identifiers. Headers `A/B` and `A.B` collide. Carry occurrence IDs, the source sequence and the exact model input separately. |
| [ESMC](https://github.com/Biohub/esm/blob/0e49787c701f63416d39b0007a2ee4269e740620/README.md) | Sequence representations available to downstream tasks. | Compare with ESM-2 only on a specified downstream task. Record the exact checkpoint, layer, pooling and implementation. Equal vector dimensions cannot establish compatibility. |
| [ESM3](https://github.com/Biohub/esm/blob/0e49787c701f63416d39b0007a2ee4269e740620/_assets/ESM3_README.md) | A model with sequence, structure and function tracks. | Preserve which tracks were supplied. A supplied function used as context cannot also count as independent support for that function. Separate the requested results by scientific owner. |

**Installation finding.** The archived [fair-esm distribution](https://github.com/Biohub/esm-archive/blob/2b369911bb5b4b0dda914521b9475cad1656b2ac/setup.py)
and the newer [esm distribution](https://github.com/Biohub/esm/blob/0e49787c701f63416d39b0007a2ee4269e740620/pyproject.toml)
both provide the `esm` import. An import check alone cannot tell which
implementation ran. Avoid requiring both distributions in a shared
environment. A future optional integration should identify the actual
distribution, loaded files and model. The `MolI_dev@3.14` metadata on the review date
showed neither distribution, Torch, Transformers, TensorFlow nor metapredict.
A PATH check also found no `nextflow`, `interproscan.sh` or `hmmscan`.
These are environment observations. Installation feasibility remains untested.

## Function and property prediction

**Reviewed.** The priority comparison is between kinds of evidence. A
database assignment, a signature match, transfer from a reference and an
independent model score may all name the same term.

| Provider | Result and purpose | Limit or decisive check |
| --- | --- | --- |
| [InterProScan 6](https://github.com/ebi-pf-team/interproscan6/blob/3dc108640d0bd21a1d661cd9c4ceec9d9dae7e02/docs/output.md) | Sequence matches, signatures, regions and linked annotations. A useful baseline for a supplied sequence. | Preserve the member database, release, intervals and provenance of each match. [EMBL-EBI](https://www.ebi.ac.uk/about/news/updates-from-data-resources/interpro-110-0-and-interproscan-6-a-re-engineered-pipeline-and-ai-ready-access-to-the-protein-universe/) distinguishes service-side InterPro-N from local availability. Check reference downloads separately. |
| [goPredSim](https://github.com/Rostlab/goPredSim) | Gene Ontology (GO) terms transferred from neighbours in an embedding space. | Record the neighbour, reference collection and annotation date. A similarity score needs its own interpretation. Check for a target already present in the reference set. |
| [ProteInfer](https://github.com/google-research/proteinfer/blob/master/install_models.py) | Separate sequence-based predictions for Pfam, enzyme classification and GO. | Keep namespaces and releases separate. The reference model tooling uses TensorFlow. Start with archived results if they are available. |
| [DeepGO-SE](https://github.com/bio-ontology-research-group/deepgo2) | GO prediction incorporating ontology axioms. | Separate ontology-derived support from learned scores. Changes in ontology or propagation policy can alter the reported term set. |
| [DeepFRI](https://github.com/flatironinstitute/DeepFRI/tree/3bd6c7eae67894ccedbe1117e33b3abe544bca71) | Functional scores using sequence alone or sequence with structural information. | Useful first readback control because the two routes can agree on the term and differ in evidence. See the [1S3P check](#two-predictions-for-one-protein). |
| [metapredict](https://github.com/idptools/metapredict) | Position-wise disorder and a separate predicted pLDDT task. | Keep disorder predictions, predicted confidence and a structure provider's actual confidence distinct. Ensemble interpretation remains with LandscapeMT. |
| [NetSurfP-3.0](https://services.healthtech.dtu.dk/services/NetSurfP-3.0/) | Predicted solvent accessibility, secondary structure, disorder and backbone angles. | A useful case for comparing predictions with MolSysMT measurements on a specified structure. Align residue axes and distinguish relative exposure from area. |
| [DeepLoc 2.1](https://services.healthtech.dtu.dk/services/DeepLoc-2.1/) | Several possible localizations and membrane association classes for eukaryotic proteins. | Retain organism scope and per-label evidence. Membrane simulation remains with MembraneMT. |
| [SoluProt](https://academic.oup.com/bioinformatics/article/37/1/23/6070085) | A prediction about soluble expression in a specific host. | Keep the host and endpoint. Equilibrium solubility and a project's developability decision require separate evidence. Defer pending a user with that endpoint. |

For function evaluation, freeze the [ontology, relation and evidence codes](https://geneontology.org/docs/guide-go-evidence-codes/).
The [open-world convention](https://geneontology.org/docs/go-annotations/)
distinguishes an unrecorded function from an explicit negative annotation.
[Zhou et al. on CAFA3](https://doi.org/10.1186/s13059-019-1835-8)
provide a precedent for testing predictions against later annotations.
Evaluate coverage and abstentions separately by ontology branch, date and
similarity to the reference set. A new database release can otherwise leak
the expected answer into a retrospective test.

## Variants and their endpoints

**Reviewed.** Keep the actual reference sequence, numbering convention,
reference residue, variant identity, measured or predicted quantity,
direction, units and conditioning data together. Preserve unsupported
positions as unevaluated. A favourable value for one task cannot be
transferred to a different task by changing the column label.

| Source | Interpretation | Ownership and recommendation |
| --- | --- | --- |
| [ESM-1v and ESM-2](https://github.com/Biohub/esm-archive/tree/2b369911bb5b4b0dda914521b9475cad1656b2ac/examples/variant-prediction) | Model preferences for sequence alternatives. Scores depend on the definition and the model. | ProteinMT candidate for supplied variants. Keep the native score definition. Inferring a physical energy or an observed activity would require separate evidence. |
| [VESPA](https://github.com/Rostlab/VESPA) | A single amino acid variant predictor using ProtT5 features and conservation information. | A useful comparison with a sequence model score. Distinguish conservation at a position from the predicted effect of a particular substitution. |
| [ThermoMPNN](https://github.com/Kuhlman-Lab/ThermoMPNN) | Structure-dependent change in folding stability. | Potential protein endpoint. Require reference structure correspondence, sign convention and units. A binding free energy change is a separate BindingMT question. |
| [AlphaMissense](https://github.com/google-deepmind/alphamissense) | A precomputed human missense prediction resource. The source release excludes trained weights. | Reuse Sabueso's source access. Preserve its reference and release. No local engine or clinical inference is proposed. |
| [MaveDB](https://www.mavedb.org/docs/mavedb/getting-started/key-concepts.html) | Experiments with separately identified score sets, including different readouts on the same variants. | Candidate source for Sabueso if requested. Retain score-set identity and reference coordinates. |
| [ProteinGym](https://github.com/OATML-Markslab/ProteinGym/tree/144fe22b07dfaeec2b366f2346203a9838a55b4c) | Benchmark collections with processed scores, different assays and measurement directions. | Praxis could compare methods on declared subsets. Keep raw and benchmark conventions separate. The check below only uses metadata. |

## Two predictions for one protein

**Local observation, Linux and Python 3.14, MolSysMT [592021f99](https://git.uibcdf.org/MolI/molsysmt/src/commit/592021f995ae70ceefbc01cea073514bd7ecd0ee).**
[DeepFRI's examples](https://github.com/flatironinstitute/DeepFRI/blob/3bd6c7eae67894ccedbe1117e33b3abe544bca71/README.md)
report a sequence score of 0.99769 and a sequence-plus-contact score of
0.99824 for the same term, GO:0005509, on parvalbumin alpha (1S3P A).
The displayed identifier is `query_prot` in both rows. Indexing solely by
identifier and term lost one result. Retaining the evidence route preserved
both through a JSON round trip. In a real study repeated runs of the same
route also need distinct occurrence IDs. Comparing the two scores cannot
establish which method is more accurate.

The supplied PDB contained 829 atoms. Its 109 group positions matched the
FASTA entry and the sequence embedded in the NumPy archive. MolSysMT
reproduced the Cα distance matrix within 3.35 × 10⁻⁶ Å. Exchanging positions
0 and 6, both serines, on both axes of a copy preserved the entire sequence
and matrix dimensions. Of the 11,881 entries, 428 then differed by more
than 10⁻⁵ Å, counting both directions. This tolerance tests numerical
agreement on this file. It has no biological significance.

This division of work is observable. MolSysMT can check molecular axes
and distances. A protein inference provider would have to preserve the
link between each prediction and its particular inputs, model and task.
The example exercises published files and printed scores. We did not run
DeepFRI or independently validate the functional assignment.

## One sequence under several measurements

**Local observation.** The [ProteinGym substitutions catalogue](https://github.com/OATML-Markslab/ProteinGym/blob/144fe22b07dfaeec2b366f2346203a9838a55b4c/reference_files/DMS_substitutions.csv)
contains 217 distinct assay IDs, 186 distinct `UniProt_ID` values and
187 distinct `target_seq` strings. One identifier spans two sequences.
Of 24 sequences with multiple assays, 14 span more than one
`coarse_selection_type`. Those categories include activity, binding,
expression, organismal fitness and stability. Even an exact sequence
digest would collapse distinct measurements. A comparison requires the
assay or score set and its interpretation. These counts concern the pinned
catalogue alone. No experimental scores were evaluated.

<details>
<summary>Repeat both data checks offline</summary>

Place the four named files from the [DeepFRI revision](https://github.com/flatironinstitute/DeepFRI/tree/3bd6c7eae67894ccedbe1117e33b3abe544bca71)
and the linked ProteinGym CSV in one run directory using their base names.
The DeepFRI paths are `README.md`, `examples/pdb_chains.fasta`,
`examples/pdb_files/1S3P-A.pdb` and `examples/pdb_cmaps/1S3P-A.npz`.
Set `REVIEW_INPUTS` to that directory. Run the following Python from the
MolSysMT checkout with an installed native backend. The checks below use
only local data and require no provider imports.

```python
import csv
import hashlib
import json
import os
import re
from collections import defaultdict
from pathlib import Path

import molsysmt as msm
import numpy as np

source = Path(os.environ["REVIEW_INPUTS"])
digests = {
    "README.md": "40146ff0b169cae9e97d78af0e1627fc311952529db0e59b7b89f0ae73c665f3",
    "pdb_chains.fasta": "650b3b0d9a162edabd6d5c0c50022262c46c6a0e51e48ea5f085ffaea985f643",
    "1S3P-A.pdb": "39546597d4aedcbf82d00bc09fdcdf6dec82b449665de541a7d5b528a474db4c",
    "1S3P-A.npz": "ddf90e4c9711171ac9d52a39bbaaa28ae34a1dc28b462c98670e813f3d78d00c",
    "DMS_substitutions.csv": "a8f498011532a74aa9fe556a50555a75e928c5837d19c06a87592ae04049b308",
}
for name, expected in digests.items():
    assert hashlib.sha256((source / name).read_bytes()).hexdigest() == expected, name
fasta = (source / "pdb_chains.fasta").read_text()
sequence = "".join(fasta.split(">1S3P-A\n")[1].split(">")[0].split())
system = msm.convert(str(source / "1S3P-A.pdb"), to_form="molsysmt.MolSys")
assert msm.get(system, n_atoms=True) == 829
assert msm.convert(system, to_form="string:amino_acids_1") == sequence
with np.load(source / "1S3P-A.npz", allow_pickle=False) as archive:
    assert archive["seqres"].item() == sequence
    reference = archive["C_alpha"]
ca = msm.select(system, selection='atom_name == "CA"')
groups = msm.get(system, element="atom", selection=ca, group_index=True)
np.testing.assert_array_equal(groups, np.arange(len(sequence)))
distance = msm.structure.get_distances(system, selection=ca, pbc=False)
observed = msm.pyunitwizard.get_value(distance, to_unit="angstrom")[0]
np.testing.assert_allclose(observed, reference, rtol=0, atol=1e-5)
order = np.arange(len(sequence))
order[[0, 6]] = order[[6, 0]]
assert "".join(sequence[i] for i in order) == sequence
changed = reference[np.ix_(order, order)]
assert np.count_nonzero(np.abs(observed - changed) > 1e-5) == 428

examples = (source / "README.md").read_text()
records = []
for number, route in [(1, "contacts"), (2, "sequence")]:
    block = examples.split(f"## Option {number}:")[1].split("## Option")[0]
    assert ("1S3P-A.npz" if number == 1 else sequence) in block
    row = re.search(r"^(query_prot) (GO:\d+) (\d+\.\d+)", block, re.M)
    label, term, score = row.groups()
    assert term == "GO:0005509"
    records.append([label, term, route, score])
restored = json.loads(json.dumps(records))
assert restored == records
assert len({tuple(r[:2]) for r in restored}) == 1
assert {r[2]: r[3] for r in restored} == {"contacts": "0.99824", "sequence": "0.99769"}

with (source / "DMS_substitutions.csv").open(newline="") as stream:
    rows = list(csv.DictReader(stream))
assert len(rows) == len({row["DMS_id"] for row in rows}) == 217
by_id, by_sequence = defaultdict(set), defaultdict(list)
for row in rows:
    by_id[row["UniProt_ID"]].add(row["target_seq"])
    by_sequence[row["target_seq"]].append(row["coarse_selection_type"])
assert len(by_id) == 186 and len(by_sequence) == 187
assert [len(seqs) for seqs in by_id.values() if len(seqs) > 1] == [2]
assert sum(len(labels) > 1 for labels in by_sequence.values()) == 24
assert sum(len(set(labels)) > 1 for labels in by_sequence.values()) == 14
```

</details>

## What would change the recommendation?

- **Keep existing owners** if the practical demand is only for database
  records, structure prediction and analysis of specified partners.
- **Prefer ProteinDesignMT** if the sole independent demand is for a new
  protein identity. The design review already describes its validation.
- **Prefer ProteinMT** if supplied proteins also require standalone functional
  or property inference. The 1S3P example and repeated assays show that the
  result must remain meaningful without any design step.
- **Revisit a shared design component** when different molecular specialists
  demonstrate a common scientific operation. Model execution, file exchange
  and provenance already have separate treatment in the [architecture review](architecture_review.md).

The next useful test is whether a consumer such as Praxis can answer these
questions from saved results without importing the model runtime.

| Consumer question | Evidence to reopen | Failure that should remain visible |
| --- | --- | --- |
| Which 1S3P result used structural evidence? | Original occurrence, sequence digest, model and input route, GO term, score and, when applicable, structure and ordered map digests. | A changed matrix can retain its dimensions and sequence. A published example can omit the weight revision. Mark that revision unknown. |
| Can these variant scores be compared? | Exact reference, coordinate system, endpoint, assay or score set, units, sign, uncertainty and supported positions. | A shared sequence still allows incompatible readouts. Preserve missing evidence and abstentions separately from a measured zero. |

Use [Recorda](../recorda_provenance.md) for the execution record and
references to large artifacts. The scientific meaning belongs in the
provider result. No sequence submission, weights, new dependencies or GPU
campaign are needed for this comparison.

Bring a demonstrated use case, overlap decisions and the intended validation
owner to the [central admission discussion](https://git.uibcdf.org/MolI/MolSysSuite/src/commit/e0685579f48ba90cfea17d23f1df297fd62957cc/devguide/new_component_starter_kit.md).
The suite owns the decision to register a component before creating a repository.
