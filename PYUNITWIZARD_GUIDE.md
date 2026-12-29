<!--
SYNCHRONIZED MOLSYSSUITE GUIDE — DO NOT EDIT COMPONENT COPIES.
Canonical source: https://github.com/uibcdf/pyunitwizard/blob/main/standards/PYUNITWIZARD_GUIDE.md
-->

# PyUnitWizard Guide (Canonical)

Source of truth for integrating and using **PyUnitWizard** in this library.

Metadata
- Source repository: `pyunitwizard`
- Source document: `standards/PYUNITWIZARD_GUIDE.md`
- Source version: Git commit containing this canonical document; consumer copies must record the resolved commit and digest in their synchronization evidence.
- Last revised: 2026-11-12 (UTC, public 0.29.5 and concurrent initialization, `uibcdf/pyunitwizard#152`).

## What is PyUnitWizard

PyUnitWizard is a "Quantities and Units Assistant" designed to provide a unified API over multiple Python unit backends. It allows libraries to work with physical quantities regardless of their internal representation (`pint`, `unyt`, `openmm.unit`, `astropy.units`, or `string`).

## Why this matters in this library

- **Interoperability**: Allows this library to accept and return quantities in any format chosen by the user.
- **Consistency**: Centralizes unit conversion, standardization, and validation logic.
- **Transparency**: Integrates with `smonitor` to provide traceable unit operations.

## Dependency Management

PyUnitWizard follows a strict separation between Hard and Soft dependencies:

- **Hard Dependencies**: `numpy>=1.23.5`, `pint>=0.25`, `smonitor>=0.16.0`, `depdigest>=0.11.0` and `argdigest>=0.14.0`, as declared in package metadata. These must be provisioned for normal use.
- **Soft Dependencies**: optional unit backends, including `unyt`, `openmm.unit` and `astropy.units`, are managed via `depdigest`. Ackredit attribution is also optional; guide delivery alone does not qualify a newer provider profile.

### Published maintenance baseline: 0.29.5

