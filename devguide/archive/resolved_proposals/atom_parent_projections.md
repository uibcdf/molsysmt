---
summary: Project parent and component columns on the original atom axis without recursive scalar walks.
issue: MolI/molsysmt#819
status: resolved
opened: 2026-12-29
closed: 2026-12-29
verification: measured
area: [get, native, form]
guard: tests/basic/get/test_atom_projections.py::test_per_atom_projections_preserve_state_order_and_missing_values
normative: devguide/native_queries.md
blocked_by: []
supersedes: []
---

# Projecting atom membership on a resident MolSys

## What

[MolSysViewer](https://git.uibcdf.org/MolI/molsysviewer/src/commit/2e86cfac727fff219c62816549c58ae7a18b2fd3/devguide/performance/hp35_sender_20261229.md#where-the-time-goes)
requested six lists after opening HP35. The Python scalar normalization
recursed on each of 1,572,840 integers. Parent projection and chemical
label gathering also inspected nulls individually. The H5MSM read
is timed [separately](h5msm_text_columns.md).

## How

Use the [input and SHA-256](https://git.uibcdf.org/MolI/molsysmt/issues/819)
with MolSysViewer `665d8dbf` fixed. On Ixtlilton, Linux x86-64,
Python 3.14.10, pandas 3.1.1 and NumPy 2.5.5, compare the MolSysMT
source exports `77bb6c10f` (A) and [9c8625639](https://git.uibcdf.org/MolI/molsysmt/commit/9c8625639843ccdc9ae5f2f5db2f957a5487ef1a)
(B). The working files of B were measured before commit.
The common native extension SHA-256 was
`ccc6c90705b87ffd1a0d453fcbbbc0ad92e3221216a751e582ede35831b81fdf`.
Use one numerical thread per library and fresh processes in order
A B B A A B. Inside the open session, after checking 314,568 atoms,
ten structures and one state with reference 0, run the six separate
queries. Retain each list until after timing.

```python
import hashlib, json, resource
from time import perf_counter_ns

import molsysmt as msm
import psutil

fields = ("group_index", "chain_index", "entity_index", "molecule_index",
          "component_index", "component_name")
elapsed, results = {}, {}
process = psutil.Process()
before = process.memory_info().rss
for field in fields:
    start = perf_counter_ns()
    values = msm.get(mol, element="atom", skip_digestion=True, **{field: True})
    elapsed[field] = (perf_counter_ns() - start) / 1e6
    assert type(values) is list and len(values) == 314568
    results[field] = values
print(elapsed, sum(elapsed.values()), (process.memory_info().rss - before) / 2**20,
      resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
for name, values in results.items():
    kind = str if name == "component_name" else int
    assert all(v is None or type(v) is kind for v in values)
payload = json.dumps(results, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
assert hashlib.sha256(payload.encode()).hexdigest() == (
    "c4c8f09717191a19e88ede568b5c28ee8fa3f7cbc74fe358e67a0620491fe2b2"
)
```

| Field | Median A (ms) | Median B (ms) |
| --- | ---: | ---: |
| group_index | 294.82 | 30.62 |
| chain_index | 175.54 | 20.72 |
| entity_index | 292.11 | 30.67 |
| molecule_index | 277.89 | 33.32 |
| component_index | 255.64 | 29.35 |
| component_name | 258.18 | 37.12 |
| Total per process | 1572.01 | 184.05 |

The total is the median of the three sums. Individual totals were
1415.68, 1572.01, 1663.22 ms and 169.38, 193.99, 184.05 ms.
Median retained RSS growth was 29.43 and 27.85 MiB. Median process
peaks were 713.11 and 712.75 MiB. Session loading had already set
each peak. This experiment gives no sender or rendering measurement.

## Why

Bulk integer and string columns already carry their null masks.
The shared scalar pass now recurses only on values that might need it.
The complete atom axis can use validated stored membership directly.
Unknown membership stays excluded from label indexing. Neither
projection chooses a new state, infers a bond nor stores a cache.
These reads have no independent Recorda decision.

## Resolution on 29 December 2026

The guard checks the two state partitions against expected values,
including missing parents, repeated indices, NumPy string inputs,
detached results and single versus grouped queries. All 2,890 selected
get, native, dictionary and adapter tests passed with pytest-receptor.

```bash
python -B -m pytest --receptor=llm -q tests/basic/get tests/native/test_chemical_state_queries.py tests/native/test_chemical_state_field_queries.py tests/native/test_chemical_component_assignments.py tests/native/test_native_queries.py tests/form/molsysmt_ChemicalStates tests/form/molsysmt_ChemicalStatesDict tests/form/molsysmt_Topology tests/form/molsysmt_MolSys tests/basic/test_declarative_access.py -m "not network"
```
