(Tutorial_Load_structure_prediction)=
# Reopening a structure prediction

Use {func}`molsysmt.build.load_structure_prediction` to inspect a **local
archive** of a single protein. A supplied sequence identifies the target at
archiving time. The reader takes the resulting manifest. It needs neither the
original FASTA nor an inference environment.

For a deposited AlphaFold DB model, use the existing identifier form with
{func}`molsysmt.convert`. To reconstruct a gap using observed flanks, see
{ref}`Tutorial_Model_missing_loop`. The experimental reader described here
performs neither retrieval nor inference.

:::{admonition} API documentation
:class: dropdown

{func}`molsysmt.build.load_structure_prediction`
:::

## Reading the archive

Keep the manifest and its sibling files together. With a trusted digest from
the producer, check the exact bytes before opening any candidate. This example
assumes a local archive and a separately stored text file containing its digest.

```python
from pathlib import Path
import molsysmt as msm

manifest = Path("archive/manifest.json")
pin = Path("receipt.sha256").read_text().split()[0]
result = msm.build.load_structure_prediction(
    manifest, manifest_sha256=pin, return_report=True
)
for row in result["report"]["candidates"]:
    print(row["candidate_id"], row["requested_rank"], row["status"])
    if row["status"] != "valid":
        print(row["reasons"])
        continue
    index = row["output_index"]
    molsys = result["candidates"][index]
    confidence = result["confidence"][index]
    print(msm.get(molsys, n_atoms=True), confidence["ptm"])
```

The ordinary result contains `manifest`, `manifest_sha256`, `candidates` and
`confidence`. The optional `report` is JSON-compatible. Each requested slot
retains its own ID, even when no usable model exists. IDs persist across
reads and relocation. Archiving a second time starts a different run.

| Field | Interpretation |
| --- | --- |
| `requested_rank` | Zero-based slot in the request. |
| `source_rank` | Zero-based provider filename suffix, absent when no structure was supplied. This profile matches the suffix to its slot. It does not recover sampling order. |
| `output_index` | Position in both returned lists. Only a valid row has one. |
| `status` | `valid` passes transport checks, `invalid` retains a rejected source, `missing` lacks a structure and `failed` records a reported execution failure. |
| `artifacts` | Relative filenames and SHA-256 digests for all retained files in this slot. |

If slot 0 is absent and slot 1 passes, slot 1 has output index 0. Reordering
report rows never changes that association. With a report, a run with no valid
candidates returns empty lists and all diagnostic rows. Without a report this
raises `FormatError`. A changed artifact or contradictory archive raises
`FormatError` in either mode. Omitting the pin still checks internal consistency.
Only a separately trusted digest can detect replacement of the whole bundle.

## Reading confidence

A valid candidate contains one structure in nm, with one chain and one
standard residue per target position. `token_to_position`,
`position_to_group_index` and `position_to_chain_index` are zero-based.
Keep file labels (`label_seq_id`, `group_id`, `chain_id`, `auth_asym_id`)
separate from these indices. The original atom IDs remain on the native atoms.

| Confidence key | Axes and scale |
| --- | --- |
| `plddt` | One value in [0, 1] per token. |
| `ptm` | One model score in [0, 1]. |
| `pae` | PyUnitWizard length matrix in Å. Row *i* supplies the alignment frame and column *j* identifies the evaluated token. Direction matters. |

Missing optional fields are `None` and listed in `unavailable_confidence`.
The reader checks supplied pLDDT against the scaled site scores where
available. It leaves native `b_factor` unset. It verifies full heavy-atom
coverage and the original coordinates, without adding atoms or inferring
missing bonds. A valid row alone cannot establish complete connectivity,
physical quality, an assembly or suitability for a particular experiment.

## Preparing local files

The source checkout includes a staging script for existing single-protein
[Boltz-2 output](https://github.com/jwohlwend/boltz/blob/v2.2.1/src/boltz/data/write/writer.py).
From that checkout, with MolSysMT installed, point it at the directory
containing the files for one record. Use a new destination.

```bash
python devtools/scripts/archive_structure_prediction.py target.fasta predictions archive \
    --record-id target --n-candidates 3
sha256sum archive/manifest.json > receipt.sha256
```

The target file contains plain letters or one FASTA record. The 20 standard
amino acids are accepted, independently of UniProt. The archive records
SHA-256 digests of the original bytes and of the uppercase letters without
headers, wrapping or line endings. Use the original number of requested
slots, including missing outputs. For suffix `0`, the files are
`target_model_0.cif` and optionally `plddt_target_model_0.npz`,
`pae_target_model_0.npz` and `confidence_target_model_0.json`. Each NPZ
contains the single array named after the metric. The script retains the
originals and writes an H5MSM for each usable model. Missing files cannot
establish whether an engine failed, so staging records those slots as
`missing`. Keep the receipt in an independent location.

If available, pass `--provenance details.json` for declared run information.
Supported keys are `engine_version`, `weights_sha256`, `msa_sha256`, `seed`,
`max_seconds`, `requested_parameters` and `effective_parameters`. These
declarations describe the prior run. The script cannot attest to settings,
weights or associations between files before receipt. Omit unknown facts.

With Recorda installed, request `return_recorda=True` to receive
`result, operation`. Inspect
`operation.operations[0]["outputs"]["structure_prediction"]` for the
read mode, hashes, pin status, counts and bounded diagnostic summary.

:::{seealso}
:class: dropdown

**Related tools and references**

- {ref}`Cookbook_Checking_Prediction_Maps` traces confidence to native groups.
- {func}`molsysmt.build.get_residue_chemical_coverage` checks the delivered inventory.
:::
