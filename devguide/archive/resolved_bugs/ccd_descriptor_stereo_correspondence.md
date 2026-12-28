---
summary: Complete assessed CCD atom stereo declarations for strict graph correspondence.
issue: MolI/molsysmt#777
status: resolved
opened: 2026-12-26
closed: 2026-12-27
severity: medium
verification: reproduced
area: [physchem, chemical_states]
guard: tests/physchem/test_ccd_reference_chemistry.py::test_strict_aromatic_correspondence_uses_a_declared_copy_and_bounded_receipts
normative:
blocked_by: []
supersedes: []
---

# Strict correspondence on assessed CCD descriptors

BindingMT reported [#777](https://git.uibcdf.org/MolI/molsysmt/issues/777)
while reopening the 7U2Z ligand in MolI/bindingmt#100. The consumer confirmed the published revision.

## What

The original L7C component dated 2022-04-22 has SHA-256
`f022d1fec1d7a1353a330f33c7185da281bd38cfff4a5dfc6df598bd7a04d921`.
With the original bytes in the working directory, the following failed on
the source preceding the correction. Both the coordinate-free template
and the fixed ligand lacked 24 declarations. Only C6, index 15, carried R.

```python
from pathlib import Path
import molsysmt as msm

definition = msm.physchem.get_chemical_template(
    "L7C", source=Path("L7C.cif").read_bytes(), descriptor_program="CACTVS",
    method="ccd_canonical_descriptor", hydrogen_policy="stored_counts")
assert definition["report"]["status"] == "constructed"
template = definition["template"]
msm.chemical_states.get_atom_correspondences(template, max_matches=256)
```

## How

The [descriptor interpreter](../../../molsysmt/_private/ccd_descriptor.py)
checked potential sites and all compatible graph maps. The
[constructor](../../../molsysmt/_private/chemical_reference_template.py)
previously stored nulls for atoms with no CIP assignment. It now emits
`unspecified` for those atoms only after a successful canonical assessment.
An unresolved potential site, table-only input or conflicting map cannot
trigger completion. The operation never uses a pose to infer stereo.

L7C has a second, independent representation issue. The CCD supplies 12
integer orders on declared aromatic bonds. Direct comparison still refuses
an implicit change of order. Use the explicit normalization step on each
partner before strict comparison. For a previously prepared ligand, first
apply the assessed template by its checked one-to-one atom map as described
in the [recipe](../../../docs/content/user/cookbook/applying_chemical_templates.md).

```python
projection = msm.physchem.normalize_aromatic_bond_orders(template)
assert len(projection["report"]["changed_bond_indices"]) == 12
checked = msm.chemical_states.get_atom_correspondences(
    projection["molecular_system"], max_matches=256)
assert checked["search_complete"]
assert checked["atom_correspondences"].tolist() == [[[i, i] for i in range(25)]]
```

## Why

A missing declaration prevents certification of a minimum over symmetry
maps. Treating every null as a resolved assignment would also affect
unresolved stereocenters. The strict matcher remains unchanged.
The [regressions](../../../tests/physchem/test_ccd_reference_chemistry.py)
cover both hydrogen policies, unassigned tetrahedral and double-bond sites,
symmetry, explicit normalization and Recorda evidence. The shared L7C replay
checks exact positions before and after H5MSM and one identity in each
case. The choice of receptor frame and pose scoring stays with BindingMT.

## Reception on 27 December 2026

[BindingMT confirmed](https://git.uibcdf.org/MolI/molsysmt/issues/777#issuecomment-19367)
the fix on [95e83a3a9](https://git.uibcdf.org/MolI/molsysmt/commit/95e83a3a98ce3a858d89de9eba68b28bde08aaed)
and `5a481668f`. On 7U2Z the template, fixed ligand and H5MSM readback each
retain C6 R and 24 explicit unspecified sites. After explicit normalization
only the identity maps all 25 heavy atoms. The guard checks correspondence
after normalization and verifies that the original graph remains unchanged.
