---
summary: Report the minimum atom distance per mapped group pair within a neighborhood.
issue: MolI/molsysmt#797
status: resolved
opened: 2026-12-27
closed: 2026-12-27
verification: measured
area: [structure]
guard: tests/structure/get_group_contacts/test_get_group_contacts.py::test_trp_cage_minima_match_independent_minimum_distance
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

Share a sparse contact reduction with [group counts](../../pending_proposals/group_contact_counts.md).
Preserve the original group axes and both roles, count distinct atom contacts
and retain each minimum and its source atom witness. Define tie handling in
source indices and test reversal, overlap, missing membership, periodic
images, repeated structures and empty rows against individual minima. Keep the
existing binary contact projection stable. The documentation correction alone
does not implement the missing reduction.

## Provider check on 27 December 2026

Provider source [e2b770a25](https://git.uibcdf.org/MolI/molsysmt/commit/e2b770a25c2fda4046b6e40f2cee894afaeb4d78).

The original `get_neighbors` call now returns group labels
`[[[4, 15]], [], [[4, 15]]]` and three distance vectors in nm.
The first and third contain 0.37454534 to eight decimal places.
The second is empty. The middle minimum of 0.54195349 nm is outside
the inclusive threshold.

```python
pairs, distances = msm.structure.get_neighbors(molsys, **axes, **options)
report = msm.structure.get_group_contacts(molsys, **axes, threshold="4 angstroms")
assert [r["group_pairs"].tolist() for r in report["structures"]] == pairs
```

The first atom pair sorted by distance and then by the two source atom
indices gives each minimum. The [count operation](../../pending_proposals/group_contact_counts.md)
owns the [Recorda boundary](../../recorda_provenance.md). A native cell search
produces one sparse list per structure. The reduction budgets its workspace
and accumulated results. It leaves the full distance matrix out of this
path, including for exact coincidence at a zero cutoff. The
[contract](../../../docs/content/user/tools/structure/distance_family.md#contacts-between-groups)
covers the threshold mode on a shared source and structure axis.

## Reception on 27 December 2026

[ProteinMT confirmed](https://git.uibcdf.org/MolI/molsysmt/issues/797#issuecomment-19379)
the original comparison on isolated `5a481668f`. For [1, 2, 1] the two hits
retain atoms 78 and 248. The middle row is empty and an independent query
gives 0.54195349 nm. The guard compares both routes with the independent
minimum and checks the empty structure in place. The ProteinMT integration
was a local study with 11 passing tests. Reception of the related counts
by ElastNetMT remains independent.
