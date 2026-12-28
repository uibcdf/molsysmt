---
summary: Preserve separate molecule indices for adjacent whole lipids in GRO.
issue: MolI/molsysmt#804
status: partial
opened: 2026-12-27
closed:
verification: measured
area: [form, convert, get, iterator]
guard: tests/form/file_gro/test_lipid_membership.py::test_known_lipids_keep_separate_molecule_indices
normative:
blocked_by: []
supersedes: []
---

# Inferring whole lipid molecules from a GRO inventory

## What

[MembraneMT reported](https://git.uibcdf.org/MolI/molsysmt/issues/804)
that 128 consecutive POPC groups became one molecule in the native GRO
route. Disabling bond inference also left molecule indices unavailable.
The TOP for the same system assigns distinct indices to the 128 lipids
and to each of the 5,120 waters.

## How

[The provider change](https://git.uibcdf.org/MolI/molsysmt/commit/a55951533de1b6beeec86fb2fad91ad1e18c829c)
reconstructs stable membership before selecting atoms. The native rule
requires both the lipid type and a reviewed whole-lipid name. See
[GRO ownership](../forms_and_conversions.md#gro-bridge-ownership-and-selected-axes)
and [Recorda](../recorda_provenance.md). The native path and handler
support the same group query.

```python
import molsysmt as msm

path = "step7_11.gro"
owners = msm.get(path, element="group", molecule_index=True)
assert owners == list(range(5248))
system = msm.convert(path, to_form="molsysmt.MolSys", get_missing_bonds=False)
assert msm.get(system, element="group", molecule_index=True) == owners
assert [int(i) for block in msm.Iterator(
    path, element="group", molecule_index=True, chunk=99
) for i in block] == owners
```

Use the [shared inputs and replay](../shared_development_data.md)
under `qualification/gro-804-20261227-a55951533`. The three input files
come from [Josef Melcr's POPC simulation](https://doi.org/10.5281/zenodo.153944).
The replay checks all atom names, atom-to-group and group-to-molecule
indices, group names and unordered bond pairs against the TOP. It also
reopens the conversion record for both bond policies.

## Why

Stable ownership must survive a change of bond policy. A chain or an
entity can contain several copies. An unrecognized lipid fragment alone
does not justify a new molecule. Explicit memberships survive partial
completion. See the [native controls](../../tests/native/test_lipid_membership.py).

The same comparison revealed ten extra N–H pairs within POPC groups.
The previous generic 0.2 nm search admitted distances of 0.19387 to
0.19953 nm. The lipid N–C reference is 0.151 nm for NTL–CTL2 and NTL–CTL5
in the deposited CHARMM36 include. The 512 observed N–C lengths span
0.14060 to 0.16067 nm. The N–H heuristic uses the existing 0.101 nm
reference. With the 0.020 nm allowance the respective limits are
0.171 and 0.121 nm, subject to the search radius. See the
[pair controls](../../tests/build/get_missing_bonds/test_lipid_candidates.py).

All 27,264 inferred pairs agree with the explicit TOP on this entry.
GRO connectivity remains partial. Use the TOP for authoritative bonds.
MembraneMT still needs to confirm the provider revision in its own workflow.
