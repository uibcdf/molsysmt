---
summary: Preserve native temperature and energy series when joining selected structures.
issue: MolI/molsysmt#780
status: resolved
opened: 2026-12-26
closed: 2026-12-30
severity: high
verification: reproduced
area: [basic, form, dynamics]
guard: tests/basic/concatenate_structures/test_structure_series.py::test_one_structure_observable_matches_native_append
normative: devguide/recorda_provenance.md
blocked_by: []
supersedes: []
---

# Joining selected endpoint observables

## What

[MembraneMT](https://git.uibcdf.org/MolI/molsysmt/issues/780) supplied
two one-structure inputs. Generic concatenation rejected the second
potential energy vector while native append retained both values.
Temperature and kinetic energy reached the same scalar-only validation.
This prevents assembling trajectories of bounded integration endpoints.

## How

The [fix](https://git.uibcdf.org/MolI/molsysmt/commit/e1889eded63b83d966a3fe8a600b5a1f4fd52c5c)
sets the existing `structure_series` context on the three append adapters
for Structures, StructuresDict and MolSys. Generic and native validation
now agree on compatible units, rank and length. Scalar engine arguments
keep their own rules. [Recorda](../../recorda_provenance.md#joining-structure-series)
can distinguish a selected series from a retained series.

```bash
python -m pytest --receptor=llm tests/basic/concatenate_structures/test_structure_series.py tests/molecular_dynamics/test_run_steps.py
```

## Why

The original failure reproduced through all three adapters. The
[regressions](../../../tests/basic/concatenate_structures/test_structure_series.py)
check input independence, strict alignment, repeated indices and rejected
matrices. [OpenMM Reference](../../../tests/molecular_dynamics/test_run_steps.py)
provides two endpoints from the same periodic context. Positions, velocities,
boxes, times and both energies agree with the individual results. The
[shared receipt](../../release_1_0_status.md#coordinate-forms-and-structure-series-on-26-december-2026)
contains the failing and passing controls. [MembraneMT confirmed](https://git.uibcdf.org/MolI/molsysmt/issues/780#issuecomment-17170)
the two single observations and 13 endpoints from six stages.
Coordinates, velocities, box, time and both energies matched native
strict append element by element.

## Resolution

The regression joins two single-structure vectors with distinct values and checks their order, units and coordinates against strict native append across the three adapters. Scalar validation would reject the second vector before that comparison.

The [30 December checks](../../release_1_0_status.md#source-and-consumer-follow-up-on-30-december-2026)
passed with the consumer confirmation above.
