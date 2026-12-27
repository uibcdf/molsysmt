---
summary: Offer an explicit CHARMM force switch for mapped Lennard-Jones terms.
issue: MolI/molsysmt#781
status: open
opened: 2026-12-26
closed:
verification: measured
area: [openmm, molecular_mechanics]
guard:
normative:
blocked_by: []
supersedes: []
---

# Switching Lennard-Jones forces for a mapped CHARMM model

## What

[MembraneMT](https://git.uibcdf.org/MolI/molsysmt/issues/781) needs a
CHARMM force switch from 1.0 to 1.2 nm. Keep the existing default.
Expose the choice on [the OpenMM builder](../../molsysmt/third_party/openmm/build_parameterized_system.py)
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
[recipe and System identities](../../molsysmt/third_party/openmm/_parameterized_identity.py).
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
from the checkout with the [shared receipt](../release_1_0_status.md#coordinate-forms-and-structure-series-on-26-december-2026)
scripts copied to writable scratch, `RUN` exported and the MembraneMT
sources available alongside. Compare source digests before interpreting
the result. No historical script or parameter file is redistributed.

The implementation still needs independent energy and force checks on
both sides of each boundary and exactly at each boundary. Include an
ordinary pair, an NBFIX override, an exclusion, a special pair and a
charged control. Confirm unmodified electrostatics and the unrequested
default. The inventory alone does not establish force agreement.
