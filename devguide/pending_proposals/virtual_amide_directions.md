---
summary: Return mapped virtual amide directions without placing atoms.
issue: MolI/molsysmt#793
status: open
opened: 2026-12-27
closed:
verification: measured
area: [structure, chemical_states]
guard:
normative:
blocked_by: []
supersedes: []
---

# Distinguishing observed and virtual backbone amide directions

## What

Requested by [ElastNetMT #10](https://git.uibcdf.org/MolI/elastnetmt/issues/10).

An orientation estimate for an eligible peptide nitrogen must preserve the
original graph and avoid making a claim about hydrogen occupancy. The
[hydrogen-bond site
operation](../../molsysmt/interactions/hbonds/get_hbond_site_directions.py)
uses an indexed H for donor geometry.

## How

Run from MolSysMT `d39313d85` with Linux and Python 3.14.10.

```python
import molsysmt as msm

molsys = msm.build.build_peptide("AlaValPro", engine="MolSysMT")
result = msm.build.assess_peptide_junctions(molsys, [(0, 1), (1, 2)])
print(result["atom_quartets"])
```

The two Cα–C–N–Cα quartets were [2, 8, 10, 12] and [12, 24, 26, 36]. The last
contains a proline nitrogen. A geometrically available quartet cannot alone
establish amide eligibility.

## Why

Use [observed peptide links](observed_peptide_links.md) or explicit mapped
junctions. Declare the placement rule. For the requested bisector, normalize
both minimum-image N-to-anchor vectors separately before taking the negative
normalized sum. Check missing and cancelling vectors, proline, uncertain
protonation, measured H, rigid motions and units. Keep the three outcomes
observed, virtual and unavailable. Do not add an atom or change state. Mode
derivatives belong in ElastNetMT.

The proposed operation and its Recorda coverage remain pending.
