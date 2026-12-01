(Tutorial_Add_missing_residues)=
# Add missing residues

Use {func}`molsysmt.build.add_missing_residues` when you know which
amino-acid residues are missing and already have candidate coordinates.
The input supplies one coordinate structure and one chemical state.
The result is a new `MolSys` with the groups inserted and the peptide
bonds at the new junctions recorded in its chemical state.

:::{versionadded} 1.0.0
This operation is experimental.
:::

:::{admonition} API documentation
:class: dropdown

{func}`molsysmt.build.add_missing_residues`
:::

## Basic usage

Start with an example peptide and extract its first and last groups to
simulate a missing glycine. The complete peptide supplies the candidate
coordinates, including a length unit for each of the four heavy atoms.

```python
import molsysmt as msm

# Prepare a peptide with a gap and keep its reference geometry at hand.
reference = msm.build.build_peptide("AlaGlyVal")
molsys = msm.extract(reference, selection="group_index!=1")

atom_indices = msm.select(reference, selection='group_index==1 and atom_type!="H"')
names = msm.get(reference, selection=atom_indices, atom_name=True)
coordinates = reference.structures.get_coordinates(indices=atom_indices)[0]
glycine = dict(zip(names, coordinates, strict=True))

# Insert Gly before the second group in the input chain.
result = msm.build.add_missing_residues(
    molsys, {(0, 1): ["GLY"]}, {(0, 1): [glycine]}, return_report=True
)
repaired = result["molecular_system"]
report = result["report"]
```

Each dictionary key gives a chain index and a zero-based position in its
input group order. Position zero means before the first observed group.
The number of observed groups is the position after the last group. All
positions refer to the same input, including when you fill several gaps.
List the new residues and their coordinate mappings in the same order.
Each mapping needs all standard heavy-atom names and accepts `OXT` on the
last inserted residue when extending a C terminus.

## Using a detection report

Pass the gap dictionary from {func}`molsysmt.build.get_missing_residues`
directly when it refers to the system you are editing. If you detected
gaps on a selection and want to edit its original system, also pass the
report returned by `return_report=True` as `detection_report`. Each edited
chain must have all its observed groups in the selection. The report
locates the flanking groups in the original system and can supply the new
group IDs. See {ref}`Reporting source positions <user-tools-build-missing-residue-report>`.

(Tutorial_Get_missing_residue_coordinates_from_template)=
## Getting coordinates from a template

When a donor structure covers a gap, use
{func}`molsysmt.build.get_missing_residue_coordinates_from_template` to
obtain a candidate. In this example the complete peptide is the donor.
Pass one gap, one structure of each system and the index of the donor chain.

```python
gap = {(0, 1): ["GLY"]}
candidate = msm.build.get_missing_residue_coordinates_from_template(
    molsys, gap, reference, template_chain_index=0
)
junction_distances = candidate["report"]["geometry"]["cn_distance"]
```

The sequence alignment locates the missing groups in the donor. MolSysMT
uses the N, Cα and C atoms of up to two aligned groups on each available
side to fit the coordinates. A terminal gap uses one side. Use
`flank_size` and `fit_atom_names` to specify other anchors. The report
records the group and atom pairs and their fit RMSD. When several
alignments are optimal, inspect them and supply an explicit
`alignment_index`. Keep periodically imaged chains whole before fitting.

The report uses the same C–N bounds as the insertion tool.
`requires_adjustment` indicates an out-of-range junction distance.
If the donor lacks heavy atoms, the `missing_heavy_atoms` entries identify
each affected group and atom name. With complete heavy-atom coverage,
`candidate["residue_coordinates"]` has the format required by
`add_missing_residues`. Check the geometry before inserting and retain
the detached report alongside the inserted system to preserve donor provenance.

