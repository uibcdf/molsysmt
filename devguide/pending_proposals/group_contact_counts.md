---
summary: Count distinct atomic contacts per group pair in sparse output.
issue: MolI/molsysmt#790
status: partial
opened: 2026-12-27
closed:
verification: measured
area: [structure]
guard: tests/structure/get_group_contacts/test_get_group_contacts.py::test_contacts_match_explicit_pair_enumeration
normative:
blocked_by: []
supersedes: []
---

# Counting contributing atom pairs per group pair

## What

Requested by [ElastNetMT #10](https://git.uibcdf.org/MolI/elastnetmt/issues/10).

ElastNetMT needs multiplicity for a spring model. BindingMT can also use the
contributing source atom pairs. The current binary group projection
intentionally collapses multiplicity.

## How

Run from MolSysMT `d39313d85` with Linux and Python 3.14.10.

```python
import molsysmt as msm

molsys = msm.build.build_peptide("AlaValPro", engine="MolSysMT")
args = dict(selection=[0], selection_2=[10, 11, 12], threshold="10 nm", pbc=False)
for axis in ["atom", "group"]:
    print(msm.structure.get_contacts(
        molsys, **args, output_type="sorted pairs", output_indices=axis
    ))
offsets, targets, distances = msm.structure.get_neighbors(molsys, **args, output_type="csr")
print(offsets, targets)
```

The three atom pairs project to a single group pair [0, 1]. The neighbor
offsets [0, 3] and target positions [0, 1, 2] refer to the supplied
selections. Map them to source atoms before grouping. The large cutoff
deliberately makes every selected pair a contact.

## Why

Reuse the bounded neighbor search. Keep the existing presence projection
stable. A sparse count should retain structure order and repeats, and
optionally list contributing source pairs. Orient two selections by side. In
one population count unordered inter-group pairs once. Specify overlapping
selections, self-pairs, duplicates, absent owners, same-group contacts and
empty output. Test the inclusive boundary across PBC, equivalent units and
atom permutations. Leave spring weights and interface interpretation to
consumers.

## Provider check on 27 December 2026

Provider source [e2b770a25](https://git.uibcdf.org/MolI/molsysmt/commit/e2b770a25c2fda4046b6e40f2cee894afaeb4d78).

Use the same peptide and arguments as above.

```python
report = msm.structure.get_group_contacts(molsys, **args, include_atom_pairs=True)
row = report["structures"][0]
assert row["group_pairs"].tolist() == [[0, 1]]
assert row["counts"].tolist() == [3]
start, stop = row["atom_pair_offsets"][:2]
assert sorted(row["atom_pairs"][start:stop].tolist()) == [[0, 10], [0, 11], [0, 12]]
```

The answer uses the [shared group reduction](../archive/resolved_proposals/group_minimum_distances.md).
The source atom labels survive permutations. A single population owns
unordered pairs once, while two populations preserve both roles. Each
side discards repeated indices. With overlap both directions can occur.
All same-group pairs are outside this reduction. Membership gaps appear
in `unassigned_atom_indices` under A and B. The [tests](../../tests/structure/get_group_contacts/test_get_group_contacts.py)
compare these counts and all contributors with explicit enumeration,
including an exact periodic boundary and equivalent units. Existing binary
projection remains unchanged. [Recorda](../recorda_provenance.md) captures
the effective axes and totals.

On the RCSB mmCIF inputs for 2DG3 and 1FKB, choose alternate A when
available and take structure 0. Select amino acids in label chain A and
RAP in B, excluding H and D on both sides. At 4.5 Å without PBC, 2DG3
gave 188 atom contacts and 1FKB gave 190. Both gave 14 group pairs. All
contributing source pairs matched direct Cartesian enumeration. The
per-group minima agreed within 1e-12 nm. The [shared receipt](../shared_development_data.md)
holds both inputs, digests and the offline replay. Pending reception
concerns reuse in ElastNetMT.
