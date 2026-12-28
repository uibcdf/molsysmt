---
summary: Count distinct atomic contacts per group pair in sparse output.
issue: MolI/molsysmt#790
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

The proposed operation and its Recorda coverage remain pending.