Public Conda release [0.29.5](https://github.com/uibcdf/pyunitwizard/releases/tag/0.29.5)
retains NumPy >=1.23.5 (Python 3.11 numerical baseline) and Pint >=0.25
(CODATA-2022 definitions required by published record vectors). These floors
are owned by `uibcdf/pyunitwizard#134`; the published 0.29.0 file is unchanged.
Clients requiring the following Astropy correction must receive PyUnitWizard
>=0.29.1 from the public `uibcdf` Conda channel.

Release 0.29.1 supports native Astropy thermochemical `cal`, `calorie`, `kcal`
and `kilocalorie` at construction, parsing and conversion boundaries, including
`kcal/mol` (4.184 joules per calorie). Applications keep their chosen form and
parser; clients must not install their own calorie aliases. Conflicting named
definitions are refused. Native Astropy unit activation is scoped and restored;
its registry contexts remain process-wide. This correction is owned by
`uibcdf/pyunitwizard#137` and is delivered in the public 0.29.1 package.
Receiving this guide alone does not update a client's installed provider.

Release 0.29.3 identifies the initializer that creates the virtual
`pyunitwizard.main` compatibility module through its file, spec and package
metadata. Installed-origin checks and Python source introspection can resolve
that creator. Legacy API access emits its existing one-time deprecation warning.
This correction is tracked in `uibcdf/pyunitwizard#146`.

Clients that compare inclusive distance cutoffs can use the existing
`get_value(quantity, to_unit=...)` or `convert()` calls in 0.29.2.
PyUnitWizard rounds once for verified nm, Å and pm in its Pint registry
for binary64 scalars, float64 arrays and exactly representable integer scalars.
For example, 5 Å and 500 pm both produce exactly 0.5 nm. Preserve the input
cutoff until conversion to the unit of the comparison. Other backends, foreign
Pint registries, active contexts and other unit definitions use their established
conversion paths. This behavior is tracked in `uibcdf/pyunitwizard#143`.

The [integer array extension](https://git.uibcdf.org/MolI/pyunitwizard/issues/95)
in development applies the same rule to signed and unsigned arrays when every
integer is exactly representable in binary64. For example, `[249, 250, 251]` pm
becomes `[0.249, 0.25, 0.251]` nm. An integer that would lose precision keeps
the whole array on Pint's native path. Keep existing consumer checks until
the adopted provider passes the boundary cases in the consumer's environment.

Baseline support is Python `>=3.11,<3.15` on Linux and macOS arm64. Optional
provider profiles can have narrower limits; use the provider's maintained
[compatibility matrix](https://github.com/uibcdf/pyunitwizard/blob/main/devguide/compatibility_matrix.md)
and exact release qualification record. This corrects the dependency inventory;
it does not change the initialization or validation contracts below. MolSysSuite
owns synchronization of this canonical guide to registered client copies.

### Concurrent first use (0.29.5)

In PyUnitWizard >=0.29.5, concurrent first quantity/unit requests wait for the
selected backend and parser configuration to finish. Same-thread recursive
configuration remains valid. Native initialization failures propagate; another
waiting request can initialize after a failed attempt. Ordinary ready/idle
requests retain their existing admission path and optional loading stays lazy.
This correction is owned by `uibcdf/pyunitwizard#151`.

The qualified controls cover conventional-GIL Python 3.11–3.14, factory
defaults, explicit/configured/context Pint and configured OpenMM, unyt and
Astropy scalar length construction. Configure the process-global policy before
launching workers; it remains shared, and free-threaded Python is not qualified.
Backend arithmetic and application-owned native registry changes retain their
own concurrency contracts.

Applications wanting to prepare their workload's unit objects serially can
use the existing public API before starting workers. For Pint output:

```python
import pyunitwizard as puw

length_unit = puw.unit('angstrom', form='pint', parser='pint')
# Workers can reuse this unit while constructing fresh quantities.
quantity = puw.quantity(1.0, length_unit, form='pint')
```

Explicit form/parser arguments select these operations while preserving an
existing application policy. See the maintained
[backend contract](https://www.uibcdf.org/pyunitwizard/content/user/backend-coverage.html).

### NumPy object arrays of numeric rows (0.29.4)

For variable-length numeric rows in a NumPy object array, use direct factory
construction: `puw.quantity(rows, unit, form=...)`. With default
`standardized=False`, Pint, OpenMM, unyt and optional OpenFF retain numeric
row buffers. The quantity keeps their backing storage alive and shares edits
to those rows. Copy numeric rows first if independent ownership is required.
This guarantee does not cover native multiplication by a unit or
allocation-free unit conversion.

| Form | Construct/extract rows | Scale nm to angstrom |
| --- | --- | --- |
| `pint`, `openmm.unit`, `openff.units` | Supported | Supported |
| `unyt` | Supported | Refused for populated outer containers |
| `astropy.units` | Refused | No row quantity to convert |

The core contract qualifies finite float64 rows of unequal/equal lengths,
empty rows and empty outer shape `(1, 0)`. Unyt's empty outer shape can be
scaled; populated outer containers with empty rows cannot. Optional OpenFF
is qualified for unequal rows. Translation among Pint, OpenMM and unyt
preserves row values and shape. Conversion leaves source rows and caller
policy unchanged and follows backend arithmetic.

Unsupported Astropy construction/translation and unyt row conversion raise
`puw.UnsupportedRepresentationError`, a `TypeError` subtype with code
`PUW-ERR-REP-001`, backend/operation and flat/CSR or per-row guidance.
`get_value(..., to_unit=...)` has the same conversion limits. Dimension
errors and dense object scalar behavior retain native diagnostics. Prefer
one flat numeric quantity plus CSR offsets for portable variable-length
data; the scientific schema and offsets belong to the consumer.
QuantityRecord continues rejecting object arrays and does not add pickle
persistence. Details and an executable example are maintained in the
[backend contract](https://www.uibcdf.org/pyunitwizard/content/user/backend-coverage.html).
The provider owns this contract under `uibcdf/pyunitwizard#148`.

## Minimum initialization (required pattern)

All libraries in a process share **one** PyUnitWizard kernel. A library that configures it
unconditionally on import therefore overwrites whatever was already there — and with lazy
imports, "whatever was already there" may be a choice the user made twenty minutes ago in
another notebook cell.

So a library configures **only when nobody has decided yet**:

```python
# mylib/_pyunitwizard.py

import pyunitwizard as puw

STANDARD_UNITS = ['nm', 'ps', 'K', 'mole', 'dalton', 'e', 'kJ/mol', 'radians']

if not puw.configure.has_active_policy():
    if 'pint' not in puw.configure.report()['loaded_libraries']:
        puw.configure.set_pint_registry_cache(True)
    puw.configure.set_default_form('pint')
    puw.configure.set_default_parser('pint')
    puw.configure.set_standard_units(STANDARD_UNITS, provenance='mylib')

# Fast tracks are named converters, not policy: `to_nanometers` means nanometers
# whatever the active standard units are. Register them unconditionally.
puw.register_fast_track('nanometers', puw.unit('nm'))
```

Declare it **when your package is imported**, not on first use. Reaching the
configuration lazily means `puw.configure.report()` describes an empty session
until something happens to touch it, and a user who calls PyUnitWizard directly
after importing your package gets `NoStandardsError`. The cost is paid once per
process -- a second library declaring the same policy costs about 2 ms -- and
it is a cost the session pays anyway at its first unit operation.

Most of that cost is importing the backend. The example requests disk caching
while Pint is still unloaded, taking registry construction from about 180 ms
to about 17 ms with a warm cache. An application can already have used Pint
without selecting standard units. In that case the example sets the policy
with the existing registry and its current cache setting. PyUnitWizard leaves
disk caching off by default because it writes to the user's filesystem. A
folder that cannot be written falls back to building the registry without a
cache.

Three rules follow from this, and they are not stylistic:

1. **Importing must not change an active policy.** `has_active_policy()` is the guard. Without
   it, the last import wins and results depend on import order.
2. **Sibling libraries in one suite must declare the *same* policy.** When they agree, who gets
   there first stops mattering. When they disagree, the same call returns `1.0 radian` or
   `57.3 degree` depending on which was imported first — a real defect, observed across
   MolSysSuite before this rule existed.
3. **Identify yourself with `provenance`.** It is what turns "why are my results in degrees?"
   into a ten-second question.

### Authority over the policy

From strongest to weakest:

1. an explicit unit, form, or parser passed to a call;
2. an explicitly entered `puw.context(...)`;
3. the policy chosen by the application, the user, or the session;
4. PyUnitWizard's factory defaults.

**Being imported is not on that list.** A library declares a policy; it does not own one.

### Reading the active policy

```python
puw.configure.report()
# {'default_form': 'pint', 'default_parser': 'pint',
#  'standard_units': ['nm', 'ps', ...], 'provenance': 'molsysmt',
#  'loaded_libraries': ['pint'], 'loaded_parsers': ['pint'],
#  'fast_tracks': ['nanometers', 'picoseconds']}
```

Use it in a notebook to see what is active and who set it, and in tests to assert that
importing your library did not disturb an existing policy.

### Changing it as a user

Permanently, for the session — this outranks any library, and later imports will not undo it:

```python
puw.configure.set_standard_units(['angstrom', 'fs'])
puw.configure.add_standard_units(['angstrom'])   # replace one dimensionality only
```

Temporarily:

```python
with puw.context(standard_units=['angstrom', 'fs']):
    ...
```

## Consumer decision guide

Choose the narrowest API that still preserves the boundary contract. A fast path
must remove redundant work, not validation that the caller still owes.

| Consumer need | Preferred API | Contract |
|---|---|---|
| Validate a user-facing physical magnitude | `ensure_quantity(...)` | Parses supported strings, rejects bare values, validates dimensionality, and optionally standardizes or converts. |
| Ask whether an object already has one exact unit | `has_unit(...)` | Returns `True`, `False`, or `None` without inspecting the magnitude. It does not validate dimensionality or shape. |
| Normalize repeatedly to a registered canonical unit | `fast_track.to_<unit>(...)` | Uses the registered specialized converter and bypasses conversion when the unit already matches. |
| Produce a specific unit or backend | `convert(...)` | Performs an explicit conversion; it is not a replacement for a consumer's argument-error contract. |
| Extract a value for a numerical or wire boundary | `get_value(..., to_unit=..., value_type=..., dtype=...)` | Converts and shapes the extracted magnitude in one operation. |
| Perform general scientific introspection | `check(...)`, `get_dimensionality(...)` | Use when the question is genuinely broader than exact-unit canonicity. |

The default rule for public argument digesters is simple:

```python
length = puw.ensure_quantity(length, dimensionality={'[L]': 1})
```

`ensure_quantity()` already has a cheap return path for quantities that match the
configured standard. Do not wrap every call in `has_unit()` pre-emptively. Add an
explicit canonical branch only after measuring a remaining hot path, normally when
the consumer also performs local shape or array normalization.

## Essential API for Developers

### 1. Construction
Always use factory functions. Strings are parsed automatically using the default parser.
```python
q = puw.quantity(10.0, 'nm')
q_from_str = puw.quantity('10.0 nm') # Implicit parsing
u = puw.unit('angstroms')
```

### 2. Extraction & Shortcuts
Avoid manual attribute access. Use `get_value_and_unit` for efficient unpacking.
```python
val = puw.get_value(q, to_unit='angstroms')
unit = puw.get_unit(q)
value, unit = puw.get_value_and_unit(q) # Recommended shortcut
```
`get_value` can coerce the output type/shape for you — prefer this over manual
`float(...)` / `np.asarray(...)` wrapping:
```python
r  = puw.get_value(q, to_unit='angstroms', value_type=float)              # Python scalar (errors if non-scalar)
xs = puw.get_value(q, to_unit='angstroms', value_type=list, dtype=float)  # nested list of floats
a  = puw.get_value(q, to_unit='angstroms', value_type=np.ndarray, dtype=np.float32)
```
`value_type` accepts `float`/`int` (scalar), `list`, `tuple`, `np.ndarray` (and
their string aliases); `dtype` sets the array dtype.

### 3. Comparison (Science-Aware)
Never use `==` for quantities. Use the API to handle tolerance and compatibility.
```python
if puw.are_compatible(q1, q2):
    if puw.are_close(q1, q2, rtol=1e-5):
        ...
```

### 4. Conversion & Standardization
Bridge between different formats effortlessly:
```python
# Convert to a specific form and unit
q_openmm = puw.convert(q, to_unit='nm', to_form='openmm.unit')

# Standardize to the project's canonical units
q_std = puw.standardize(q)
```

### 5. Introspection & Validation
Verify inputs without worrying about the underlying backend:
```python
dim = puw.get_dimensionality(q) # Returns e.g. {'[L]': 1}
if puw.is_dimensionless(q):
    ...

if not puw.check(q, dimensionality={'[L]': 1}, shape=(3,)):
    raise ValueError("Expected a 3D length vector")
```

For a measured hot path that only needs to know whether an object already carries
an exact unit, use `has_unit`. It does not inspect the magnitude:

```python
match = puw.has_unit(q, "nanometer")
if match is True:
    normalized = q
else:
    # False means "a different exact unit", not "a compatible unit".
    # None means the cheap predicate cannot decide. Both require the general
    # validation path at a user-facing boundary.
    normalized = puw.ensure_quantity(
        q,
        dimensionality={'[L]': 1},
        to_unit="nanometer",
        standardized=False,
    )
```

The tri-state result is deliberate:

- `True`: the exact unit matches; the consumer may skip unit conversion.
- `False`: the exact unit differs; dimensional compatibility is still unknown.
- `None`: the input or backend cannot answer through the cheap metadata path.

Never interpret `False` as permission to convert without validation at a boundary
whose contract promises a specific argument error. A private adapter may use a
registered fast track directly only when its caller already owns that validation or
the adapter deliberately translates conversion failures into its local error type.

To **digest a physical-magnitude argument** in one call — the canonical pattern
for argument validators (e.g. ArgDigest digesters) — use `ensure_quantity`:
```python
# Parse strings, accept any recognized quantity form, REJECT bare numbers,
# require [L] dimensionality, and return it standardized (nm) — or in to_unit.
radius = puw.ensure_quantity(radius, dimensionality={'[L]': 1})
r_ang  = puw.ensure_quantity(radius, dimensionality={'[L]': 1}, to_unit='angstroms', standardized=False)
```
`ensure_quantity` raises `ArgumentError` when the value is not a quantity (bare
number) or does not match `dimensionality`. It replaces the hand-rolled
`parse → is_quantity → check → standardize → raise` block. This is how the suite
enforces "physical magnitudes must carry explicit units; bare numbers are not
accepted."

Consumer libraries may translate this exception into their own public error type.
They must preserve the original exception as the cause and retain the argument name
and caller context.

## SMonitor Integration

PyUnitWizard is instrumented with `@smonitor.signal`. Traceable tags include:
- `['construction']`, `['extraction']`, `['comparison']`, `['conversion']`, `['standardization']`, `['validation']`, `['parse']`, `['introspection']`.

## Required behavior (non-negotiable)

1.  **Lazy Backend Checks**: Do not assume optional backends are installed. Use `puw.is_quantity()` or catch `LibraryNotFoundError`.
2.  **No Direct Backend Imports**: Never `import pint` or `import unyt` in your scientific logic. Rely exclusively on the `puw` API.
3.  **Use Contexts for Tests**: When testing unit-sensitive code, use `puw.context` to ensure a deterministic environment.
4.  **Never configure unconditionally on import**: guard with `has_active_policy()`. See "Minimum initialization".

```python
with puw.context(default_form='pint', standard_units=['nm', 'ps']):
    # Test logic here...
    ...
```

## Naming conventions

- **Form names**: Use canonical strings (`'pint'`, `'unyt'`, `'openmm.unit'`, `'astropy.units'`, `'string'`).
- **Dimensionality**: Use standard notation (`'[L]'`, `'[M]'`, `'[T]'`, etc.).

## 6. Performance: Fast-Track Conversions

Generic unit conversion (`standardize`) is powerful but can be slow. PyUnitWizard allows registering domain-specific "Fast-Tracks" for common units.

### 6.1 Registering Fast-Tracks
Host libraries should register their canonical units during initialization (usually in `_pyunitwizard.py`).

```python
import pyunitwizard as puw
puw.register_fast_track("nanometers", puw.unit("nm"))
```

### 6.2 Using Fast-Tracks
Once registered, optimized conversion functions are available under the `fast_track` namespace.

```python
# Instant bypass if obj is already in nanometers
val = puw.fast_track.to_nanometers(obj)
```

### 6.3 Performance Guarantee
Fast-track functions use direct object comparison and "trusted path" guards, making them ideal for high-frequency loops or argument digesters.

Fast tracks do not make a user-facing boundary trusted. Preserve dimensionality,
shape, dtype, and local exception validation unless the caller has already established
those invariants.

## Storing and exchanging quantities (provisional)

When a quantity leaves your library, whether written to a file or database, sent to
another tool, or passed to a frontend, its unit must leave with it, and the receiver
must not have to assume one. Use the `"record"` form (`QuantityRecord`):

```python
record = puw.convert(q, to_form="record")                    # or QuantityRecord.from_quantity(q, field=...)
data = record.to_dict()                                      # sealed, JSON-ready
q = QuantityRecord.from_dict(data).to_quantity(field="...", unit="nm")   # verified, then handshake
```

- A record carries the unit's canonical name and its SI description, both covered by a
  digest. Any change made outside PyUnitWizard fails on read, and there is no default unit.
- Readers declare what they expect (field, unit, dimensionality, kind); a mismatch is an
  error.
- For many small values in one document, use `QuantityRecordBundle`.
- Questions about serializing quantities belong in uibcdf/pyunitwizard#83 (design record),
  not in each consumer. The API is provisional until the 1.0 checklist promotes it.

### Optional record extensions and explicit dialects

The additive 0.29.0 surface remains provisional. `QuantityRecord` supports
tagged heterogeneous data and homogeneous immutable append; the tagged layout
uses a distinct format identifier. HDF5, Zarr and Arrow/Parquet bindings retain
explicit reader handshakes. Partial Zarr verification covers selected chunk
contents; immutable append still copies values; Arrow nulls are refused and
Parquet reads complete files. Consumers retain their own field/schema mapping.

Use `pyunitwizard.dialects.ucum` for explicit case-sensitive physical UCUM codes,
not Pint alias guessing. `validate_unit(unit, code)` verifies the code for
unchanged values; `parse_quantity(values, code, unit=...)` requires a destination.
The optional provider is ucumvert 0.3.2 (Pint >=0.25). For example, biomedical
nanomolar values use `nmol/L`, not the computing alias `nM`. Temperature semantics
are explicit; arbitrary, annotated and nonlinear units are outside the slice.

`pyunitwizard.storage.asdf` stores native Astropy quantities with an additional
sealed `qrec-asdf/0.1` binding using asdf 6.0.0/asdf-astropy 0.11.0. It covers
complete homogeneous multiplicative snapshots; convert affine temperatures
explicitly to Kelvin. Native unsealed archives require consumer-owned migration.

`pyunitwizard.dialects.vocabulary` validates `qrec-vocabulary/0.1` sidecars for
explicit QUDT kinds and QUDT/UO unit IRIs. Its offline catalogue admits hertz,
becquerel and radians/second, with pinned source identities and attribution.
The record's existing kind and named unit must already agree with the explicit
identifiers. Equal SI dimensions never select a scientific kind. UO identifies
units/categories, not quantity kinds; local QUDT/UO correspondences are reviewed
PyUnitWizard alignments, not upstream exactMatch claims.

See the maintained [record extensions](https://uibcdf.org/pyunitwizard/content/user/record-extensions.html)
and [unit dialect contracts](https://uibcdf.org/pyunitwizard/content/user/unit-dialects.html)
for exclusions and provider qualification. These tools do not migrate consumer
schemas, add automatic dialect selection or implement CF calendar/time-origin
coordinates. MolSysSuite owns distribution of updated guide copies to clients.

## Consumer anti-patterns

Avoid these patterns in new code:

- `check(value, dimensionality=...)` followed by `standardize(value)` when
  `ensure_quantity()` expresses the complete boundary contract.
- `get_unit(value) == unit("nm")` merely to detect an already-canonical input; use
  `has_unit()` for that exact question.
- direct access to backend attributes such as Pint's `.units` in scientific logic.
- identity registries, passports, or mutable-object caches whose only purpose is to
  remember that a quantity was canonical. (`QuantityRecord` is not one: it remembers
  nothing about live objects and is verified, never trusted, every time it is read.)
- stripping a standardized quantity with `get_value()` and handing the bare number to
  another tool, file or frontend. Standard units belong to the user's session, so the
  number's unit is not what the receiver assumes; use `to_unit=` or a `QuantityRecord`.
- unconditional `standardize()` or conversion of a quantity constructed locally in an
  already-canonical unit.
- adding `has_unit()` to an unmeasured cold path. The general API is clearer and its
  own canonical path may already be sufficient.

## Adoption and regression checklist

Before changing a consumer path:

1. Identify the boundary: public validation, private normalization, numerical kernel,
   backend adapter, or wire serialization.
2. Record the current error, dimensionality, shape, dtype, form, and identity contract.
3. Measure representative canonical and non-canonical inputs with telemetry settings
   stated explicitly.
4. Add a regression test proving canonical input avoids the expensive general route.
5. Add a regression test proving an incompatible unit is still rejected with the
   consumer's documented error type.
6. Preserve shape and dtype normalization; unit canonicity proves neither.
7. Re-run the focused tests and the consumer's normal full-suite gate.

The optimization is successful only when the canonical path becomes cheaper without
changing non-canonical behavior or weakening validation.

---
*Document created on February 6, 2026, as the authority for PyUnitWizard integration; consumer fast-path policy
updated on August 13, 2026; unit-configuration authority added on August 15, 2026.*
