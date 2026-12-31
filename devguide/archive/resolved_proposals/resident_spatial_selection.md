---
summary: Reduce the cost of small spatial selections over a resident MolSys.
issue: MolI/molsysmt#829
status: resolved
opened: 2026-12-31
closed: 2026-12-31
verification: measured
area: [selection, structure, performance]
guard: tests/basic/select/test_resident_spatial.py
normative:
blocked_by: []
supersedes: []
---

# Resident spatial selection

## What

[MolSysViewer](https://git.uibcdf.org/MolI/molsysviewer/issues/438)
evaluates a local structure index on an already loaded region. During
navigation, exceeding its 25 ms budget freezes the region. The limit
belongs to the application.

## How

`e94d746fe` resolves simple bounds on the native atom axis and
reuses validated coordinates in the small dense contact path.
The [selection guard](../../../tests/basic/select/test_resident_spatial.py)
checks equality at the cutoff, nm and angstrom, different local structure
indices, periodic images, unchanged input and the selected axis after
Recorda reopening. The [contact guard](../../../tests/structure/get_contacts/test_dense_endpoints.py)
checks independent endpoint indices, repetitions, triclinic images and
one read per endpoint.

## Why

The issue's pentalanine recipe selected source positions
`[0, 8, 3, 25, 100, 500, 1000, 1500, 2500, 3500]`. The expression
`atom_index > 0 within 0.45 nm without pbc of atom_index==0`
uses indices local to that subset. All 180 Python comparisons agreed
with direct distances. The three warmed process medians fell from
10.39–12.43 to 3.78–3.83 ms. First calls still took 81–85 ms.

## Resolution

Accepted the measured improvement for the running kernel.
[MolSysViewer's preparation and controls](https://git.uibcdf.org/MolI/molsysviewer/src/commit/2dc264c25f78db955454b12ede53a2cbd988e68f/devguide/performance/navigation_recovery_20261231.md#p4-default-budget)
use the immediate parent `43e4921f6` and `e94d746fe` on one runtime
and one compiled extension. A query prepares the region before enabling
dynamic mode. Timings are the instrumented kernel evaluations in ms,
including both initial observations at index 0. A dash denotes no
evaluation after freezing. The remaining navigation inputs include
cache hits.

| Trial | 0 | 1 | 2 | 9 | 8 |
| --- | --- | --- | --- | --- | --- |
| base1 | 10.74, 20.66 | 23.18 | 20.58 | 30.63 | — |
| fast1 | 4.66, 9.12 | 7.06 | 9.19 | 9.45 | 9.50 |
| fast2 | 4.64, 9.15 | 5.99 | 9.53 | 5.79 | 9.23 |
| base2 | 12.01, 23.35 | 23.38 | 20.92 | 15.57 | 15.60 |
| base3 | 12.55, 16.15 | 27.47 | — | — | — |
| fast3 | 4.51, 5.56 | 9.92 | 9.01 | 7.45 | 8.91 |

The earlier version froze in two kernels. All 306 inputs on the new
version stayed dynamic. Another 102 inputs on MolSysViewer `c8b9d592`
stayed dynamic with a maximum of 16.00 ms. We compared the atom lists
from the kernel, scene and component with direct distances at every
dynamic step. These development timings do not bound a cold query
or establish final installed-pair readiness.

## Provenance

Linux x86-64 on Ixtlilton, Python 3.14.10, JupyterLab, 31 December
2026. The shared directory under `molsysviewer/local_data/qualification/pre-1.0/2026-12-31-navigation-recovery/`
holds the runtime and module hashes. We verified all 336 entries
in `SHA256SUMS`, SHA-256
`a3d42a9780069860ebb13e32ac8bd13b6088c23fe409a650f302f07934d405c2`.
Read the last row's kernel records in each trial's
`trajectory-timing.json` for the cumulative series.
