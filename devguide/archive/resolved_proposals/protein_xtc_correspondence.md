---
summary: Qualify the particle axis and connectivity of a protein-only ATLAS trajectory.
issue: MolI/molsysmt#830
status: resolved
opened: 2026-12-31
closed: 2026-12-31
verification: measured
area: [form, convert, interactions]
guard: tests/form/file_tpr/test_header.py::test_tpx_116_atom_count_does_not_certify_a_protein_projection
normative: devguide/forms_and_conversions.md
blocked_by: []
supersedes: []
---

# Protein-only ATLAS trajectories

## What

[PharmacophoreMT #212](https://git.uibcdf.org/MolI/pharmacophoremt/issues/212)
reports three fitted XTCs from ATLAS 2ppp_A with 1,665 protein
positions, 10,001 structures each and a 2019.6 TPR. The reported
archive SHA-256 is `df1f6b486579b7c2e9997398cfb3ef70d5f6c747ad091d03357ed887a318bef9`.
The files are retained by PharmacophoreMT. The ordered mapping is unverified.

## How

Apply the [reduced-trajectory checks](../../forms_and_conversions.md#checking-a-protein-only-xtc-against-a-full-run).
On an independent 2019 beta3 example in the MDAnalysis test data,
the header supplies 2,263 particles and identifies TPX 116, generation
26. `msm.has_attribute(path, "atom_name")` is false. Requesting
`molsysmt.Topology` raises the version guard. A synthetic 2019.6 header
also exercises this distinction without an external file.

## Why

A fitted coordinate series cannot identify a protein projection of a
full run by itself. The native reader cannot recover this legacy
inventory or certify that the PDB graph is complete. PharmacophoreMT confirmed this
unsupported scope in [#830](https://git.uibcdf.org/MolI/molsysmt/issues/830).
Any later affirmative qualification requires the original ordered
selection, an independent inventory and chemistry checks.

## Provenance

Ixtlilton, Linux, Python 3.14.10, 31 December 2026. MDAnalysis source
`f44c1e09001791b302840f90390275d11ef69497`, file
`testsuite/MDAnalysisTests/data/tprs/2lyz_gmx_2019-beta3.tpr`,
SHA-256 `c91f2516fc2c0775c71d02c019c77c695c4e0f8d67c73654a76626f037d738f6`.

## Original ATLAS files on 31 December 2026

The [replay](../../../devtools/scripts/replay_atlas_trajectory_axes.py)
checks both original archive hashes. Run it with temporary space on disk.

```bash
root=/fast_data_2/MolI/pharmacophoremt/local_data
python -B -m devtools.scripts.replay_atlas_trajectory_axes \
    --scratch "/fast_data_2/scratch/$USER" \
    "$root/phmt-ensemble-20261231.zA2Dpxyj/input/2ppp_A.zip" \
    "$root/phmt-transfer-20261231.LN4lf8tt/input/3kz7_A.zip"
```

Each entry has three replicas of 10,001 structures. Full and fitted
counts are 18,198 and 1,665 for 2ppp_A, 21,043 and 1,904 for 3kz7_A.
The six native headers returned the full counts and refused a topology
for TPX 116. MDAnalysis independently selected the corresponding number
of protein atoms from each TPR. For XTC positions [10000, 0, 1234, 0],
times and steps matched exactly and the absolute coordinate error was
at most 1e-5 nm. Matching two decoders on the same XTC tests its rows.
It cannot certify a correspondence with an external protein selection.

See [PharmacophoreMT #216](https://git.uibcdf.org/MolI/pharmacophoremt/issues/216)
for the independent name and connectivity checks. Preserve the TPR and
fitted XTC as separate sources. Do not assert complete connectivity or
enable a graph-dependent analysis from these counts.
