---
summary: Offer an explicit CHARMM force switch for mapped Lennard-Jones terms.
issue: MolI/molsysmt#781
status: resolved
opened: 2026-12-26
closed: 2026-12-31
verification: measured
area: [openmm, molecular_mechanics]
guard: tests/third_party/openmm/test_charmm_force_switch.py::test_regular_pairs_and_exclusions
normative: devguide/recorda_provenance.md
blocked_by: []
supersedes: []
---

# Switching Lennard-Jones forces for a mapped CHARMM model

## What

[MembraneMT](https://git.uibcdf.org/MolI/molsysmt/issues/781) needs a
CHARMM force switch from 1.0 to 1.2 nm. Keep the existing default.
Expose the choice on [the OpenMM builder](../../../molsysmt/third_party/openmm/build_parameterized_system.py)
and check it in the existing model verifier. MembraneMT owns the protocol
and comparison of bilayer observables.

## How

Inspection of the historical `openmm/omm_vfswitch.py` in the
[POPC archive](https://git.uibcdf.org/MolI/membranemt/src/commit/605a7d57c21c101d6b75cb7a422958968699b1ef/legacy/README.md)
and of a new XML-built System shows that the terms have different owners.
The historical script handles regular, special and NBFIX contributions.
OpenMM's standard switch multiplies the potential. Simply enabling it
would add a derivative term and leave the special pairs untreated.

For a first explicit profile, require mapped CHARMM36, TIP3P, PME and
unit-bearing lengths with `0 < onset < cutoff`. Reject unsupported force
layouts before any edit. Preserve charges, PME settings, exclusions,
NBFIX tables, particle maps and the existing spatial boundary convention
for each force. Apply the piecewise potential to the actual regular and
special terms once each. Retain the inner constant shifts, zero beyond
the cutoff and disabled dispersion and long-range corrections. Record
the convention, effective lengths, term counts and parameter evidence
in the report and Recorda. Bind the profile to the
[recipe and System identities](../../../molsysmt/third_party/openmm/_parameterized_identity.py).
Require detection of edits to the function or either distance.

## Why

Using OpenMM 8.6.1 and the local MembraneMT sources based on `605a7d57`,
the aligned 9 + 9 POPC patch (seed 17) verified at 3,870 particles.
Both switching flags were false. The standard NonbondedForce had no active
Lennard-Jones terms on particles or exceptions. A tabulated
CustomNonbondedForce held 14,868 exclusions, and a nonperiodic
CustomBondForce held 6,408 special Lennard-Jones pairs. These counts
apply only to this patch. An initial rotated input failed OpenMM's
box orientation check before parameter comparison.

Run `python -m pytest --receptor=llm "$RUN/test_switch_inventory.py"`
from the checkout with the [shared receipt](../../release_1_0_status.md#coordinate-forms-and-structure-series-on-26-december-2026)
scripts copied to writable scratch, `RUN` exported and the MembraneMT
sources available alongside. Compare source digests before interpreting
the result. No historical script or parameter file is redistributed.

## Provider checks on 26 December 2026

[Change d7ed597c2](https://git.uibcdf.org/MolI/molsysmt/commit/d7ed597c2af5e29eb0e55bfc8c271b277791f8b4)
adds `lennard_jones_switch="charmm_force"` and `switch_distance="1 nm"`
to the mapped builder. Use CHARMM36, TIP3P, PME and `cutoff_distance="1.2 nm"`
for the initial control. The stock mapped XML layout is required.
[See the example](../../../docs/content/user/cookbook/permuting_export_order.md#checking-charmm-force-switching).

The [Reference tests](../../../tests/third_party/openmm/test_charmm_force_switch.py)
compare energy and the radial force with independent integration and the
force law at both endpoints and across the three regions. They cover
ordinary and NBFIX coefficients, exclusions and special pairs. The
implementation keeps the charge terms and PME settings. It leaves the
OpenMM potential-switch flags off and changes the expressions on the
two existing Lennard-Jones forces. The standard dispersion correction
and the custom long-range correction stay off. The recipe and serialized
System identify the effective interval. The verifier catches edits.

The [joint receipt](../../release_1_0_status.md#openmm-forces-and-resident-mdtraj-on-26-december-2026)
includes `test_popc.py` and `popc.json`. On the aligned 9 + 9 patch
the baseline and requested profile gave 13,565.486123 and 13,839.238248
kJ/mol on identical coordinates. Energies and forces were finite.
The 14,868 exclusions and 6,408 special pairs were retained. Only the
recipe and System digests changed. Reopen the Recorda report and check
both force expressions. This test ran without dynamics. [MembraneMT received the patch](https://git.uibcdf.org/MolI/molsysmt/issues/781#issuecomment-17171)
and [compared the original POPC input](https://git.uibcdf.org/MolI/molsysmt/issues/781#issuecomment-17242).
The LJ switch agreed with the archived reference. After matching the
constraint policy, four distinct bonded torsion quartets still account
for a difference of 3,104.269864 kJ/mol. Keep switch agreement separate
from equivalence of the full force field and equilibration.

## Resolution on 31 December 2026

Accepted the opt-in Lennard-Jones switch after the two MembraneMT checks above. The residual bonded torsion discrepancy is independent of this switch.
The focused Linux/Python 3.14 replay passed the provider regression tests.
