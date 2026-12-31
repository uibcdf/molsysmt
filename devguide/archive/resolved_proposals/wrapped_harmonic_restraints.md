---
summary: Support detached wrapped harmonic torsions with per-quartet flat widths.
issue: MolI/molsysmt#782
status: resolved
opened: 2026-12-26
closed: 2026-12-31
verification: measured
area: [openmm, forces]
guard: tests/third_party/openmm/forces/test_build_dihedral_restraint.py::test_wrapped_mapping_periodic_edges_release_and_replay
normative: devguide/recorda_provenance.md
blocked_by: []
supersedes: []
---

# Flat regions in mapped angular restraints

## What

[MembraneMT](https://git.uibcdf.org/MolI/molsysmt/issues/782) requests
a second angular potential. Keep the [existing cosine force](../../../molsysmt/third_party/openmm/forces/build_dihedral_restraint.py)
and the amplitude of each existing call unchanged. Reuse its detached force boundary,
ordered quartets, atom-to-particle map and force-group validation.
MembraneMT selects the quartets and stage coefficients.

## How

Use an explicit harmonic profile and require stiffness in energy per
mole per radian squared. Supply a target and a nonnegative half-width in
angular units for each quartet. Reject nonfinite values, incompatible
units, ambiguous maps and inconsistent lengths. For shortest signed
angular displacement `d` in radians, use
`U = k * max(abs(d) - half_width, 0)^2 / 2`. A historical multiplier
`C` on the squared excess corresponds to `k = 2 C` in matching units.
Document a deterministic convention at the antipodal cusp, where the
derivative can be undefined. Keep angular wrapping independent of the
choice of periodic spatial distances. Capture both axes, profile,
converted parameters and group in the report and Recorda.

## Why

The four-particle [control](../../release_1_0_status.md#coordinate-forms-and-structure-series-on-26-december-2026)
runs with `python -m pytest --receptor=llm "$RUN/test_cosine.py"` using
the shared script. OpenMM 8.6.1 Reference gives 0.304609687 kJ/mol and
atom 0 z force −34.904813 kJ/(mol nm) at 1° with a cosine amplitude of
2,000 kJ/mol. A flat interval of half-width 2.5° must give zero for both.
The result verifies the existing cosine behavior only.

## Provider checks on 26 December 2026

[Change 07a38e6f9](https://git.uibcdf.org/MolI/molsysmt/commit/07a38e6f99cbc8f53f561be6cf054978e8f71960)
extends the same detached force constructor. Select
`potential="wrapped_harmonic"`, supply a positive `stiffness` with energy
per mole per squared angle units and optionally pass `half_widths`.
The default half-width is zero. The default potential remains `cosine`
and requires its original amplitude. The two parameter sets are exclusive.

[Reference checks](../../../tests/third_party/openmm/forces/test_build_dihedral_restraint.py)
cover both flat interval edges, zero width, analytic derivatives, a target
across ±179°, the branch at −π, particle permutation and spatial PBC.
The signed interval is [−π, π). Removing the force recovers the original
energy on the same coordinates. The report keeps every term, while
Recorda retains a bounded sample and a digest covering all terms.
See the [working example](../../../docs/content/user/cookbook/delivering_coordinates.md#testing-a-mapped-torsion)
and [joint receipt](../../release_1_0_status.md#openmm-forces-and-resident-mdtraj-on-26-december-2026).
[MembraneMT verified](https://git.uibcdf.org/MolI/molsysmt/issues/782#issuecomment-17173)
all 36 mapped quartets at six strengths and zero force after release.
Eight subsequent OpenCL samples also had zero preparation energy.
That control checks release only. Selection of targets and widths
belongs to the caller.

## Resolution on 31 December 2026

Accepted the detached force, mapping, angular convention and release checks above. The experimental protocol and choice of widths belong to the consumer.
The focused Linux/Python 3.14 replay passed the provider regression tests.
