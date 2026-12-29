---
summary: Preserve declared AMBER molecule boundaries on the original atom axis.
issue: MolI/molsysmt#812
status: resolved
opened: 2026-12-28
closed: 2026-12-28
severity: high
verification: measured
area: [form, convert, get, iterator]
guard: tests/form/file_prmtop/test_molecule_partition.py::test_declared_owners_survive_ambiguous_group_labels_and_selection
normative: devguide/forms_and_conversions.md
blocked_by: []
supersedes: []
---

# Retaining AMBER molecule boundaries before selection

## What

[PharmacophoreMT #203](https://git.uibcdf.org/MolI/pharmacophoremt/issues/203)
found that selecting the protein in galectin-3 also selected all 45
atoms of the ligand. In `950998d1e` there were 7,165 native molecules
instead of 7,166. The component indices were already correct. A separate
mixed query passed an unsupported bond inference option to the reader.

## How

Use the unmodified [J. Choutka deposit, v2](https://zenodo.org/records/20086271)
under `REST_trajectories/rest_thiolactose_combined`. The shared input
directory and source SHA-256 appear in [#812](https://git.uibcdf.org/MolI/molsysmt/issues/812).
The DCD SHA-256 is `323d61fa6c3aa3609060c4d5d4a02d714ecae549cadc704611b27401c9628f1e`.

```python
import molsysmt as msm

path = "solvated_system.prmtop"
pair = [path, "rest_thiolactose_combined_10frames.dcd"]
for source in (path, pair):
    s = msm.convert(source, to_form="molsysmt.MolSys")
    assert msm.get(source, n_molecules=True) == 7166
    assert msm.select(s, 'molecule_type=="protein"') == list(range(2230))
    assert msm.select(s, 'group_name=="UNK"') == list(range(2230, 2275))
    assert msm.get(s, element="atom", selection=[2229, 2230, 2274, 2275],
                   molecule_index=True) == [0, 1, 1, 2]
```

The partition from OpenMM 8.6.1 agrees at all 23,767 positions for
both inputs and the native Topology. DCD coordinates agree exactly
over ten structures. Inventory iteration preserved repeated atom
indices, and selected coordinate blocks preserved structures 8 then 1.
The ligand retains type `unknown`. The guard relabels the first solvent
group in the bundled pentalanine PRMTOP and checks every atom's owner.
A second test distinguishes declared blocks from chemical components.

## Why

Projecting only the OpenMM Topology lost the count table. Group-based
inference then attached an unfamiliar neighbor to the polymer. The
[reader](../../../molsysmt/form/openmm_AmberPrmtopFile/_inventory.py)
uses the parsed source table before extraction and records the membership
source with Recorda. Invalid tables fail even outside a selection.
Ordinary inference remains available when the table is absent. Chain
labels, graph connectivity and formal charge do not determine this axis.

## Resolution on 28 December 2026

[Implementation](https://git.uibcdf.org/MolI/molsysmt/commit/99a04f7bb16b9b2eecc7a5d77d2a683f0923dcc2).
[PharmacophoreMT confirmed](https://git.uibcdf.org/MolI/molsysmt/issues/812#issuecomment-21284)
the result on MolSysMT `d02ab6243` with the original deposit. All 7,166 molecule memberships matched with PRMTOP alone and with the DCD. The 2,230 protein atoms and 45 ligand atoms were disjoint. The original ten-structure observations and geometry table were byte-identical.
