---
summary: Measure limiting distance ratios and hydrogen distances independently of signed-overlap ranking.
issue: MolI/molsysmt#821
status: partial
opened: 2026-12-29
closed:
verification: measured
area: [structure, pbc]
guard: tests/structure/test_get_steric_overlaps.py
normative:
blocked_by: []
supersedes: []
---

# Limiting pairs on a declared atom domain

## What

[PharmacophoreMT #206](https://git.uibcdf.org/MolI/pharmacophoremt/issues/206)
needs the closest pair relative to the radius sum and the shortest distance
involving hydrogen. The two criteria can select different pairs. Sorting by
signed overlap and keeping a few witnesses can lose either result.

## How

Use the [per-structure recipe](../../docs/content/user/tools/structure/get_steric_overlaps.md#find-the-limiting-pair-in-each-structure).
Each call with `pair_minima=True` reduces the same distance tiles as the
overlap screen. It considers every evaluated pair once, before thresholding.
Only three minima and the hydrogen count survive between tiles. The source
axes determine tie order. Recorda retains each minimum even when
`max_witnesses=0`. No chemistry, coordinates or water policy are changed.

### Replay on 29 December 2026

Use the [three seed graphs and arrays](https://git.uibcdf.org/MolI/molsysmt/issues/821#issuecomment-22080)
and the [input and interval manifests](https://git.uibcdf.org/MolI/pharmacophoremt/src/commit/d7162ab16429af2ec6a32e97bed68238c2810569/devguide/archive/galectin_ligand_extension.md#evidence-and-replay).
Check the two SHA256SUMS files. For structure 29 from `sample/trace.npz`,
use `nm` and `box_nm` and the elements of `input/solvated_system.pdb` in
atom order. The trace SHA-256 is
`fbedab66f9c47ed4d8aa80e88028c60911ea3eb7b38c9e574e2c8df02ba81195`.

1. Read the SDF with explicit hydrogens. For each graph, construct the
   ligand first with its bonds, the supplied `core` and the selected
   `*_arm` rows in nm. Check the first 44 positions against
   `source_indices`. Append the environment in source order. Keep
   0–2229 and 8926–8931, plus 19261–19263 for methyl only. The tested
   exclusions involve only the ligand graph. No environment atom is
   covalently connected to the ligand.
2. For a ligand with `n` atoms, call
   `msm.structure.get_steric_overlaps(system, list(range(44, n)), "all", structure_index=i, exclude_bonded_within=3, pbc=True, max_witnesses=0, pair_minima=True)`
   on each supplied conformation. Use its position in this series as
   `i`. Preserve the conformation identifier separately.
3. Map the second index back through `source_indices`, the negated
   arm indices and the appended source indices, in that order. Compare
   the minimum heavy ratio and minimum hydrogen distance against
   `*_heavy` and `*_hydrogen`, including both indices and distances.
   The archive uses negative labels for internal arm atoms.

All twelve pairs agreed for methyl 7, 0, 11 and amide 215, 0, 431.
Ratios and distances in nm agreed within 1e-6. Every methyl structure
had 9,121 evaluated pairs and every amide structure had 18,231. None
were unassessed.

| Conformation | Heavy pair | Distance (nm) | Ratio | Pair involving H | Distance (nm) |
| --- | --- | ---: | ---: | --- | ---: |
| Amide 215 | 47, 497 | 0.157681 | 0.508648 | 47, 509 | 0.103216 |
| Methyl 7 | 44, 19261 | 0.257889 | 0.800897 | 47, 509 | 0.157048 |

Including the additional water in amide 215 instead gives 46, 19261 at
0.098727 nm and a ratio of 0.324760. The caller must specify which
waters belong to the comparison.

## Why

An omitted hydrogen, an excluded neighbor and a missing radius have
different effects on coverage. A zero hit count cannot distinguish them.
The [regression checks](../../tests/structure/test_get_steric_overlaps.py)
cover empty and partial domains, periodic distances, exact ties across
tile sizes, changing minima, order, hydrogen filtering and Recorda
reopening. The consumer owns acceptance and interpretation. Independent
reception of the opt-in report remains open.