For a saved predicted model, pass its identity and version in
`template_source`. When available, pass the pLDDT vector and the directional
PAE matrix as `template_confidence={"plddt": scores, "pae": errors}`.
Use a length quantity for PAE and place both arrays on the donor's
group-index axes. The report retains the values for the groups used in the
fit and transfer. These values describe the prediction in its original
model context. [AlphaFold DB confidence definitions](https://alphafold.ebi.ac.uk/faq).

(Tutorial_Model_missing_loop)=
## Sampling an internal gap

Use {func}`molsysmt.build.model_missing_loop` to try the experimental
PDBFixer profile when you have the missing sequence and observed groups on
both sides. The provider generates candidates in the fixed environment.
Each attempt uses one CPU thread. Set a limit on attempts and a shared
wall-clock budget, and record a seed if you want to repeat the run.

```python
trial = msm.build.model_missing_loop(
    molsys, gap, max_attempts=2, max_seconds=10, random_seed=711
)
accepted_indices = trial["report"]["accepted_candidate_indices"]
```

Candidate assessments report C–N lengths, adjacent angles, omega and
close nonbonded heavy-atom pairs. The screen requires the existing
MolSysMT C–N interval, adjacent angles from 90° to 150°, omega within 30°
of a planar orientation, no close pairs at `clash_distance` and L Cα
handedness for every inserted non-glycine residue. The assessment lists
the output group indices of inverted or planar centers in
`non_l_alpha_carbon_group_indices`.
The report separates contacts within the loop from contacts with the
retained environment, and records timeouts, failures and repeated
conformations by attempt. An empty accepted list can coexist with
several distinct candidates whose geometry was measured.

Inspect the assessment before passing a chosen candidate's
`residue_coordinates` to `add_missing_residues`. Fit targets and candidate
quality depend on the observed flanks and the chosen generator.
[PDBFixer documentation](https://github.com/openmm/pdbfixer/blob/master/Manual.html) ·
[Peptide torsion windows](https://doi.org/10.1002/pro.3330).

### Using ProMod3 for a fragment shortlist

Install ProMod3 in a separate Conda environment. The Linux x86-64 profile
uses ProMod3 3.7.1, OpenStructure 2.12.0 and Python 3.12. Supply the path to
that environment's Python executable when selecting the engine.
[ProMod3 packages](https://anaconda.org/bioconda/promod3/files).

```bash
conda create --name molsysmt-promod3 --override-channels \
    --channel conda-forge --channel bioconda \
    python=3.12 promod3=3.7.1 openstructure=2.12.0
```

```python
from pathlib import Path

# Use the path from `conda env list` for your ProMod3 environment.
provider_python = Path("/path/to/molsysmt-promod3/bin/python")
trial = msm.build.model_missing_loop(
    molsys, gap, engine="ProMod3", engine_python=provider_python,
    max_attempts=12, max_seconds=60,
)
accepted_indices = trial["report"]["accepted_candidate_indices"]
```

ProMod3 searches its fragment library, applies cyclic coordinate descent and
ranks the closed fragments by its `cbeta` and `clash` scores. `max_attempts`
caps the number of ranked proposals for which it rebuilds side chains.
`max_seconds` also bounds the preceding database search and closure. A timeout
returns an empty result with a `time_budget` stop reason.
Leave `random_seed` at zero or `None` for this deterministic profile.

The provider receives the selected chain's active heavy-atom coordinates.
MolSysMT assesses
each proposal against the full original system, including any other chains,
ligands and waters. The report records the input maps, database checksums,
donor identifiers, scores and software versions. Inspect the accepted
candidates before choosing one for insertion. A candidate can pass local
geometry checks and still differ substantially from the experimental loop.
[ProMod3 method](https://doi.org/10.1371/journal.pcbi.1008667) ·
[Cyclic coordinate descent](https://doi.org/10.1110/ps.0242703).

(Tutorial_Model_missing_loop_PATCHR)=
### Using PATCHR for Boltz-2 inpainting

Select `engine="PATCHR"` to model one internal gap of standard amino acids.
The experimental adapter uses a separate Python 3.11 or 3.12 environment
with a CUDA-enabled PyTorch installation. The qualified Linux environment
uses Python 3.12 and the CLI from the PATCHR Studio 1.2.7 source release.
Install the CLI into that dedicated environment from the upstream source.
[PATCHR release](https://github.com/DeepFoldProtein/patchr/releases/tag/studio-v1.2.7).

```bash
/path/to/patchr-env/bin/python -m pip install \
    'patchr @ git+https://github.com/DeepFoldProtein/patchr.git@6c161b155b52e1cdee3496b0beac40306793f4c7'
```

Prepare the local Boltz-2 cache before calling MolSysMT. Use `BOLTZ_CACHE`
to select the directory, or use the default `~/.boltz`. Place
`boltz2_conf.ckpt` in the cache root and unpack the published `mols.tar`
there so that the canonical amino-acid files are available under
`mols/*.pkl`. Use the assets from the published revision below. MolSysMT
checks the structure checkpoint's SHA-256 and uses an empty MSA. The host
MolSysMT environment uses Biopython for sequence alignment.
[Boltz-2 assets](https://huggingface.co/boltz-community/boltz-2/tree/6fdef46d763fee7fbb83ca5501ccceff43b85607).

```python
from pathlib import Path

trial = msm.build.model_missing_loop(
    molsys, gap, engine="PATCHR",
    engine_python=Path("/path/to/patchr-env/bin/python"),
    max_attempts=1, max_seconds=150, random_seed=689,
)
accepted_indices = trial["report"]["accepted_candidate_indices"]
if accepted_indices:
    molsys_repaired = msm.build.add_missing_residues(
        molsys, gap, trial["candidates"][accepted_indices[0]]["residue_coordinates"]
    )
```

`max_attempts` sets the number of diffusion samples in a single GPU run.
The profile uses FP32, one recycling step, 30 diffusion steps and PATCHR
boundary refinement. `max_seconds` includes setup and model loading. A
timeout returns `time_budget`. An empty accepted list can also reflect
missing assets, an execution failure or a model that fails the geometry
screen. Inspect `report["stop_reason"]`, the attempt ledger and the candidate
assessments to distinguish these outcomes.

PATCHR receives the selected protein chain with the gap masked. MolSysMT
rigidly fits the predicted flanks and transfers only the missing groups.
The screen uses all retained atoms, including other chains, ligands and
waters. The screen treats eligible heavy atoms as nonbonded clash partners.
The report keeps the ranked model's confidence score on its native
0–1 scale, pLDDT on a 0–100 scale with its template group indices, the fit
RMSD in nanometers and input and output hashes. Confidence describes the
provider's prediction. Acceptance depends on geometry after grafting.
[Boltz-2 method](https://doi.org/10.1101/2025.06.14.659707).

## What is kept and what is dropped

The retained atoms keep their coordinates and IDs. Their indices may
change. Use the forward and inverse arrays in `report["atom_map"]` to
locate retained atoms. The forward map uses `-1` for removed atoms and the
inverse map uses `-1` for added atoms. The report also contains group maps.

At altered junctions, the operation updates bonds and may remove obsolete
terminal atoms or clear affected chemical assignments. The state has
partial connectivity coverage and can be prepared further. Under the
default `attribute_policy="intersection"`, MolSysMT reports losses of
attributes that cannot cover the new inventory, such as B factors or
atom parameters. Use `"strict"` to reject such losses. Calculated
interaction coverage for the edited structure is invalidated and
geometry-dependent custom columns become historical. H5MSM preserves
the insertion report in the chemical state's preparation history.

(Tutorial_Assess_peptide_junctions)=
## Assessing the geometry

The result includes `report["geometry"]` for the new junctions. Use
{func}`molsysmt.build.assess_peptide_junctions` independently to check
another candidate or a different structure. Give ordered group-index
pairs with the carbonyl C on the left and the peptide N on the right.

```python
geometry = msm.build.assess_peptide_junctions(
    repaired, [(0, 1), (1, 2)], selection="group_index==1"
)
```

The report gives the C–N distances in nm and the two adjacent angles and
omega in radians. The distance check uses the existing MolSysMT C–N
reference and tolerance. With a selection, the report also lists close
nonbonded heavy-atom pairs involving selected atoms. These measurements
describe the supplied coordinates and help decide whether further modeling,
relaxation or validation is needed.

:::{seealso}
:class: dropdown

* {ref}`Get missing residues <Tutorial_Get_missing_residues>`
* {func}`molsysmt.build.assess_peptide_junctions`
:::
