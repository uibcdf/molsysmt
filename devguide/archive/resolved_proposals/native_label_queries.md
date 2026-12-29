---
summary: Reduce repeated scalar conversion when reading ordered native atom and parent labels.
issue: MolI/molsysmt#810
status: resolved
opened: 2026-12-28
closed: 2026-12-28
verification: measured
area: [get, form]
guard: tests/basic/get/test_nullable_ids.py::test_atom_identity_columns_follow_parent_keys_and_selection
normative: devguide/native_queries.md
blocked_by: []
supersedes: []
---

# Reading ordered atom identities during session recovery

## What

[MolSysViewer](https://git.uibcdf.org/MolI/molsysviewer/src/commit/68bdd4aa3769e1a4e84262cb1e2d0e951088d55e/devguide/performance/startup_20261228.md#ordered)
computes two identities from the same supported atom query during
recovery. Parent labels and normalized IDs incurred a Python conversion
for every occurrence. Keeping both identity checks protects the session.

## How

[PR #811](https://git.uibcdf.org/MolI/molsysmt/pulls/811) integrated in
[d02ab6243](https://git.uibcdf.org/MolI/molsysmt/commit/d02ab62439887324cf07e7f36104a3471e9318c2).
The consumer measured two ordered queries on 104,856 and 314,568 atoms
at 0.814 to 0.124 s and 2.465 to 0.369 s respectively. Whole Python
recovery took 6.238 to 5.477 s and 11.598 to 9.430 s. These measurements
cover the consumer's alternating trials on the patch. They are separate
from the [H5MSM reader](https://git.uibcdf.org/MolI/molsysmt/issues/806).

```bash
python -B -m pytest --receptor=llm -q tests/basic/get/test_nullable_ids.py \
  tests/basic/get/test_native_scalar_delivery.py \
  tests/basic/select/test_identifier_membership.py \
  tests/form/file_prmtop/test_molecule_partition.py
```

The first three files passed 151 cases on an isolated combined tree.
All 167 checks including AMBER membership passed on the integrated
revision. The guard exercises nullable labels, reversed parent table
keys, independent chain indices, leading zeros and repeated selections.

## Why

Keep the parent lookup keyed by the original table index. Pandas
StringDtype supplies its own null mask, and an already normalized list
of Python strings and None can be copied directly. Mixed values and
NUL padding retain the original conversion. No second reader or
persistent identity cache is needed in the consumer.
