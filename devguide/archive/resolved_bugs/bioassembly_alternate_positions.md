---
summary: Transform every alternate observation into its assembly copy's coordinate frame.
issue: MolI/molsysmt#800
status: resolved
opened: 2026-12-27
closed: 2026-12-27
severity: high
verification: reproduced
area: [build, structures]
guard: tests/build/make_bioassembly/test_structure_selection.py::test_assembly_moves_alternate_observations_before_resolution
normative: devguide/forms_and_conversions.md
blocked_by: []
supersedes: []
---

# Alternate coordinates in biological assemblies

## What

[BindingMT #100](https://git.uibcdf.org/MolI/bindingmt/issues/100)
reported a change in ligand placement after choosing a recorded location.
On `ccb283a49` the primary coordinates followed the assembly operation.
Alternate observations on copies still pointed to the asymmetric unit.
Selecting the sole A observation in chain I of 7QC5 moved 21 heavy atoms
by an unfitted RMSD of 3.56514037 Å. Chain C stayed in place.

## How

Use [the original input and public reproducer](https://git.uibcdf.org/MolI/molsysmt/issues/800)
with SHA-256 `2c0ccff7b2aec4548b7d441526bd413094e402a9a17e6b6130288dfffa989251`.
On Ixtlilton the file is `openplbind-7qc5-20261227/7QC5.cif` under
BindingMT's shared local data. The [offline regression](../../../tests/build/make_bioassembly/test_structure_selection.py)
also covers a partial chain selection, a non-symmetric rotation, mixed
length units, translation and repeated structures.

```bash
python -m pytest --receptor=llm tests/build/make_bioassembly/test_structure_selection.py
```

Before the fix the synthetic first generated observation contained
[2, 6, 5] Å instead of [4, 22, 35] Å. After the fix, all 344 alternate
positions on 214 output sites agreed with the reported operator applied
to the mapped source within 1e-12 nm. IDs, labels, B factors and occupancy
agreed. Resolving by occupancy, A or B wherever present gave zero maximum
coordinate difference between the two orders. Both ligand RMSDs were zero.
Recorda recovered the same position count.

## Why

The primary coordinate rotations and translations only edit the primary
array. Apply the operation once to every sparse coordinate on the owned
copy before merging it. Keep source data and copy correspondence intact.
The change is scoped to native assembly construction. BindingMT can repeat
its two orders on the published revision.

## Resolution

[b003b8a3f](https://git.uibcdf.org/MolI/molsysmt/commit/b003b8a3fbe3b3ee0881f94d4a059e4092dcc3e8)
applies each transform to the matching alternate positions on its copy.
The regression compares transformed observations by atom map before
resolution and compares both orders of operations. It fails when only
the primary coordinates move.

[BindingMT confirmed the repair](https://git.uibcdf.org/MolI/molsysmt/issues/800#issuecomment-19275)
on the exported source. All 4,140 output positions agreed exactly for the
three choices on 7QC5, both ligand RMSDs were zero and the four placements
reproduced the previous measurement summary byte for byte.
