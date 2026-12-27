---
summary: Support detached wrapped harmonic torsions with per-quartet flat widths.
issue: MolI/molsysmt#782
status: open
opened: 2026-12-26
closed:
verification: measured
area: [openmm, forces]
guard:
normative:
blocked_by: []
supersedes: []
---

# Flat regions in mapped angular restraints

## What

[MembraneMT](https://git.uibcdf.org/MolI/molsysmt/issues/782) requests
a second angular potential. Keep the [existing cosine force](../../molsysmt/third_party/openmm/forces/build_dihedral_restraint.py)
and its default amplitude unchanged. Reuse its detached force boundary,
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

The four-particle [control](../release_1_0_status.md#coordinate-forms-and-structure-series-on-26-december-2026)
runs with `python -m pytest --receptor=llm "$RUN/test_cosine.py"` using
the shared script. OpenMM 8.6.1 Reference gives 0.304609687 kJ/mol and
atom 0 z force −34.904813 kJ/(mol nm) at 1° with a cosine amplitude of
2,000 kJ/mol. A flat interval of half-width 2.5° must give zero for both.
The result verifies the existing cosine behavior only.

Before adoption, check analytic energies and forces for zero width,
both boundaries, inside and outside each edge, and a target crossing
±179°. Check periodic geometry separately. Exercise the permutation,
reject repeated and reversed duplicates, and compare a clean context
after removal with the original unrestricted potential.
