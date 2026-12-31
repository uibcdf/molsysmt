---
summary: Control direct-space sterics and electrostatics between two mapped atom sets in an OpenMM Context.
issue: MolI/molsysmt#827
status: partial
opened: 2026-12-31
closed:
verification: measured
area: [third_party, molecular_mechanics, openmm]
guard: tests/third_party/openmm/test_softcore_system.py::test_live_endpoints_volume_exception_and_restart
normative: devguide/recorda_provenance.md
blocked_by: []
supersedes: []
---

# Mapped direct-space coupling

## What

[MembraneMT requested a reusable control](https://git.uibcdf.org/MolI/molsysmt/issues/827).
The [builder and live setter](../../docs/content/user/tools/third_party/openmm/index.md#varying-interactions-between-two-atom-sets)
verify the prepared source before projection and preserve the original
System. The caller owns the schedule, starting pose and scientific acceptance.

## How

Run the [public controls](../../tests/third_party/openmm/test_softcore_system.py)
on Linux/Python 3.14.10 with OpenMM 8.6.1 Reference.

```bash
python -B -m pytest --receptor=llm -q tests/third_party/openmm/test_softcore_system.py
```

For a 22-atom Ace–Ala–Nme model, place H after the heavy atoms, then
select even and odd original indices. The control verifies both atom
axes and 65 ordinary cross interactions among 121 pairs. The System
has 57 exclusions and 41 modified pairs. At both strengths equal to one
the largest absolute differences were as follows.

| Method | Energy in kJ/mol | Force component in kJ/(mol nm) |
| --- | ---: | ---: |
| NoCutoff | 2.35e-13 | 9.67e-13 |
| CutoffNonPeriodic | 1.85e-13 | 9.67e-13 |
| CutoffPeriodic | 1.85e-13 | 9.67e-13 |

The Reference tests use absolute tolerance 2e-8 and relative tolerance
5e-11. They vary the box, restore a serialized parameter-bearing State,
check separate terms with a third population, approach to 1e-6 nm at
partial coupling, and exercise rollback after a second-parameter failure.
Both [Recorda outputs](../recorda_provenance.md#mapped-openmm-coupling)
reopen. A separate force check retains a placement restraint and a
periodic modified pair while the ordinary cross strengths change.

## Why

Replace only the unswitched nonbonded force in a cloned System.
The [force construction](../../molsysmt/third_party/openmm/_softcore.py)
copies the group, takes exclusions out of the direct expression and
represents nonzero exceptions as full-strength pair terms. For periodic
dispersion, split the OpenMM coefficient by the two atom sets using the
binomial expansion of the mixed sigma moments. This includes the diagonal
in the original mean field. A volume force retains the inverse-volume
dependence. A zero coupling may leave modified pairs at full strength.

This profile rejects PME, Ewald, LJPME, switching, implicit solvent,
custom nonbonded companions, incomplete maps and offsets. Admission on
other platforms and the consumer's actual force field remains open.
No dynamics, device validation or production insertion was attempted.
