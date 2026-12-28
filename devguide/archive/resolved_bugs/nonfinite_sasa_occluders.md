---
summary: Check the complete occluder population before sampling solvent-accessible areas.
issue: MolI/molsysmt#789
status: resolved
opened: 2026-12-27
closed: 2026-12-27
severity: high
verification: reproduced
area: [physchem, structure]
guard: tests/physchem/get_sasa/test_finite_occluders.py::test_181l_includes_occluders_outside_the_returned_groups
normative: devguide/recorda_provenance.md
blocked_by: []
supersedes: []
---

# Nonfinite coordinates in the SASA occluder population

## What

ProteinMT found that a nonfinite coordinate could yield a plausible area.
An output selection restricts the returned atoms or groups. Every input
atom can still occlude them.

## How

Use bundled 181L H5MSM, structure 0, groups 4 and 9, Cartesian geometry,
a 0.14 nm probe and 240 points. Set the coordinates of atom 42 or 1440 to
NaN on separate copies. Before the fix, the group 4 area in nm² was

| Engine | Complete | Atom 42 missing | Atom 1440 missing |
| --- | ---: | ---: | ---: |
| MDTraj | 0.34992629 | 1.39913785 | 0.34992629 |
| Native CPU, both searches | 0.32646949 | 1.37568101 | 0.32646949 |

Run `python -m pytest --receptor=llm tests/physchem/get_sasa/test_finite_occluders.py`.
The guard covers true zero area for group 9 in MDTraj, both infinities,
nonconsecutive and repeated structures, a periodic native case, no sampling
before validation and reopening Recorda outcomes.

## Why

An unchanged finite result cannot certify a complete occluder population.
At `e95ca8775` both engines reject the first invalid source structure and
atom before sampling any requested row. A structure omitted from the request
remains irrelevant. Scratch for validation is bounded by one structure.

## Resolution

The [181L guard](../../../tests/physchem/get_sasa/test_finite_occluders.py)
requires rejection for each invalid copy even where the measured area would
be unchanged. It independently requires the real MDTraj zero to survive in
the original. [ProteinMT received both revisions](https://git.uibcdf.org/MolI/molsysmt/issues/789#issuecomment-18322)
at `e95ca8775` and `721ceb486`, including both native CPU paths at the latter
revision, an invalid unrequested structure and 216 consumer tests.
