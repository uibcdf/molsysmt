---
summary: Report the minimum atom distance per mapped group pair within a neighborhood.
issue: MolI/molsysmt#797
status: open
opened: 2026-12-27
closed:
verification: measured
area: [structure]
guard:
normative:
blocked_by: []
supersedes: []
---

# Measuring minimum distances for contacting group pairs

## What

Requested by [ProteinMT #1](https://git.uibcdf.org/MolI/proteinmt/issues/1).

The public documentation advertised group indices on neighbor pairs. The
provider routes pair output through an atom distance operation which rejects
this mode. ProteinMT already uses the binary projection.

## How

Run from MolSysMT `0df47e273` with Linux and Python 3.14.10.

```python
import molsysmt as msm

molsys = msm.convert(msm.systems["Trp-Cage"]["1l2y.pdb"], get_missing_bonds=True)
a, b = msm.get(molsys, element="group", selection=[4,15], atom_index=True, get_missing_bonds=False)
axes = dict(selection=a, selection_2=b, structure_indices=[1,2,1], pbc=False)
options = dict(threshold="4 angstroms", output_type="pairs", output_indices="group")
print(msm.structure.get_contacts(molsys, **axes, **options))
_, d = msm.structure.get_minimum_distances(molsys, **axes)
print(msm.pyunitwizard.get_value(d, to_unit="nm"))
try:
    print(msm.structure.get_neighbors(molsys, **axes, **options))
except Exception as error:
    print(type(error).__name__)
```

Groups 4 and 15 of Trp-Cage contacted in the first and third requested rows.
The three minimum distances were 0.37454534, 0.54195349 and 0.37454534 nm. The
last call raised NotImplementedMethodError. For a single pair of groups the
separate minimum operation reproduces the required values. For multiple groups
it would instead collapse the two entire populations.

## Why

Share a sparse contact reduction with [group counts](group_contact_counts.md).
Preserve the original group axes and both roles, count distinct atom contacts
and retain each minimum and its source atom witness. Define tie handling in
source indices and test reversal, overlap, missing membership, periodic
images, repeated structures and empty rows against individual minima. Keep the
existing binary contact projection stable. The documentation correction alone
does not implement the missing reduction.

The proposed operation and its Recorda coverage remain pending.
