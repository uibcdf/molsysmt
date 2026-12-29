---
summary: Distinguish the least-squares objective from the native CPU unit-quaternion solver.
issue: MolI/molsysmt#815
status: resolved
opened: 2026-12-28
closed: 2026-12-29
severity: medium
verification: measured
area: [structure, documentation]
guard: tests/structure/fit/test_solver_provenance.py::test_cpu_fit_solver_provenance
normative: devguide/recorda_provenance.md
blocked_by: []
supersedes: []
---

# Identifying the native solver used for rigid superposition

## What

[AlloMT #71](https://git.uibcdf.org/MolI/allomt/issues/71) found a
credit mismatch in `950998d1e`. The public fit described a Kabsch
algorithm. AlloMT needed the method actually used for 1,800 structures
and a single 96-atom reference. The numerical fit succeeded.

## How

The guard traces both calls into the real Rust extension. A single
structure uses the paired kernel and three structures use the
single-reference kernel. Both recover the known reference to within
1e-12 nm, leave the inputs intact and identify the same objective and
solver in a reopened Recorda journal. The test also checks both DOI references in the public method.
The trace detects dispatch changes.
Review changes inside either Rust kernel against the method name.

A separate synthetic check reproduced the requested shape on Linux with
Python 3.14. It used 96 standard normal triples from NumPy's
`default_rng(815)`, rotated them about z by `0.023 * i` radians and
translated them by `(sin(a), cos(a), cos(a) - sin(a))` nm for each angle
`a`. Both selections were `"all"` with `use_gpu=False`, `parallel=False`
and `num_threads=1`. One native call received shapes `(1800, 96, 3)`
and `(96, 3)` and a thread count of one. The largest absolute coordinate
error was 7.99e-15 nm. The original PDZ2 data remain with AlloMT.

## Why

A least-squares objective admits several solvers. Both
[CPU kernels](../../../rust/src/rmsd.rs) call `superposition_of`.
It obtains a unit quaternion from the eigenvector for the largest
eigenvalue of a symmetric 4 × 4 matrix. See [Horn (1987)](https://doi.org/10.1364/JOSAA.4.000629)
and [Kearsley (1989)](https://doi.org/10.1107/S0108767388010128).
The scalar minimum uses the eigenvalue. Ordinary RMSD skips fitting.

## Resolution on 29 December 2026

[Implementation](https://git.uibcdf.org/MolI/molsysmt/commit/62fad61f3e00a2266c5f8c5661ed5b0fc086f016)
corrects the API, tutorials and MolSysViewer add-on descriptions.
Recorda records the objective and solver separately in `fit_method`.
The numerical implementation and automatic attribution remain unchanged.
Coordinate solver changes with AlloMT so it can update its Ackredit record.
