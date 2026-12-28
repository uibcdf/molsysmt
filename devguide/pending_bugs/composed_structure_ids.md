---
summary: Keep source trajectory steps selectable in composed native systems.
issue: MolI/molsysmt#784
status: partial
opened: 2026-12-27
closed:
severity: high
verification: reproduced
area: [basic, form, convert]
guard: tests/form/molsysmt_Structures/test_selected_structure_ids.py::test_187l_selected_structure_ids
normative: devguide/native_queries.md
blocked_by: []
supersedes: []
---

# Selecting source labels in a composed trajectory

## What

[ProteinMT](https://git.uibcdf.org/MolI/proteinmt/issues/1) needs to retain
the source labels of selected structures. In the bundled 187L TPR and TRR
pair the full series read correctly. A request for positions `[2, 0, 2]`
raised a TypeError when the native getter indexed a list with an array.

## How

The [fix](https://git.uibcdf.org/MolI/molsysmt/commit/a8a5fedc22e5b29290a5e102c1af16b9e7e31867)
keeps the trajectory's integer steps through composition. The native
accessors also accept previously stored lists. The public getter returns
`["20", "0", "20"]` and the structure indices remain `[2, 0, 2]`.

```bash
python -m pytest --receptor=llm tests/form/molsysmt_Structures/test_selected_structure_ids.py
```

## Why

The [regression tests](../../tests/form/molsysmt_Structures/test_selected_structure_ids.py)
check the public and native queries, chemical state indices, extraction,
iteration, edits and TRR readback for TRR and XTC inputs. They also check
longer text labels, leading zeros and missing IDs. The
[native contract](../native_queries.md#public-entry-points) distinguishes
stored labels from positions. Confirmation in the ProteinMT study is pending.
