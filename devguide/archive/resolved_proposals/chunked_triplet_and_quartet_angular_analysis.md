---
summary: Bound native triplet and quartet angular analysis with chunked execution
issue: uibcdf/molsysmt#667
status: resolved
opened: 2026-11-09
closed: 2026-12-31
verification: inspected
area: [structure, performance]
guard: tests/heavy/test_angular_geometry.py::test_trusted_projection_closes_input_even_on_interrupted_blocks
normative:
blocked_by: []
supersedes: []
---

# Chunked native angular observations

**Scope:** Post-1.0 follow-up, not another pre-1.0 acceptance exit.

## What

get_angles and the explicit-quartet get_dihedral_angles path currently gather
all requested participating coordinates and return a complete resident array.
The source-inspected limitation is explicit in native/GUI documentation. A
fifty-row frontend page does not bound that native calculation. No unsafe
large-system stress run or measured universal failure is claimed.

## How

Reuse ChunkedExecutor and existing Rust kernels at the native scientific owner.
Keep structure order/repetitions, global tuple indices, roles, row-vector boxes,
native undefined observations and application-owned angle units. Admit resource
and work requirements before expensive materialization. Receive empty axes,
chunk boundaries and persistent-output lifetime as in other geometry APIs.
Do not add a GUI-local scientific implementation, competing result store,
placeholder public API, new detector or format.

## Why

The immediate related consumer is MolSysViewer's #421 explicit angular tasks;
Python clients also benefit from general native tools. The native geometry
operations retain the eager path and can also process coordinate blocks.

## Acceptance criteria

Compare analytic and native-path results across ordinary/trusted calls,
nondefault units, nonconsecutive/repeated structures, tuple order/repetition,
zero/undefined observations, PBC and chunk boundaries. Measure input delivery,
numeric work, output/RSS and cleanup under enforced conservative resource
limits. Keep caller/object overhead and installed/platform claims separate.
Large-scale performance claims require their own evidence. There is no
commitment to a new dependency, schema or pre-1.0 scope expansion.

## Evidence reviewed on 26 December 2026

[Implementation 603a50171](https://git.uibcdf.org/MolI/molsysmt/commit/603a50171)
and the [geometry tests](../../../tests/heavy/test_angular_geometry.py) cover
explicit triplets and quartets on MolSys and H5MSM. With eight structures
per block, the [measurements](../../../devtools/data/angular_geometry_memory_20261202.json)
show fixed coordinate blocks for 64 and 512 structures. The full result
still grows with the output axis. The [engineering audit](../../release_1_0_status.md#engineering-audit-on-26-december-2026)
includes a fresh focused run in `angles.xml`. Compare the remaining criteria
above with that evidence when reviewing [Forgejo #74](https://git.uibcdf.org/MolI/molsysmt/issues/74)
for closure. These measurements cover the specific workloads recorded.

## Interruption and trusted calls on 26 December 2026

The [angular controls](../../../tests/heavy/test_angular_geometry.py) now
interrupt the second Rust triplet and quartet block while retaining the
exception traceback. The HDF5 open file count returns to the starting
value before releasing the traceback. Reopening the same source with
validated indices and trusted delegation reproduces the ordinary result,
including repeated tuples and structures. These checks cover both resident
and H5MSM inputs. Together with the analytic periodic and nonperiodic
cases and [measured memory](../../../devtools/data/angular_geometry_memory_20261202.json),
the bounded CPU scope of [#74](https://git.uibcdf.org/MolI/molsysmt/issues/74)
is ready for owner review. This evidence leaves GPU and other providers
outside the measured scope.

## Resolution on 31 December 2026

Accepted the measured CPU scope of [#74](https://git.uibcdf.org/MolI/molsysmt/issues/74). The control reopens H5MSM after interruption. The resident result still grows with the selected output.
The focused Linux/Python 3.14 replay passed the provider regression tests.
