---
summary: Audit PyUnitWizard fast-path adoption at quantity boundaries.
issue: uibcdf/molsysmt#155
status: partial
opened: 2026-08-13
closed:
verification: measured
area: [argdigest, performance, units]
guard:
normative:
blocked_by: []
supersedes: []
---

# Audit PyUnitWizard fast-path adoption at quantity boundaries

**Reported:** 2026-08-13, after implementing and validating the first canonical-unit
fast paths for coordinates, box vectors, and box lengths.
**Status.** The first measured paths and the periodic box input correction
are covered. Classification of the remaining boundaries is pending.

## Controlled source on 30 December 2026

GitHub now resolves `refs/tags/0.29.8` to the annotated object
`8c64c6f35b18228011cdcd13dc7e63e52cf6b6d6` and its peeled target
`45f60c0c8ff266c5e0a7ba22fdc10198f849275e`. Both match the
[Forgejo receipt](https://git.uibcdf.org/MolI/pyunitwizard/issues/118#issuecomment-22656).
The [controlled source manifest](../../devtools/controlled_sources.txt)
uses the peeled commit. The [client decision](https://git.uibcdf.org/MolI/MolSysSuite/issues/160#issuecomment-22719)
supersedes the earlier minimum below. Review package requirements and
distribution routes during 1.0 qualification.

## PyUnitWizard 0.29.8 in MolI_dev on 29 December 2026

At MolSysMT `02cc0e455`, the shared Python 3.14.10 interpreter imported
the editable PyUnitWizard `0.29.8+1.g0185077`. The package tree
`1789b1f06579aae3490f0c7a47fd15bf23fd0171` matched the Forgejo tag
`0.29.8` at `45f60c0c8`. Only documentation changed in the next commit.
With temporary quantities 0.17.0 and isolated Recorda `90017534c`,
the [offline selection below](#periodic-box-inputs-on-29-december-2026)
passed all 1,041 tests and doctests in 63.03 s. The separate quantities
output check passed for all six box operations. For 10,001 angles from
−180 to 180 degrees, the standardized radians agreed with NumPy.
With MolSysMT's standard units, 1 kJ/mol/degree² yielded
3282.8063500117437 kJ/mol/rad². The frequency unit was 1/ps and angular
velocity used rad/ps.

The GitHub mirror returned `9438a918b` for main and the peeled
`0.29.7` tag. The `0.29.8` tag was absent there during this check.
The [controlled installation](../../devtools/controlled_sources.txt)
therefore still resolves 0.29.7. Verify the mirror before updating that
pin. The [provider tracks the mirror](https://git.uibcdf.org/MolI/pyunitwizard/issues/118).

## Periodic box inputs on 29 December 2026

The [provider receipt](https://git.uibcdf.org/MolI/molsysmt/issues/26#issuecomment-22696)
announces PyUnitWizard 0.29.8 at `45f60c0c8` in Forgejo. See the
[source and wheel checks](https://git.uibcdf.org/MolI/pyunitwizard/issues/118#issuecomment-22656)
for the angle array and six MolSysMT boundaries on `950998d1e`.
The suite minimum remains 0.29.7. For the affected conversions verify
0.29.8 or later in the active environment. Repeat the local controls
against the exact source before changing the controlled dependency.

[Forgejo #26](https://git.uibcdf.org/MolI/molsysmt/issues/26#issuecomment-22008)
prompted two independent checks.

1. [PyUnitWizard #110](https://git.uibcdf.org/MolI/pyunitwizard/issues/110)
   concerns construction from separate values and units. With the local
   editable provider at `e26492d6e` and a temporary quantities 0.17.0,
   requesting 2 nm gave 2 m. The `0.29.7` source tag gives 2e-9 m.
   The test checks the native SI value before calling MolSysMT.
   Retain the original declarations to check any historical values.
2. Even on the verified tag, MolSysMT treated a quantity subclass of
   `numpy.ndarray` as a raw array of nanometers. A 2 Å edge became
   2 nm. A time array passed as lengths. The
   [client correction](https://git.uibcdf.org/MolI/molsysmt/commit/d805636684816e68c24d38cbdeeed160ce83e40a)
   validates and converts before stripping units. The
   [six public box operations](../../tests/pbc/test_unit_bearing_arrays.py)
   use independently constructed input quantities. They reproduce
   0.2, 0.3 and 0.4 nm and 0.024 nm³ for nm, Å and pm input under
   two presentation policies. Plain arrays and unitless memory maps
   retain their nm contract. Unrecognized unit metadata and time
   dimensions fail. The correction affects input normalization.
   Existing public operations retain their Recorda boundaries.

The [controlled source](../../devtools/controlled_sources.txt) uses
[9438a918b](https://git.uibcdf.org/MolI/pyunitwizard/commit/9438a918b25ea453e5ccfd63a9b161aa2bf9f1c7).
Both Forgejo and GitHub resolved annotated tag `0.29.7` to object
`cb7ef543a7dab479b85a376121c8a654bd59a7f8` and that commit. The
receiving interpreter loaded a temporary wheel built from the tag.
During the check, the shared editable imported
`pyunitwizard/pyunitwizard/__init__.py` from the sibling checkout
and reported `0.29.5+5.g4b68ca4`. Its package tree differed from the tag.
The shared checkout, environment and general public package floor
remain unchanged. Use 0.29.7 or later with the optional backend.
See [MolSysSuite #161](https://git.uibcdf.org/MolI/MolSysSuite/issues/161)
for distribution scope.

On Linux x86-64, Python 3.14.10, Pint 0.25.3, quantities 0.17.0,
PyUnitWizard 0.29.7 and isolated Recorda source `90017534c`, the
following offline selection passed all 1,041 tests and doctests.

```bash
python -B -m pytest --receptor=llm -q -m "not network" \
    tests/pbc tests/basic/test_set_formal_charge.py tests/basic/test_set_partial_charge.py \
    tests/_private/argdigest/test_box_digesters.py tests/_private/argdigest/test_quantity_digesters.py \
    tests/native/test_molecular_mechanics_parameters.py tests/form/file_h5msm/test_mechanics_layer.py \
    devtools/tests/test_validate_controlled_dependencies.py devtools/tests/test_audit_dependency_contract.py \
    --doctest-modules molsysmt/pbc/get_box_from_lengths_and_angles.py \
    molsysmt/pbc/get_lengths_from_box.py molsysmt/pbc/get_lengths_and_angles_from_box.py \
    molsysmt/pbc/get_volume_from_box.py molsysmt/pbc/get_volume_from_lengths_and_angles.py \
    molsysmt/pbc/reduce_triclinic_box.py
```

The smaller selection of the new array tests, the formal-charge tests
and the box digesters passed 78 cases in the isolated setup. On the
shared provider it passed 70 and skipped eight for absent quantities.
The [charge guard](../../tests/basic/test_set_formal_charge.py) alternates
two independent Pint registries and the managed one. It checks signed
atom values in selection order. [Historical assignments](https://git.uibcdf.org/MolI/molsysmt/issues/764)
remain a separate audit.

[PyUnitWizard #113](https://git.uibcdf.org/MolI/pyunitwizard/issues/113)
records a separate limitation reproduced without MolSysMT. On 0.29.7,
bare radians and degrees fail with `form="quantities"`, including the
context with radians as the standard. Numeric measurements round-trip.
The client checks above use Pint as the output form.

### Quantities output on 29 December 2026

The [provider fix](https://git.uibcdf.org/MolI/pyunitwizard/commit/63994f6d81157e9ab9d21edeefb18402f84c938b)
passed a separate MolSysMT replay on Linux, Python 3.14.10, Pint 0.25.3
and quantities 0.17.0. The source archive and the optional wheel were
on a private import path. Both imported paths were checked. The shared
environment and controlled 0.29.7 pin stayed unchanged. Keep Pint output
on the tag for angular standards. The following control requires the fix.
It checks angles, dimensions and magnitudes using quantities itself and
checks the input arrays after all six calls.

```python
import numpy as np
import quantities as pq
import molsysmt as msm

puw = msm.pyunitwizard
previous = puw.configure.get_default_form()
with puw.context(default_form="quantities", standard_units=["nm", "ps", "radian", "dimensionless"]):
    for symbol in ("nm", "radian", "degree"):
        puw.unit(symbol, form="quantities")
    angle = puw.standardize(pq.Quantity(180.0, units="degree"))
    np.testing.assert_allclose(angle.rescale("radian").magnitude, np.pi)
    for unit, factor in (("nm", 1), ("angstrom", 10), ("pm", 1000)):
        expected = np.array([2.0, 3.0, 4.0])
        lengths = pq.Quantity(factor * expected, units=unit)
        box = pq.Quantity(np.diag(factor * expected), units=unit)
        angles = pq.Quantity([90., 90., 90.], units="degree")
        built = msm.pbc.get_box_from_lengths_and_angles(lengths, angles)
        reduced = msm.pbc.reduce_triclinic_box(box)
        measured = msm.pbc.get_lengths_from_box(box)
        sides, theta = msm.pbc.get_lengths_and_angles_from_box(box)
        volume = msm.pbc.get_volume_from_box(box)
        product = msm.pbc.get_volume_from_lengths_and_angles(lengths, angles)
        for result in (built, reduced):
            np.testing.assert_allclose(result.rescale("nm").magnitude, [np.diag(expected)])
        for result in (measured, sides):
            np.testing.assert_allclose(result.rescale("nm").magnitude, [expected])
        np.testing.assert_allclose(theta.rescale("radian").magnitude, [[np.pi/2]*3], atol=5e-7)
        for result in (volume, product):
            np.testing.assert_allclose(result.rescale("nm**3").magnitude, [24.])
        np.testing.assert_array_equal(lengths.magnitude, factor * expected)
        np.testing.assert_array_equal(box.magnitude, np.diag(factor * expected))
        np.testing.assert_array_equal(angles.magnitude, [90., 90., 90.])
assert puw.configure.get_default_form() == previous
```

The same isolated provider passed all 78 tests in the smaller selection
described above with `pytest-receptor`. The explicit output control is
separate because the ordinary tests restore Pint between calls.

## Progress — 2026-08-14

The first migrated family no longer depends on an unreleased sibling revision.
PyUnitWizard `0.24.0`, which contains the tri-state `has_unit()` API and the optimized
quantity paths used here, is published in the `uibcdf` Conda channel for Python
3.11--3.13. ArgDigest `0.12.0`, which removes the retired passport protocol, is
published for the same Python range.

A clean Python 3.13 Conda environment resolved and imported both packages from
`site-packages`, exposed a callable `pyunitwizard.has_unit`, and selected SMonitor
`0.12.0` plus DepDigest `0.10.1` from the channel. The MolSysMT package metadata now
requires `pyunitwizard>=0.24.0` and `argdigest>=0.12.0`; controlled F5 workflows retain
the immutable tag commits rather than following moving sibling branches. Seventeen
focused workflow, receptor, and scientific-array tests pass with this contract.

This evidence closes the release-availability dependency only. The proposal remains
open because its production call-site inventory, per-family benchmarks, and remaining
boundary classifications are still pending and are not release blockers for F5.

## What

Audit MolSysMT's quantity digesters and hot normalization boundaries against the
canonical `PYUNITWIZARD_GUIDE.md`. Adopt `ensure_quantity()`, `has_unit()`, registered
fast tracks, or the general introspection API according to the contract each boundary
actually owns.

This is not a request to replace every `check()` or `standardize()` call. It is a
request to find legacy combinations that repeat unit discovery, dimensionality checks,
and standardization at frequently exercised argument boundaries.

## How

Build an inventory of production call sites using `check()`, `get_unit()`,
`standardize()`, `ensure_quantity()`, `has_unit()`, and `fast_track`. Classify each as:

1. public or adapter validation;
2. private normalization after a validated boundary;
3. numerical-kernel preparation;
4. form conversion or output standardization; or
5. cold-path introspection where clarity matters more than specialization.

For public magnitude arguments, prefer `ensure_quantity()` when it captures the whole
contract. Add an explicit `has_unit()` branch only to a measured hot path that also
performs local shape or dtype normalization. Use registered fast tracks only where the
caller owns validation or the helper preserves MolSysMT's exception contract.

Migrate one coherent family at a time. Add a canonical-input regression test and an
incompatible-unit regression test before changing each family.

## Why

PyUnitWizard now answers exact-unit canonicity cheaply and avoids repeated work inside
its general normalization routes. MolSysMT already uses that mechanism for coordinates,
box vectors, and box lengths, where the canonical path became materially cheaper while
the complete suite remained green.

Source inspection still finds older digesters that compose `check()` and
`standardize()` manually, as well as paths that obtain a unit only to determine whether
conversion is necessary. Some are legitimate specialized contracts; others may be
historical duplication. Without classification, a mechanical migration could weaken
validation just as easily as it could remove overhead.

## What is measured and what is assumed

Measured in the initiating optimization: the canonical coordinate and box-family paths
can avoid the general dimensionality route without changing incompatible-unit behavior.
The focused ArgDigest tests, Ruff, and the complete MolSysMT suite passed after that
change.

Assumed: additional worthwhile hot paths exist among the remaining legacy patterns.
Every candidate must be benchmarked before specialization; source similarity alone is
not performance evidence.

## What was refuted

- A generic identity passport is unnecessary. PyUnitWizard exposes the missing cheap
  predicate, and MolSysMT already has explicit trusted delegation through
  `skip_digestion=True`.
- Replacing every `standardize()` call is not justified. Output construction and form
  adapters often need unconditional standardization and are outside the argument-hot-
  path problem.
- `has_unit() is False` does not prove dimensional compatibility. Both `False` and
  `None` require the general validation route at an untrusted boundary.

## Scope and exclusions

In scope are production quantity digesters, kernel-input helpers, and frequently used
adapter boundaries. Tests are used as evidence but are not migration targets merely
because they call the general API.

Out of scope are changes to PyUnitWizard itself, global unit-configuration authority,
new value-certification containers, and unrelated form-conversion refactors.

## Acceptance criteria

- Production unit call sites are inventoried and classified by boundary type.
- Every migrated family has tests for canonical input, compatible non-canonical input,
  incompatible units, shape, dtype, and local exception behavior where applicable.
- Specialization is backed by a reproducible before/after benchmark with telemetry
  settings recorded.
- Unmeasured or cold paths retain the clearest general implementation.
- Ruff, focused tests, and the normal full-suite gate pass.
- Durable MolSysMT-specific rules are absorbed into
  `devguide/digestion_and_dependencies.md`; the canonical API rules remain in
  `PYUNITWIZARD_GUIDE.md`.

## Dependencies and risks

The audit requires PyUnitWizard `0.24.0` or newer, which provides the documented
tri-state `has_unit()` contract and optimized `ensure_quantity()`. The primary risk is
confusing exact-unit equality with dimensional compatibility and thereby changing which
error a public caller receives.
