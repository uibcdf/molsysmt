---
summary: Match integer ID operands consistently in native equality and membership.
issue: MolI/molsysmt#808
status: partial
opened: 2026-12-28
closed:
severity: high
verification: measured
area: [select, get]
guard: tests/basic/select/test_identifier_membership.py::test_membership_matches_exact_labels
normative: devguide/native_queries.md
blocked_by: []
supersedes: []
---

# Matching ID labels in native selections

## What

[PharmacophoreMT #194](https://git.uibcdf.org/MolI/pharmacophoremt/issues/194)
caught an empty selection while changing alternate coordinates in 4W59.
On `950998d1e`, group ID 106 selected eight atoms through scalar equality
and none through membership of an integer list. IDs 106 through 114 in
chain A returned zero atoms with integers and 59 with string labels.

## How

Use the [deposited CIF](https://files.rcsb.org/download/4W59.cif) with
SHA-256 `68f2201175011369f351763125d4451ecc9f2ffa17e2b3572d80a79b7c3ad2c0`.

```python
import molsysmt as msm

system = msm.convert("4W59.cif", to_form="molsysmt.MolSys")
prefix = 'chain_id=="A" and group_type=="amino acid" and '
for labels, count in [([106], 8), (list(range(106, 115)), 59)]:
    atoms = msm.select(system, prefix + f"group_id in {labels}")
    strings = list(map(str, labels))
    assert len(atoms) == count
    assert atoms == msm.select(system, prefix + f"group_id in {strings}")
assert msm.select(system, prefix + "group_id == 106") == msm.select(
    system, prefix + 'group_id in ["106"]')
```

Both ordered axes agree after the correction. The automated guard uses
small resident inventories and covers signed labels, repeated IDs across
chains, leading zeros, insertion codes, bond labels, external variables,
atom-free groups and a reopened Recorda selection axis.

## Why

The previous path converted a whole ID column for scalar comparisons
and left membership operands untouched. This could also merge distinct
labels in an all-numeric inventory. The [query contract](../native_queries.md)
now normalizes integer operands for equality and membership. Only ordering
uses a separate numeric view. Consumer confirmation of the alternate
coordinate check is pending.
