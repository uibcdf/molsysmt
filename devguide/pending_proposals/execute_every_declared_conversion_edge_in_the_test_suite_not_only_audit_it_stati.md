---
summary: Execute every declared conversion edge in the test suite, not only audit it statically.
issue: uibcdf/molsysmt#181
status: partial
opened: 2026-08-19
closed:
verification: measured
area: [form, convert, tests]
guard:
normative:
blocked_by: []
supersedes: []
---

# Run the conversion graph, do not only describe it

**Reported:** 2026-08-19, from the post-mortem of
[`uibcdf/molsysmt#180`](https://github.com/uibcdf/molsysmt/issues/180): seven public
conversion routes were broken for eleven days with every audit green.
**Status:** partial. Resident-native, MDTraj/OpenMM, MDAnalysis Universe/AtomGroup/
Topology, ParmEd and bounded H5MSM/PDB/SDF/PDBQT/GRO and DCD/XTC coordinate execution profiles are implemented;
remaining external/file/network routes remain debt.

## What

Generate one smoke case per declared conversion edge, over a small shipped system,
asserting only that the conversion completes and returns an object of the declared form.

Not fidelity. Not shapes, units, indexing or `None` semantics — those are the subject of
[Conversion Fidelity and MolSysDict v1](conversion_fidelity_and_molsysdict_v1.md) and are
a much larger claim. This proposal asserts the weakest useful property: **the route
runs**.

## How

The graph is already discoverable. `audit_conversion_fidelity.py` builds it from each
adapter's `_convert_to` map, and the same traversal can emit parametrised cases instead
of a coverage report.

The hard parts are not the traversal:

- **Which system to use per source form.** A `file:prmtop` case needs a prmtop; an
  `openmm.Topology` case needs coordinates supplied, as
  [`uibcdf/molsysmt#180`](https://github.com/uibcdf/molsysmt/issues/180) showed. Some
  forms have no small shipped instance.
- **Soft dependencies.** Edges into `pdbfixer`, `parmed`, `MDAnalysis` and the rest must
  skip cleanly, not fail, when the dependency is absent.
- **Runtime.** `tests/form` already runs 6 772 tests in roughly 270 s on 14 workers.
  Adding up to 561 cases is not free, and some edges download or write files.

## Why

Measured on 2026-08-19:

| | |
|---|---|
| declared conversion edges | **561** |
| adapters declaring them | 92 |
| median edges per adapter | 5 |
| largest | `molsysmt_MolSys` 34, `file_pdb` 23, `string_pdb_id` 20 |
| `convert(` calls in `tests/` | 956 |
| distinct target forms named in `tests/` | 55 |

Coverage exists and is substantial. What does not exist is any statement about *which*
of the 561 edges it touches, so the answer to "is this route exercised?" is unknown
rather than yes or no.

**Both audits over this graph are static, and both say so.**
`audit_conversion_fidelity.py`: *"The compact baseline records accepted non-exhaustive
coverage debt; it is not a claim that those routes are fully verified."*
`validate_form_adapters.py`: *"This static reachability check does not prove correct
values, shapes, units, indexing, `None` semantics, conversion fidelity, decorator
correctness, or iterator output behavior."*

Neither is wrong. The gap is not a defect in either tool; it is that nothing closes it.

**What that cost.** In `e6b20c77c` (2026-08-08, 214 files, *"make a plugin's converters
lazy, and unambiguous to import"*), seven adapters acquired an import of the target
form's identity converter instead of their own. Seven public routes — `nglview.NGLWidget
-> openmm.Topology`, four out of `openmm.Topology`, two out of `string:alphafold_id` —
raised on every call. Both audits stayed green for eleven days.

A smoke case per edge would have failed on the introducing commit. It would also have
caught the two further defects found while fixing #180, neither of which needs fidelity
to detect: a `StringIO().read(text)` misuse raising `TypeError`, and an unguarded
`coordinates.shape[0]`.

## What is measured and what is assumed

Measured: every figure in the table above, by parsing the `_convert_to` dictionaries and
grepping `tests/`.

Assumed, explicitly: that most edges can be exercised from a shipped system. Not
checked — some forms may have no small instance, and that is precisely what a first
measurement pass should establish before any estimate is offered.

Not estimated: the effort. The 2026-08-19 conversation put a figure on a related idea
without measuring it and had to withdraw it; no figure is offered here.

## What was refuted

**A static check in `validate_form_adapters.py`, proposed as the guard for #180 and
withdrawn.** Two rules were tried. Flagging any absolute import of a converter that
shadows a local module produced 52 hits, most legitimate — `MDAnalysis_AtomGroup`
delegating to `MDAnalysis_Universe` is by design. Narrowing to *identity* converters
looked sharper and still flagged `file_h5msm` and `file_pdb`, whose target converters
deliberately accept a path; those routes were run and all succeed.

What separates the defect from the legitimate cases is whether the imported converter
tolerates a foreign item, which is behavioural and invisible to a static rule. That
failure is the argument for this proposal: the property in question only exists at run
time, so the check has to run.

## Scope and exclusions

In scope: one executable case per declared edge, asserting completion and returned form.

Out of scope:

- Fidelity of the converted content — [Conversion Fidelity and MolSysDict
  v1](conversion_fidelity_and_molsysdict_v1.md).
- Replacing either static audit. They answer a different question, cheaply, and should
  stay.
- Transitive routes. Only edges declared in a `_convert_to` map.

## Acceptance criteria

- Every declared edge is either exercised or explicitly listed as not exercisable, with
  the reason.
- The list may only shrink, in the idiom already used by
  `form_attribute_delivery_baseline.json` and `tier1_conversion_fidelity_baseline.json`.
- Missing soft dependencies skip; they do not fail.
- Introducing #180's defect again fails the suite.

## Provenance

MolSysMT at `bc42b2eaa`, 2026-08-19. Edge counts from the `_convert_to` dictionaries in
`molsysmt/form/*/__init__.py`; test counts from `tests/`; timing from
`pytest tests/form -n 14 --dist loadfile`.


## First executable profile — 2026-10-22

At baseline cdf7808e1, discovery reports 96 forms and 596 declared direct edges.
The new resident-native-v1 profile selects 41 edges among thirteen native and
dictionary forms. Each case executes the declared adapter with digestion enabled
and its public conversion route on fresh inputs. The two harness controls
reject callable exceptions and wrong output forms. The inventory audit is
explicitly non-executing and independent of capability visibility settings.

The other 555 edges are individually listed as accepted unexecuted debt for
this profile, with fixture/profile reasons. This is not a claim that no existing
adapter test exercises them, nor that they are impossible to execute. New routes
must be covered or explicitly accounted for; retired/newly covered debt fails
the audit until removed. The inventory has no automatic baseline rewrite route.

The first run found two genuine digest metadata defects, tracked and repaired
under uibcdf/molsysmt#418. Neither failing edge was skipped or removed from the
profile. Mirrored adapter regressions fail before the repair (four failed, two
passed) and preserve copy policy and foreign-form rejection after it.

```bash
python -m pytest tests/conversion_truth tests/form/molsysmt_MolecularMechanics tests/form/molsysmt_MolecularMechanicsDict devtools/tests/test_audit_conversion_execution.py --receptor=llm -n 12
```

Result: 194 passed, no skips, 17.77 seconds; four expected legacy H5MSM warnings.
Linux x86_64, Python 3.14.7, NumPy 2.4.6, pytest 9.1.1. Source development evidence,
not installed release qualification. The [operational guide](../conversion_execution.md)
records current commands, scope and expansion obligations. No fidelity or
scientific-accuracy guarantee follows from output-form smoke coverage.

Remaining work: source fixtures and executable profiles for external objects,
file/string formats and separately marked network identifiers, with honest
optional-dependency handling. #181 stays partial; #334 release coordination is
unchanged. The bounded block does not satisfy whole-graph execution acceptance.

Final combined regression on 2026-10-22 executes the scientific suite and registry
controls, conversion truth, mechanics adapters, inventory audit and real-takeaway
rendering controls: **587 passed**, zero skips/failures, 54.75 seconds, with twelve
workers and Pytest Receptor. Seven expected legacy H5MSM warnings remain. Command:

```bash
python -m pytest devtools/tests/test_validate_scientific_evidence.py devtools/tests/test_execute_scientific_evidence.py devtools/tests/test_audit_conversion_execution.py devtools/tests/test_course_takeaway_rendering.py tests/scientific_truth tests/conversion_truth tests/form/molsysmt_MolecularMechanics tests/form/molsysmt_MolecularMechanicsDict --receptor=llm -n 12
```

All fourteen fast release gates, full-package Ruff check and format verification
also pass. No new release matrix, artifact production or publication is implied.


## Resident MDTraj/OpenMM expansion — 2026-10-22

The next bounded profile extends both graph axes with `mdtraj.Topology`,
`mdtraj.Trajectory`, `openmm.Topology` and `openmm.Modeller`. The profile is now
`resident-native-engines-v2`: 70 declared edges (29 additional) and 526 explicitly
unexecuted edges, still within the 596-edge graph. Only newly covered edges were
removed from the debt inventory; no new exception or accepted failure was added.

External water inputs use each provider's own topology API and literal
three-atom coordinate arrays. Native inputs remain fresh four-atom systems.
Topology-only sources receive explicit unit-bearing coordinates for targets
that require geometry. Setup skips a provider-specific case only if the needed
optional package is genuinely unavailable; conversion exceptions propagate.
The direct/public reachability assertion is unchanged and does not certify
fidelity. The original thirteen-form native subset remains covered.

Execution found two broken cross-engine container routes and a nested topology
selection route, recorded under uibcdf/molsysmt#419. Investigating the otherwise
passing topology-to-trajectory route's unit-stripping warnings exposed silent
tenfold coordinate scaling for angstrom input, ignored atom selection and a
lost explicit cell, recorded under uibcdf/molsysmt#420. Neither defect was hidden
by excluding its edge. Mirrored conversion guards add physical values, selected
coordinates, source-order duplicate selection and box checks beyond the smoke
profile's weaker output-form promise.

The focused updated selection passes 100 cases without warnings. The independent
original #420 guards first produce six failures and two passing nanometer
controls; the original cross-engine guards produce eight failures. Nested subset
controls additionally reproduce two failures before correcting the source-form
import. These negative runs distinguish repaired runtime defects from broader
scientific or format-fidelity claims.

The conversion tutorial and Native Forms course module now explain full-source
coordinate axes, explicit units and the single-structure Modeller boundary.
Only Markdown source text changes: executable cells, saved outputs, execution
counts, notebook/cell metadata and cell IDs are identical to the baseline.
No full notebook re-execution is claimed for prose changes. The operational guide
is updated; #181 remains partial pending external/file/string/network profiles.

### Expanded qualification

The full relevant regression command and environment are retained in the
[receipt](../../devtools/data/conversion_execution_engines_20261022.json):
2,178 passed, zero skips/failures, 123.67 seconds. Ten existing dummy-PDB-cell
warnings and five legacy H5MSM notices remain. A separate final doctest passes.
The full documentation build exits 0 with 711 warnings and no errors, without
new warning families or a whole-site cleanup claim. All fourteen fast gates
and applicable Ruff check/format controls pass. MDTraj 1.11.1 and OpenMM 8.6.1
were already installed; no dependency version or installed environment changes.

The repaired defects are archived under their own issue identities. This
profile is a more useful execution baseline, not whole-graph completion:
526 edges still require profiles and fixtures, so #181 remains partial.


## H5MSM schema-aware expansion — 2026-10-22

The `resident-h5msm-v3` profile adds `file:h5msm` and
`molsysmt.H5MSMFileHandler` to the declared graph rectangle: 82 selected edges,
including 12 additional disk/handler edges, and 514 explicitly unexecuted edges
out of the unchanged 596-edge graph. Only these newly exercised edges are removed
from debt. The native/engine and disk modules partition the selected routes by
source/target form, using one inventory. Debt reasons now use profile-independent
wording to avoid rewriting them for each legitimate expansion.

Inspection confirms the intended version boundary: low-level registered adapters
use the legacy 0.4 schema, while public `convert` writes 0.5 and reads modular data
before resident dispatch. The handler deliberately supports only 0.3/0.4. The
profile tests those supported paths without claiming raw-adapter 0.5 parity or
changing the handler. Fresh rich native fixtures supply complete hierarchy,
coordinates, cells and time; temporary handler sources/results are closed under
explicit ownership and their HDF5 identifiers are checked.

Nineteen disk/schema cases pass: twelve direct/public edge witnesses, five public
modular-domain combinations, a joint geometry/analysis remap, and a negative
handler-target control. Modular cases retain domain absence, named parallel
observations, occurrence indices, source maps and evaluated-empty/unevaluated
coverage. The remap selects atom indices [2, 0] in source order and structure
indices [2, 0, 2], checking both quantities and result axes. No scientific-method
or exhaustive H5MSM-field fidelity claim follows.

Initial new-test failures were harness mistakes: source maps are object metadata,
whereas occurrence indices are exposed by the public query dictionary. The guards
were corrected to the actual public interfaces; no production behavior or expected
numeric values were changed. The final focused disk module passes 19 cases with
17 expected legacy-read warnings. No new runtime defect has been established in
this block. Existing H5MSM and interaction workflow regressions are run separately.

### H5MSM regression qualification

```bash
python -m pytest tests/conversion_truth tests/form/file_h5msm tests/form/molsysmt_H5MSMFileHandler tests/native/test_h5msm_file_handler.py tests/interactions/test_h5msm05.py tests/interactions/test_public_molsys_h5msm_workflow.py tests/interactions/test_software_provenance.py devtools/tests/test_audit_conversion_execution.py --receptor=llm -n 12
```

Result: **1,488 passed**, zero skips/failures, 31.57 seconds. The 654 warnings
are all expected legacy reads: 649 for 0.4 and five for 0.3, retaining the
migration guidance. Additional software-provenance controls verify the original
producer survives a different writer/reader; the new synthetic analysis also
retains an explicitly supplied producer marker, method, parameters, measurements
and units rather than inheriting the current installed version at read time.

The [receipt](../../devtools/data/conversion_execution_h5msm_20261022.json)
records scope, commands, versions and outcomes. The updated developer testing
page renders in a focused MyST/Sphinx project with zero diagnostics. No full-site
warning inventory, notebook execution, dependency changes or installed-pair
qualification is claimed. H5MSMFileHandler capability and all production code
remain unchanged. #181 remains partial; remaining routes include other external,
file/string and network profiles. Completing them all is not a newly imposed
pre-1.0 release requirement.

The final profile-only command (both execution modules and inventory controls)
passes 98 cases in 16.69 seconds, with no skips/failures and 17 expected 0.4
warnings. All fourteen fast gates pass. Whole-repository Ruff check and format
checks pass; the final whitespace-only formatting correction preserves the test
module AST exactly and does not change the retained outcomes.

## PDB file/text/handler expansion — 2026-10-22

The `resident-h5msm-pdb-v4` profile adds three PDB forms and 32 declared edges:
114 selected edges out of 596, leaving 482 individually listed unexecuted edges.
The literal local water input has two distinguishable structures and CONECT
records. Native and engine sources have explicit coordinates; topology-only
sources receive matching full-source quantities. Each edge executes directly
and through public `convert` with a fresh source/output, normal digestion and
explicit handler ownership. A separate guard checks the three executor modules
partition the selected graph exactly once.

After correcting two harness mistakes (the handler is exported by `native`,
and HETATM is a valid coordinate record), the initial profile reproduces four
runtime failures. They became uibcdf/molsysmt#422 (file destination argument),
uibcdf/molsysmt#423 (two wrong PDB export delegations), and uibcdf/molsysmt#424
(unsupported closed buffer passed to MDTraj). A subsequent resource probe
reproduces a separate successful-conversion scratch leak, uibcdf/molsysmt#425.
All are repaired with source adapters and existing native/PDB/MDTraj tools;
no new scientific method or chemical inference rule is introduced.

Mirrored regression tests compare destination bytes, atom names and positions
for nonconsecutive selections, native source ownership, equivalent nm/angstrom
inputs, retained multiple structures and explicit periodic cells. Scratch tests
check actual file and parent-directory retirement on return, reader exceptions
and KeyboardInterrupt, directly and publicly. Duplicate atom indices in native
chemistry are not newly supported; the tests use the existing unique subset
contract. Requested structure order and repetition are exercised in MDTraj.

The expanded regression passes **2,284 tests**, no skips/failures, 98.67 seconds
using 12 workers and Pytest Receptor (23 legacy H5MSM notices and one existing
cross-chain warning). The final focused profile/repair selection passes 175
cases in 18.15 seconds plus the separately run partition guard; six adapter
doctests also pass. The User Guide conversion/Cookbook pages and Common Core
Module 1 are re-executed successfully; the developer testing page renders with
zero diagnostics in a focused MyST/Sphinx project. The initial notebook attempt
was blocked at local socket creation by the sandbox; the authorized rerun passed.

The [receipt](../../devtools/data/conversion_execution_pdb_20261022.json) records
the commands, versions and bounds. #181 remains partial. No installed-pair,
whole-graph, full PDB-field or new scientific accuracy certification follows;
release selection/publication remain governed by #334.

### PDB CI signature follow-up

Ordinary CI run 39879357399 rejects the first PDB commit at its parent-signature
comparison: the destination alias had moved out of its original positional slot.
The follow-up restores the six original positional parameters and adds only
keyword-only `output_filename`. A function-specific intentional-addition waiver
names #422 and the executable contract guards; the validator is unchanged.
The destination regression/doctest selection passes eight cases, and comparisons
against both the rejected commit and the original pre-change API pass. This
corrects the initial CI failure without treating local fast gates as CI success.

## SDF/PDBQT execution expansion — 2026-10-22

The `resident-files-v5` profile adds `file:sdf`, `file:pdbqt` and
`string:pdbqt_text`: **133 selected edges out of 596**, leaving 463 individually
listed unexecuted edges. Nineteen additional edges have two witnesses each:
V2000/V3000 SDF or rigid/ligand PDBQT. All 38 cases execute their direct and
public routes with fresh local inputs and named destinations. The executor
partition guard includes the fourth module and checks no selected edge is lost
or counted twice.

Literal witnesses are reused from the existing independent format-contract
suites. Native writer sources are prepared through the current reader and are
explicitly not independent writer oracles. They provide complete SDF chemistry,
or declared AutoDock4 labels/charges and a separately retrieved ligand tree.
No preparation, typing, graph completion or unrequested tree loss is inferred.
Identity files retain their exact bytes. Supplementary checks compare literal
atom types, isotopes, formal charges, bond roles/orders, source serial strings,
nm positions and mechanics fields. A new-test expectation was corrected to the
actual `get` contract for wholly unknown formal charges: None, not a list of None.
This was a harness correction, not a chemical behavior change.

### Dependency-isolation defect found by execution

A fresh-interpreter sentinel retaining find_spec availability queries but
rejecting actual engine module creation found uibcdf/molsysmt#426: recognizing
explicit `pdbqt_text:` used the generic string sweep and reached the unrelated
RDKit SMILES parser. Conversion still succeeded after the caught ImportError;
a simple successful-output assertion would have missed the unwanted dependency.
The generic repair indexes declared prefixes in the form catalogue and still
confirms candidates through their actual registry-backed detectors. Extension
priority, rejected-candidate fallback, detector errors and dynamic registry
behavior remain guarded. No parser, public signature or scientific method changes.

The final sentinel executes every direct/public witness without attempts to load
RDKit, MDAnalysis, MDTraj, OpenMM or Vina. The full regression, including the
all-forms recognition battery, registry integration, real Vina example files,
independent RDKit/MDAnalysis readers, Vina parser acceptance, chemistry/unit
controls and AutoDock typing regressions, passes **1,015 tests**, zero
failures/skips, in 52.00 seconds with 12 workers and Pytest Receptor.

The [receipt](../../devtools/data/conversion_execution_docking_20261022.json)
records actual versions, commands and 47 warnings. These include the previously
unexplained ndarray-size warning retained under uibcdf/molsysmt#237 for the
installed-environment review; fresh provider imports still do not reproduce it.
The public get_form doctest and two affected User Guide/course notebooks pass;
the developer testing page renders with zero diagnostics in a focused project.
No full-site warning recount, format-scope expansion or installed-pair
qualification is claimed. #181 remains partial and #334 still owns release gates.

## SDF input variants extended — 2026-10-22

The same 19 docking-format edges now use four SDF variants (V2000, V3000,
legacy blank version and declared zero valence), or two PDBQT variants. This
produces 48 cases, each executed directly and publicly with fresh inputs. The
actual-loader isolation subprocess executes all 48 cases. Extra assertions check
retained H inventory and disabled implicit-H permission. The grammar extension
and independent original-file tests belong to uibcdf/molsysmt#215.

The graph profile remains `resident-files-v5`: 133 selected / 596 declared edges,
463 explicit coverage-debt edges. More witnesses strengthen covered routes;
they do not count as additional conversion edges or close #181.

## MDAnalysis Universe expansion — 2026-10-23

The `resident-files-v6` profile adds seven declared routes: Universe identity,
PDB, MDTraj, MolSys, Topology and Structures outputs, and PDB-to-Universe.
It now selects **140 of 596 edges**, with 456 individually listed coverage-debt
edges. Only the seven newly covered routes leave that debt inventory; no graph
edge is removed or added. Resident/PDB executors remain a disjoint partition.
Fresh provider-native water fixtures carry three atoms and two distinguishable
structures, explicit topology and cells, angstrom coordinates and degree angles.
MDAnalysis setup skips only if the optional provider is unavailable.

Execution found two argument-boundary defects under uibcdf/molsysmt#432: an
unvalidated boolean writer flag and an ndarray/list mismatch for direct selected
PDB output. Fourteen mirrored guards protect early rejection before writer or
destination changes, valid single/multiple-structure output and literal selected
coordinates. The original controls had eleven failures and three passes; the
repair restores ordinary validated delegation rather than bypassing digestion.

The combined regression passes **379 tests**, zero failures/skips, in 34.31 seconds
with twelve workers and Pytest Receptor. All 27 warnings are legacy H5MSM notices.
It includes the entire conversion-truth suite, MDAnalysis adapters, atom-map
composition, execution-inventory controls and argument contracts. The atom-map
digester formatting correction is included in this execution; earlier CI rejected
its formatting even though lint passed. Whole-checkout Ruff lint and formatting
now pass, as do the fourteen fast gates.

The [receipt](../../devtools/data/conversion_execution_mdanalysis_20261023.json)
records versions, commands and tested source hashes. #181 remains partial: this
is bounded route execution, not all-attribute fidelity or installed/release
qualification. #334's release pause and external-package gates remain unchanged.


## PDBQT handler execution extension — 2026-10-23

The profile is now `resident-files-v7`: 149 selected out of 605 declared edges,
with 456 individually listed unexecuted edges unchanged. Nine newly declared
PDBQT handler routes are executed, not added to accepted debt. The docking
executor owns file/text-to-handler and all seven handler outputs, while the
native executor excludes the technical handler to keep the partition disjoint.
Rigid and ligand witnesses exercise direct/public routes, literal values,
source text identity, tree-loss authorization and resource closure. The fresh
optional-engine guard includes every new route. These are bounded execution
and value controls, not large-file throughput or full conversion-graph coverage.
The [operational guide](../conversion_execution.md) owns the current commands;
#181 stays partial for the remaining routes.

### Validation receipt — 2026-10-23

The combined PDBQT/known-source poses/naming/atom-map/conversion execution,
argument/plugin and preparation-tool selection passed **661 tests** in
39.94 seconds with `--receptor=llm -n 12` (32 warnings: 25 legacy-H5MSM,
6 MDAnalysis mass deprecations and the known optional binary-size warning).
The final shaped-empty-ID follow-up is covered by the handler guard. The
four public-tool/reader doctests passed; the file-reader example also passed
again after using its own strict file namespace. Both maintained course modules
executed successfully. All 14 fast repository gates passed. No full scientific
or installed release matrix was run, and no large-file benchmark is claimed.

The machine-readable scope, source hashes and limitations are recorded in
[`pdbqt_handler_20261023.json`](../../devtools/data/pdbqt_handler_20261023.json).

## MDAnalysis AtomGroup and Topology extension — 2026-10-25

The `resident-files-v8` profile selects **157 of 606 declared edges**, leaving
449 explicitly listed unexecuted edges. The inventory immediately before this
extension was 150/606 with 456 deferred edges; the earlier 149/605 receipt records
its own dated graph. Only the seven newly selected routes are removed from debt:
the four AtomGroup outputs, the two MDAnalysis.Topology outputs and
PDB-to-MDAnalysis.Topology. No converter or declared route is changed.

The resident fixture returns a partial reordered AtomGroup with parent indices
`[2, 0]`, or a copied provider topology. The existing PDB executor supplies its
literal water record. Separate direct/public contracts test two local selection
orders against a four-atom, two-group Universe, selected structures `[2, 0]`,
retained bonds, source labels, native string IDs and nm geometry. They also check
that source coordinates and the source trajectory cursor are unchanged.

An initial test incorrectly expected native extraction to preserve the requested
atom order. Inspection confirmed that `Topology.extract()` sorts source atom
indices and the Universe-to-MolSys converter applies the same ordering to both
topology and coordinates. The corrected oracle explicitly checks this established
native contract as well as MDAnalysis's requested-order output. No ordering
semantics were changed, and no converter defect was confirmed in this extension.
PDB-to-provider topology additionally checks literal names, labels, group count
and CONECT bonds without comparing against another MolSysMT conversion.

The regression command in the [receipt](../../devtools/data/conversion_execution_mdanalysis_subsets_20261025.json)
passes **416 tests**, zero failures or skips, in 35.27 seconds with twelve workers
and Pytest Receptor. The 37 warnings are 28 legacy-H5MSM notices and nine provider
PDB default-field/cell notices. Whole-checkout Ruff lint and formatting and all
14 fast gates pass. The audit reports 157 planned routes; the parametrized runtime
tests provide the separate execution evidence. #181 remains partial. This is
bounded local source qualification, not an installed-pair, full-graph or release
qualification; #334's publication pause is unchanged.


## ParmEd execution and selection extension — 2026-10-26

`resident-files-v9` selects **172 of 606 edges**, with 434 explicitly deferred.
Adding `parmed.Structure` executes fifteen additional routes; none is accepted
as new debt, and the declared graph is unchanged. A fresh provider-native water
structure supplies explicit atoms, bonds, partial charges, two coordinate sets
and two distinct cells. The PDB executor owns the incoming/outgoing file routes;
the resident executor owns the other thirteen. Required optional providers skip
only at setup, including OpenMM where it is an intermediate topology dependency.

The initial fifteen-route execution failed three cases and passed twelve in
14.17 seconds. It exposed foreign identity-adapter dispatch, an invalid converter
import and an incorrect getter keyword, now guarded by uibcdf/molsysmt#463.
Independent selected-value tests also exposed topology/coordinate atom-order
mismatch and cells left unselected or reduced to the first structure. Those
repairs and shared-cell handling are tracked separately by uibcdf/molsysmt#464.
No extra converter is declared and no new scientific method is introduced.

The final regression passes **2,514 tests**, zero failures or skips, in 142.33
seconds with twelve workers and Pytest Receptor. It covers the entire conversion
truth suite, ParmEd/MDTraj/OpenMM/MDAnalysis adapters, execution-plan controls and
argument contracts. The 43 warnings comprise 25 legacy-H5MSM notices and eighteen
provider PDB cell/default-field notices. Four converter doctests pass in 10.38
seconds; the Cookbook and Common Core module execute in 21.7 and 19.7 seconds.
Foundations and form-adapter pages state the preserved fields, source atom order,
structure-list ordering, units and first-selected-structure Modeller behavior.

The [receipt](../../devtools/data/conversion_execution_parmed_20261026.json)
records commands, provider versions, tested hashes and exclusions. #181 remains
partial, and uibcdf/molsysmt#120 retains directional fidelity debt, including the
native MolSys-to-ParmEd topology projection. This does not qualify an installed
package pair or authorize a release; #334's publication pause is unchanged.

Whole-checkout Ruff lint/format and all fourteen fast gates pass. The full HTML
build exits zero but emits ten schema ERROR diagnostics from five pre-existing
course notebooks outside the edited pages, now recorded under uibcdf/molsysmt#144.
This is not a clean-site build claim. The two updated executable notebooks and
four converter doctests remain separately successful.

## GRO execution and source-ownership extension — 2026-10-26

`resident-files-v10` selects **194 of 606 declared edges**, with **412**
explicitly deferred. All 22 newly selected routes involve file/native GRO or
the OpenMM/MDTraj GRO readers. The graph is unchanged. A fifth dedicated
executor owns this slice; the partition guard proves no selected edge is
omitted or counted twice. The baseline removes only these 22 debt entries.

Initial direct/public execution identifies four failing default bridges, fixed
under uibcdf/molsysmt#476. Independent selected-value guards identify OpenMM
topology/coordinate atom misbinding and consumed MDTraj readers, fixed under
uibcdf/molsysmt#477. Default public coordinate delivery also needed its existing
advertised system-level getter. Repairs reuse native MolSys extraction and
owning copy/read tools; no main Iterator, scientific method, dependency floor,
new production edge or chemical store is changed.

The regression `python -m pytest tests/form/file_gro tests/conversion_truth
 devtools/tests/test_audit_conversion_execution.py --receptor=llm -n 12` passes
**437 tests**, zero failures/skips, in **36.15 seconds**. Its 21 warnings are
intentional legacy-H5MSM notices. Two doctest modules pass in 9.01 seconds;
491 raw notebook-schema cases pass in 8.33 seconds. Ruff lint/format and all
14 fast gates pass. Incremental HTML compilation exits 0 with **zero errors
and 21 warnings** under the existing uibcdf/molsysmt#144 debt.

The six changed notebooks contain prose-only edits: exact comparison against
HEAD retains all code, outputs, execution metadata and cell identities, so
unchanged examples are not claimed as newly executed. The corrected handler
guide describes actual entry fields, independent-copy ownership and first-entry
native reading bounds instead of an unimplemented writer/streaming workflow.

The [receipt](../../devtools/data/conversion_execution_gro_20261026.json) records
commands, actual provider/environment versions, code/input hashes, old/new route
sets, failed attempts and conservative limits. Native handlers remain resident
single-entry readers; the copied MDTraj cursor starts at the beginning of the
same backing file, while queries preserve caller position and share topology
read-only. No large-file benchmark, installed-pair, complete conversion graph,
chemical-preparation or release qualification is claimed. #181 stays partial.


## DCD/XTC coordinate execution extension — 2026-10-27

`resident-files-v11` selects **206 of 606 declared edges**, with **400** explicitly
deferred. Twelve added cases cover DCD/XTC paths, native coordinate output from
open readers, legacy/public H5MSM serialization, whole-file identities and the
MDTraj trajectory-to-XTC writer. The graph is unchanged. The sixth executor is
partition-checked so no selected edge is omitted or counted twice.

The first twelve-edge execution passes ten and fails both file identities because
their output_name keyword disagrees with the public dispatcher and extraction.
The correction is tracked under #502, reuses the existing file-copy owner and
retains the original positional destination alias while adding keyword-only
output_filename. Unsupported subset-file serialization now refuses before
writing; native/H5MSM selected coordinate routes remain supported.

Independent provider-written literals protect raw atom-list order, repeated and
nonconsecutive structure indices, varying triclinic cells, XTC time/step labels,
non-default application length units and caller reader position. DCD header/time
variants and reader cloning are separate unqualified capabilities. Four declared
reader-construction/identity edges remain explicit debt, not skipped new cases.

The expanded regression passes **485 tests** in 39.32 s without skips/failures;
the final focused run passes **38 checks**, including four real copy doctests and
the additional positional-alias cases, in 14.24 s. Intentional legacy-H5MSM
warnings remain visible. All fourteen fast gates and applicable static checks
pass. Both Cookbook blocks execute. Foundations, file/reader Toolbox pages and
Common Core Module 19 describe file ownership and selected native/H5MSM output.
All code/output cells in the five prose-edited notebooks are preserved exactly;
their unchanged examples are not requalified. Notebook-schema checks pass 496
cases; incremental HTML exits zero with existing warning debt preserved.

The [receipt](../../devtools/data/conversion_execution_trajectories_20261027.json)
records commands, source/input scope, provider versions, hashes, failed attempts
and exclusions. #181 remains partial. No complete-graph, installed-pair,
cross-platform, memory/runtime benchmark or release qualification is claimed;
#334's publication pause remains unchanged.

## CIF and BinaryCIF file routes — 2026-12-05

`resident-files-v13` selects 242 of 590 declared edges. The 16 additions
cover CIF and BinaryCIF, with and without gzip, to `MolSys`, `Topology`,
`Structures`, and H5MSM. The partition test requires every selected route
to belong to exactly one executor. The historical inventory at `84cc7e2ce`
had 620 edges. The removal of NGLView accounts for the 30 retired edges.
The four file-copy and four container routes remain deferred in the
execution profile.

The two-structure fixture keeps deliberately out-of-order atom IDs,
distinct author and label atom names, an insertion code, and an explicit
covalent link. Each edge is invoked directly and through `convert()` on the
same deposited values. In-memory checks cover the returned form and the
axes it owns. H5MSM checks reopen and compare both the legacy 0.4 direct
output and the public 1.0 output. The input bytes are checked after each
call.

The direct compressed CIF writer now checks the registered source form.
The two BinaryCIF readers normalize path objects at the parser boundary.
The native reader warns about new declared bonds only when the endpoints
have different chain indices. Both warning cases retain the declared
bond and its evidence.

The [execution receipt](../../devtools/data/conversion_execution_cif_20261205.json)
records the Linux/Python 3.14 regression run, the eight unchanged original
3WU2/5XNL cases and the mapped 1BRS ionic control. The receipt identifies
the exact source commit and distinguishes the static route inventory
from executed checks. The broader run has three missing-PyTraj failures.
The same three tests fail with the same missing-provider diagnostic on
the 0.24.0 source tag in this environment. The focused CIF suite passes.
[Forgejo #29](https://git.uibcdf.org/MolI/molsysmt/issues/29)

## CIF file copies and parser outputs — 2026-12-05

`resident-files-v14` selects 250 of 590 declared edges. The eight
additional edges cover same-format copies and conversion to the
mmCIF data container for all four CIF and BinaryCIF file forms.
Copies reproduce the source bytes in the requested output file.
Container checks compare deposited atom IDs, label and author
names, model indices, insertion codes, coordinates and the
declared covalent endpoints. The route partition counts all 24
CIF file edges once in the execution profile.

The PyTraj bond-seam tests now check for that optional provider
before calling it. The empty-connectivity checks of the other
adapters run independently. The PyTraj checks retain the same
chemistry assertions when PyTraj is present.
[Execution evidence](../../devtools/data/post_024_engine_and_conversion_20261205.json)

## OpenMM PDBFile exports

On 2026-12-11, `resident-files-v26` covers 300 of the 590 declared routes.
The 290 other routes remain outside this execution profile. The added
[eight direct and public conversions](../../tests/form/openmm_PDBFile/test_conversion_axes.py)
cover all exports from `openmm.PDBFile`. The control uses a loaded
three-model hierarchy with explicit bonds, with and without a cell.
It checks retained labels, remapped bonds, coordinate rows and cell vectors
against OpenMM. The MDTraj topology control checks names, groups and chain
labels. It makes no claim of source serial number preservation.

The first run on Linux/Python 3.14.10 with OpenMM 8.6.1 and MDTraj 1.11.2
failed eight cases. Public conversion treated the optional `syntax` argument
as missing for MDTraj Topology. Native MolSys and Structures also lost their
atom dimensions when zero models were requested. The adapter now declares
its optional argument and constructs the selected native coordinate domain
directly. Recorda confirms the executed adapter and empty structure indices
after reopening the journal. The [inventory audit](../../devtools/scripts/audit_conversion_execution.py)
checks the partition separately from the execution tests.

The [coordinate delivery recipe](../../docs/content/user/cookbook/delivering_coordinates.md)
also exposed a separate composition failure. With a companion box, converting
an OpenMM topology and selected coordinates to PDBFixer used an intermediate
native extraction that rejected repeated atom indices. The direct import now
applies the companion cell to the copied topology, keeping the first selected
pose and cell together. [Import controls](../../tests/form/openmm_Topology/test_pdbfixer_conversion.py)
check source preservation, labels and different cells per structure.
The final targeted run passed 424 tests, including the conversion profile
partition, coordinate delivery examples, composition and Recorda controls.
The public `convert` doctest also passed separately.
[Forgejo #29](https://git.uibcdf.org/MolI/molsysmt/issues/29)

## OpenMM runtime exports

On 2026-12-11, `resident-files-v27` covers 315 of 590 routes. The other
275 remain outside the profile. The [runtime tests](../../tests/form/openmm_Simulation/test_runtime_exports.py)
exercise nine Simulation, three Context and three State routes directly
and through public dispatch. Twelve reach another form. The three
same-form routes require unrestricted axes and `copy_if_all=False`.
[Independent runtime copies](https://git.uibcdf.org/MolI/molsysmt/issues/71)
remain a separate requirement.

The original Simulation and Context exports dropped velocities. An
out-of-order atom selection could also pair a PDB atom with another
particle's position. The Reference fixture uses four distinguishable
particles, different topology and Context boxes, a nonzero time and a
known step. The tests compare coordinates and velocities by source index,
reopen PDB output at file precision, and check a detached PDBFixer pose
at OpenMM precision. [Resource checks](../../tests/form/openmm_Simulation/test_bridge_resource_lifecycle.py)
cover capture failure, constructor failure and success without PDB scratch.

The controls also check a single state capture, missing positions or
velocities, forces alone, empty and repeated axes, changed standard units
and rejection of mismatched particle counts. Reopening Recorda verifies
the requested and retained axes, captured fields and object ownership.
The [conversion audit](../../devtools/scripts/audit_conversion_execution.py)
checks the inventory partition separately from these scientific assertions.

On Linux with Python 3.14.10 and OpenMM 8.6.1, the targeted run passed
1,421 tests across the runtime forms, related OpenMM and PDBFixer routes,
attribute dispatch, Recorda, documentation and profile partition. A final
overlapping run of 152 tests passed after adding explicit PDB destination
and empty-selection checks. These include a pre-existing destination that
must survive a rejected write, the cookbook example and both conversion
doctests. The runs used pytest-receptor with a single worker and no GPU.
[Forgejo #29](https://git.uibcdf.org/MolI/molsysmt/issues/29)

## Resident atom axes and native routes

On 11 December 2026, `resident-files-v28` adds seven direct and public
cases to the profile. MDTraj Trajectory supplies both sequence strings,
Biopython Seq and SeqRecord, and PDBFixer. OpenMM Modeller supplies System
and Simulation. This brings the planned inventory to 322 of 590, with 268
outside the profile. The existing MDTraj to Modeller edge needed a stronger
test even though it was already counted.

At `5e7703e57` a three-atom control with distinct positions showed eight
mismatches in twelve permutations per external topology and destination.
OpenMM and MDTraj projected their inventories in source order while the
companion coordinates followed the requested order. The two orders can be
different even when preflight reports chemical equivalence. The new
[permutation controls](../../tests/conversion_truth/test_resident_inventory_coordinates.py)
exercise three topology sources, three destinations and two time profiles.
Each combination checks all twelve nonrepeating selections of size two or
three against the input. Additional controls cover repeated atoms,
explicit coordinates, PDBFixer and a selected periodic cell.

The [resident export tests](../../tests/conversion_truth/test_resident_sequence_and_pose_exports.py)
compare every selected position of reversed pentalanine with its source,
check mixed sequence subsets and inspect engine parameters. OpenMM
Modeller and MDTraj Trajectory previously produced coordinate errors up to
1.5199 nm on routes to Simulation and Modeller respectively. Both now
reproduce the source positions exactly in these controls.

### Native route experiment

Run `python devtools/scripts/audit_native_conversion_routes.py --pilot`
from the repository root. The [inventory and decision criteria](../forms_and_conversions.md#choosing-a-native-route)
distinguish declared graph paths from tested equivalence. The pilot uses the
first pentalanine structure with synthetic, nonpositional serials and chain
labels. It reverses the requested order of all 62 atoms. On Linux with
Python 3.14.10 the following medians were measured in milliseconds over
three warm calls. These observations describe a small resident workload.

| MDTraj Trajectory destination | Direct | Through MolSys | Through Topology |
| --- | ---: | ---: | ---: |
| OpenMM Modeller | 2.54 | 123.46 | Requires coordinates |
| PDBFixer | 12.63 | 158.54 | Requires coordinates |
| One-letter sequence | 1.12 | 119.25 | 94.09 |
| Three-letter sequence | 0.82 | 120.94 | 94.73 |
| Biopython Seq | 1.10 | 122.91 | 97.52 |
| Biopython SeqRecord | 1.02 | 119.46 | 95.39 |

All sequence values agreed. For OpenMM Modeller, peak Python allocations
were 126,279 bytes direct and 280,328 through MolSys. For PDBFixer they
were 534,835 and 696,889. Both pose routes preserved labels, bond endpoints,
atom IDs and coordinates in this pilot. Full chemistry was outside its scope.
PDBFixer through MolSys uses the chain name by default. The direct route
uses the chain ID. Passing `pdb_chain_id="chain_id"` on the second leg
preserves the tested one-character IDs.

Before the precision correction, PDBFixer through MolSys introduced up to
0.00004986 nm of PDB rounding. The adapter now verifies parsed atom count,
serials and rounding before restoring single-location coordinates and IDs.
PDB connectivity interpretation remains active. Alternate locations retain
the parser's choice and precision. Recorda identifies the position source
and counts restored and parser-only bonds.

Keep thin direct adapters for these measured routes. Reuse their inventory
and sequence operations across destinations. The next replacement trials
should prioritize duplicate file parsers and outputs that already materialize
native data. Require separately measured large-system memory, capability
and fidelity before changing dispatch. The experiment retires no routes.

### Verification on Linux with Python 3.14.10

The expanded conversion and neighboring checks passed 1,159 cases and
skipped three PyTraj cases because that optional package was absent.
A separate run of 2,396 checks loaded two revisions of an OpenMM helper
during development. Four PDB exports failed to import the new symbol.
The clean-process rerun covering those four cases passed 324 checks and
skipped the same three PyTraj cases. The campaigns overlap. The inventory
count above describes route coverage in the test plan, not a complete
suite or a release qualification. Tier 1 still has 42 exhaustive preflight
contracts among 468 direct routes.

### MDTraj HDF5 route comparison

On 11 December 2026 the [four-atom fixture](../../tests/conversion_truth/test_declared_mdtraj_hdf5_edges.py)
at `0a6915c2f` reproduced PyTables errors for repeated and empty atom
queries. The trajectory path accepted `[3, 1, 3]`, while MolSys and H5MSM
failed. The [reader guards](../../tests/form/mdtraj_HDF5TrajectoryFile/test_selected_fields.py)
now check independent inventory and data axes, original field values,
failure cleanup and the Recorda projection. With structures `[2, 0, 2]`
the direct and MolSys trajectory paths both retain `[1, 3]`, their bond,
the times and exact coordinates. Reopened H5MSM also retains velocities.
Exporting cell vectors directly avoids an angular rounding error that
displaced an orthogonal cell component by up to 0.0000022 nm.

Warm medians on Linux and Python 3.14.10 used three public conversions
per path with the same source and selections. Apply selections only on
the first leg. Times in milliseconds include opening the source.

| Destination | Direct | Via MolSys | Via Topology |
| --- | ---: | ---: | ---: |
| MDTraj trajectory | 18.41 | 129.55 | Requires coordinates |
| MDTraj topology | 10.29 | 129.49 | 122.52, bond absent |
| OpenMM topology | 11.47 | Multiple boxes refused | 126.53, bond absent |

Retain these direct adapters. The graph path through Topology alone loses
the selected bond. MolSys supplies the complete trajectory in this example
at higher cost. The timing sample covers a tiny resident result. It does
not establish a memory bound for large files or general metadata fidelity.

### MDTraj readers and compressed PDB

On 11 December 2026, at `25ba83573`, a selected MDTraj PDB topology
still contained all four atoms and the corresponding MolSys could have
fewer coordinate columns than atoms. A periodic AMBER restart added an
extra cell axis. DCD and XTC failed on an empty atom list. Some requests
for selected readers silently opened the whole source.

Profile `resident-files-v29` at `584306d22` exercises 339 of 590 declared routes through
the registered adapters and public dispatch. The 17 additions cover five
[gzip PDB outputs and one PDB reader opener](../../tests/conversion_truth/test_declared_pdb_edges.py),
four [PDB reader outputs](../../tests/form/mdtraj_PDBTrajectoryFile/test_axes.py),
three [AMBER restart outputs](../../tests/form/mdtraj_AmberRestartFile/test_conversion.py)
and four [DCD and XTC reader routes](../../tests/conversion_truth/test_declared_trajectory_edges.py).
The controls check the retained source positions, unit conversion, cell
shape, missing fields, reader identity and rejection of unsupported subsets.
The 17 additions were isolated by comparing the deferred edges at
`25ba83573` and `584306d22`. All 20 cases passed on Linux with Python
3.14.10. The three restart routes use separate direct and public cases,
while the other 14 test both paths within each case. The remaining 251
declarations still require execution profiles.

For the four-atom PDB control, keep the reader open, request atoms
`[3, 1, 3]` on the first leg only and compare public conversions.
The direct MDTraj topology retained C2 and C4, their bond, chain A and
integer serials and residue numbers. The route through MolSys retained
those labels as strings. Warm medians of five calls after one warmup on
Linux with Python 3.14.10 were 0.65 ms direct and 113.16 ms via MolSys.
These timings describe only this fixture. For structures `[2, 0, 2]`,
direct conversion to Structures produced shape `(3, 3, 3)` with first
x values `[0.33, 0.27, 0.33]` nm. The route through MolSys retained atoms
`[1, 3]` and produced shape `(3, 2, 3)`. Keep both direct adapters.
A future shared implementation must preserve query multiplicity and
provider identifier types where required.

The [composition control](../../tests/form/mdtraj_PDBTrajectoryFile/test_axes.py)
also tests two ways to reproduce the direct Structures result. On the same
fixture, warm medians of five calls after one warmup were as follows.

| Route | Atom query on the second leg | Matches positions and cells | Time (ms) |
| --- | --- | --- | ---: |
| Direct Structures | No second leg | Yes | 2.18 |
| Selected MolSys | All retained atoms | No, two positions | 106.58 |
| Complete MolSys | Original atoms and structures | Yes | 101.93 |
| Selected MolSys | `[1, 0, 1]` on the retained inventory | Yes | 101.50 |

Late selection materializes the full system. Remapping requires the retained
source axis, but avoids reading the full system into the intermediate object.
Only the latter carries the selected structure order through the first leg.
The test checks values against the fixture without imposing a timing threshold.

The same restart file supplied matching coordinates through MDTraj and
OpenMM. MDTraj exposed time and omitted velocities. OpenMM recovered the
velocities, omitted time and chose an equivalent periodic cell with second
vector `b - a`. The reader cannot infer which omitted fields the original
file contains. Recorda captures the provider limits without reopening a
hidden source path.

### PDB paths to OpenMM and PDBFixer

On 12 December 2026, `bbd747de4` rejected a default PDB to System request
because five optional controls were treated as required. A direct call
rejected its own force field default. PDBFixer tried to select model index
2 after loading only the first model. A separate negative control swapped
the oxygen and first hydrogen records of the second water in the last
model. OpenMM retained labels 20, 21, 22 and assigned x positions 0.995,
0.900, 0.876 nm. The correct positions were 0.900, 0.995, 0.876 nm.
The direct readers now refuse this inconsistent order. The native reader
matches the sites and delivers those three values in source inventory order.

Profile `resident-files-v30` at `58cc67107` adds four explicit edges from `file:pdb`
to OpenMM PDBFile, System, Simulation and PDBFixer. There are 343 planned
edges out of 590 and 247 outside the profile. The [path controls](../../tests/form/file_pdb/test_openmm_exports.py)
exercise both the registered adapter and public dispatch. They also verify
Modeller and Topology, atom IDs, bonds, the periodic box, initial positions,
TIP3P masses and charges, selected force settings, reopened H5MSM and
Recorda outputs. Empty model selections and an empty simulation particle
inventory have separate diagnostics. The System controls inspect compiled
parameters without running a trajectory. The focused run of the path
controls and graph partition passed all 41 cases. The larger offline
regression run passed 1,207 tests and skipped one for absent PyTraj.

The following warm medians used three public calls after one warmup,
Linux and Python 3.14.10. The native route includes the first conversion
to MolSys. Both routes request model index 2 on the first leg only.
The two-water query selects atoms `[5, 3, 4]`. The bundled 1L2Y control
uses all atoms. Simulation uses the Reference platform.

| Input | Destination | Direct (ms) | Via MolSys (ms) |
| --- | --- | ---: | ---: |
| Two waters | Modeller | 2.70 | 171.48 |
| Two waters | PDBFixer | 20.03 | 199.71 |
| Two waters | System | 103.81 | 273.33 |
| Two waters | Simulation | 107.90 | 270.63 |
| 1L2Y | Modeller | 369.70 | 667.82 |
| 1L2Y | PDBFixer | 157.85 | 994.56 |

For Modeller and PDBFixer both routes agreed on atom IDs and bond endpoints
and differed by at most 1.12e-16 nm in positions. The full 1L2Y result had
304 atoms and 310 bonds. Only the direct PDBFixer result retained the
deposited sequence and file reference. Keep the direct adapters and the
shared OpenMM construction path. A native intermediate remains useful for
matching sites before projection. Reassess a replacement with deposited
annotations, provider-specific connectivity and larger inputs. The timings
describe these fixtures only.

### MDAnalysis PDB parser and MOL2 exports

Profile `resident-files-v31` at `df66c25eb` adds 12 direct and public
controls. They cover the PDB parser and its four destinations, PDB and
ParmEd exports to MOL2, and MOL2 to itself, ParmEd and three native forms.
355 of 590 declared edges are in the executable profile. 235 remain outside.
The focused run passed 417 tests with one optional PyTraj skip on Linux
and Python 3.14. These counts measure different populations.

- [Parser checks](../../tests/form/MDAnalysis_topology_PDBParser/test_pdbparser_conversion.py)
  exercise parser borrowing boundaries, source IDs, two induced bonds and
  coordinate rows 2 and 0. A changed serial in model 2 invalidates positional
  projection. Recorda retains the actual atom positions. A failed selection
  closes the temporary reader.
- [MOL2 checks](../../tests/form/file_mol2/test_mol2_conversion.py) verify
  a 2 × 3 × 4 nm cell, one selected pose, repeated coordinate columns,
  caffeine types, charges and amide orders. A failed writer leaves no
  incomplete file. An unsupported fractional order fails before publication.

The two-water fixture uses serials 10–12 and 20–22. The selected inventory
`[5, 3, 4, 5]` previously gave four MDAnalysis atoms with a disconnected
duplicate. The parser now returns three atoms with serials 20–22. The
native PDB reader requires unique inventory positions, so the timing
comparison used `[3, 4, 5]` and requested structures `[2, 0]` for MolSys.
Values below are medians of 11 local calls after one warm-up per route
on 12 December 2026. The parser was constructed before timing. File
publication is included and cleanup excluded.

| Output | First route, ms | Second route, ms | Observed agreement |
| --- | ---: | ---: | --- |
| Native Topology from parser | parse directly 96.76 | via MolSys 101.88 | Atom IDs and types |
| Native MolSys | native PDB path 150.12 | MDAnalysis parser 99.28 | Selected IDs, two bonds and oxygen x coordinates 0.9 and 0.5 nm |
| MOL2 from PDB model 2 | direct 140.77 | explicit ParmEd intermediate 136.10 | Identical bytes |

Keep the parser for filename ownership and topology-only use. The two
MOL2 routes already use one writer. A detour through native MolSys and
ParmEd rejected the same PDB with unknown bond orders. The direct ParmEd
reader supplies its own numeric orders. Substituting either chemistry
policy for the other would change the result. These small timings do
not establish throughput or justify an automatic routing change.

### MOL2 exports through native chemistry

On 14 December 2026, profile `resident-files-v32` at `d51aae0e2` added
the five remaining direct adapters and their public calls to the executable
profile. This covers all ten MOL2 destinations and brings the total to
360 of 590. The [source controls](../../tests/form/file_mol2/test_external_exports.py)
compare the results with explicit records as well as the two native legs.

**Measured.** Before the change, asking for atoms `[3, 0, 1, 3]` of the
bundled caffeine returned all 24 atoms in MDTraj and OpenMM Topology.
The MDTraj reader used for those paths also assumed consecutive atom IDs.
The native route resolved sparse IDs correctly, but MDTraj rejected `C.3`,
PDB printed `C.` and OpenMM lost three amide labels. The adapters now
materialize one selected native inventory. The shared writers translate
Tripos elements and bond types. The tests inspect the selected endpoints,
atom and group IDs, positions, oblique cell, empty axes, unsupported types,
losses and Recorda output. Repeated PDB models are reopened. The
[whole-file tests](../../tests/form/test_whole_file_extraction.py) at
`80553c8c3` additionally cover borrowing an explicit source path, byte
identity, conflicting aliases and protection against overwriting the source.

**Measured cost.** Linux, Python 3.14.10, ParmEd 4.3.1, MDTraj 1.11.2,
OpenMM 8.6.1, single CPU thread per numerical library. For each destination
use `msm.systems["caffeine"]["caffeine.mol2"]`, selection `[11, 6, 8, 9, 6]`
and the default structure. Compare one public call with two public calls
through `molsysmt.MolSys`, selecting only on the first call. Use a fresh
PDB path per write. After one warm-up per path, alternate which path runs
first in five paired repetitions. The table gives median wall times and
one separate peak allocation measurement per path with `tracemalloc` after
garbage collection. Peaks cover traced Python allocations only.

Profiling identified two component rebuilds. ParmEd's generic native reader
processed bonds before the MOL2 reader replaced them with the source records.
The revised reader at `5e6111748` takes the hierarchy and atom assignments from the
common ParmEd inventory and processes the explicit MOL2 bonds once. A declared
zero-bond record now retains a complete empty graph. The first timing column
is the one-call baseline at `80553c8c3`. The remaining columns measure the
revised reader. Repeated timings on a shared host can vary with load.

| Target | Baseline (ms) | One call (ms) | Two calls (ms) | One call (KiB) | Two calls (KiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| MDTraj Topology | 169.13 | 125.09 | 119.79 | 390 | 389 |
| MDTraj Trajectory | 178.85 | 131.09 | 123.42 | 390 | 389 |
| OpenMM Topology | 157.07 | 120.35 | 120.79 | 390 | 389 |
| OpenMM Modeller | 158.25 | 127.88 | 124.20 | 390 | 389 |
| PDB | 146.95 | 122.20 | 124.99 | 391 | 389 |

**Decision.** Keep the five public adapters for dispatch, axis validation,
destination safety and reports. Both public routes use the shared native reader.
The standalone MDTraj control
`mdtraj.load_mol2(str(source)).atom_slice([6, 8, 9, 11])` took 8.07 and
9.13 ms in the two runs (one warm-up and five timed calls per run). The
coordinates agreed within 1e-6 nm. The first serial was 6 where the file
declares 7. The sparse-ID failure also rules out transparent substitution. Retain this performance
gap as a reason to profile larger inputs before choosing additional
native routes. These timings describe one four-site fragment. They do
not establish throughput for other file types.

### Reference trajectories, selected states and stereo neighbors

On 14 December, [dc17e8214](https://git.uibcdf.org/MolI/molsysmt/commit/dc17e82149453e55be571db6fad24f4001700509)
addressed three failures under [#29](https://git.uibcdf.org/MolI/molsysmt/issues/29).

- The [reference controls](../../tests/conversion_truth/test_reference_and_state_projection.py)
  use a one-pose MolSys with IDs 11, 22 and 33. Atom selection `[2, 0]`
  and structure selection `[2, 0, 2]` formerly paired IDs 11 and 33 with
  x values 24 and 18 nm. The corrected pair is 18 and 24 nm. Check both
  input orders, a complete atom permutation, the remaining structural
  fields and the reopened H5MSM. A coordinate-only output uses literal order.
- OpenMM Modeller and both MDTraj destinations now share the explicit
  chemical-state choice of OpenMM Topology. The tests verify the actual
  bonds and charges, reject ambiguous links and audit state collapse.
- [E and Z controls](../../tests/form/rdkit_Mol/test_chemical_metadata.py)
  cover a previous RDKit failure on export after reversing the atom axis.
  Compare the recovered isomeric SMILES and the neighbor at each endpoint.
  A truncated fragment cannot assert a stereo label using a removed atom.

**Larger input comparison.** On Linux with Python 3.14.10 and one CPU thread,
read the bundled rhodopsin `md_1u19.pdb` and `md_1u19.xtc` (5,547 atoms,
51 structures). Select every other atom starting at 0 in descending order,
then request structures `[2, 0, 2]`. Compare the 2,774 retained serials
as strings against `mdtraj.load_topology` and compare xyz, time and cell
against the first three raw XTC samples. All values matched, including the
repeated structure and times 40, 0 and 40 ps. A small
[regression](../../tests/conversion_truth/test_pdb_xtc_composition.py)
covers both input orders.

| Route to MDTraj Trajectory | Median ms |
| --- | ---: |
| Public conversion from the PDB and XTC pair | 1380.05 |
| Selected native MolSys followed by MDTraj export | 1502.94 |
| Independent MDTraj load and slice | 137.07 |

Each route had one warm-up and three timed calls. The last route used
`mdtraj.load_xtc` with ascending retained indices, read all structures
and then applied the structure list. The public conversion stages the
reference and trajectory together. These are end-to-end comparisons on a
single input. They do not isolate the cost of preserving native chemistry
or test complete metadata equivalence. Keep the independent reader as a
performance control. Profile parsing and streaming before changing other
routes. These tests refine existing edges. The inventory remains 360 planned
smoke edges and 230 accepted unexecuted edges out of 590 declared.

### Reusing the PDB reference within one conversion

On 14 December 2026 a profile of the rhodopsin comparison above showed eight
native PDB parses per public conversion and per-bond normalization of the
same legacy covalent label. In `e66f6fbc3`, private readers are scoped to one
conversion and the reader supplies the canonical bond type directly.
[Selection in both input orders](../../tests/conversion_truth/test_pdb_xtc_composition.py)
requires one parse and a closed private handle. [File controls](../../tests/form/file_pdb/test_connectivity_policy.py)
cover a changed file at the same path, exceptions, caller ownership, explicit
evidence and missing orders.

Run `python devtools/scripts/audit_native_conversion_routes.py --pdb-xtc --repetitions 3`
with one native thread. The pilot checks every retained serial, coordinate,
time and box against the PDB inventory and raw XTC samples. These results
use Linux, Python 3.14.10 and MDTraj 1.11.2.

| Route | Median ms | Separate peak bytes traced by Python |
| --- | ---: | ---: |
| Public PDB and XTC conversion | 758.838 | 25,263,262 |
| Explicit native MolSys and export | 724.537 | 25,242,979 |
| MDTraj load and slice | 135.308 | 9,920,107 |

The public route took 45% less time than in the earlier measurement.
Process load can vary between runs. Python allocation tracing excludes some
native buffers. The control reads all 51 structures before slicing and has
different chemical and metadata obligations. Check the number of structures
actually read and peak resident memory for longer series before choosing
a general route.

### Empty structure axis in OpenMM

The Linux suite exposed a metadata request during solvation. A topology
with retained positions and `structure_indices=[]` must still supply its
atom inventory to MolSys. In `99b27530c`, that request returns no positions
and no synthetic box. The retained width still has to match the topology.
A Modeller export needs a pose and continues to reject an empty selection.
See the [resident controls](../../tests/conversion_truth/test_resident_inventory_coordinates.py)
and the [14 December check](../development_plan_0_24_0.md#linux-development-check-on-14-december-2026).

### Selected XTC and DCD reads

On 14 December 2026, compare `318747724` with the shared projection in
`13b4c9601` using
Linux, Python 3.14.10, MDTraj 1.11.2 and one native thread. Run
`python devtools/scripts/audit_native_conversion_routes.py --trajectory-metadata --repetitions 7`.
For the baseline use the same pilot with the earlier package on the import path.
The pilot requests `[2, 0, 2]` on the bundled rhodopsin XTC (51 structures,
5,547 atoms) and solvated villin DCD (20 structures, 4,369 atoms). It checks
XTC vectors, time and stored step labels and DCD lengths and angles against
independent provider samples. Each median follows one warmup. Allocation
tracing and instrumented reader calls run separately.

| Source | Baseline ms | Shared ms | Baseline traced bytes | Shared traced bytes |
| --- | ---: | ---: | ---: | ---: |
| Open XTC | 85.305 | 3.644 | 10,072,968 | 77,650 |
| XTC path | 82.528 | 4.036 | 10,082,934 | 79,266 |
| Open DCD | 2.369 | 2.704 | 1,111,771 | 64,819 |
| DCD path | 46.530 | 3.019 | 4,327,241 | 65,943 |

The open XTC reader previously returned 153 structures and 10,184,292
coordinate bytes across three calls. DCD returned 20 and 1,048,560
coordinate bytes. Both now return two structures and zero coordinate
bytes. Open DCD took 0.335 ms longer in this sample. The DCD path avoids
constructing the complete trajectory to validate the selected axis.
These counts describe arrays returned by MDTraj. Its decoder still uses
a working buffer. Index construction and seeking can touch other records.

A second control used independent processes and `resource.getrusage`
with `RUSAGE_SELF` on Linux. Write 64 blocks of 64 structures with 512
atoms using MDTraj. For each block reshape `arange(64*512*3, dtype=float32)`
to `(64, 512, 3)`, take the remainder modulo 1000 and divide by 1000 for
coordinates in nm. Use cubic sides of `2 + i/1000` nm at block position
`i`. Write XTC time in ps and step as the global zero-based position.
Write DCD lengths and coordinates in angstroms with 90 degree angles.
Seek to position one and query `[4095, 0, 4095]` with the same fields as
above. Measure the process high-water mark immediately after the first
query. The process includes imports and lazy initialization. Each figure
is a single observation.

| Peak RSS in KiB | Baseline | Shared |
| --- | ---: | ---: |
| XTC | 244,880 | 195,252 |
| DCD | 226,116 | 201,072 |

Both versions used the same bytes within each comparison. The final
synthetic XTC had SHA-256 `29c3c0e41cb90f01531f70a232ab1a4583244bdc7bea6c4a82cf6f31902e38ff`.
The DCD had SHA-256 `012516217c63e7373a8a32cfd6d71b6a9771ac303880efc282d5fe1d04a02a4b`.
Regenerating the DCD can change its header and file hash.

The new iterator with `chunk=2` reproduced the selected values and
restored the reader to position one. The [stream tests](../../tests/form/test_mdtraj_coordinate_streams.py)
cover chunk boundaries, absent cells, units, errors and reader ownership.
A missing cell within a single provider run has the same effect as one in
a separate run. The selection has no complete box series. The conversion
journal records the number of distinct positions without a cell.
The [conversion tests](../../tests/conversion_truth/test_declared_trajectory_edges.py)
also check nonmonotonic atom selections, stored labels and persistence.

**Architecture decision.** XTC and DCD now share the contiguous-run planner
with MDTraj HDF5. Queries and iterators can project into native Structures
without retaining coordinates. Both H5MSM export adapters already delegate
through Structures. Keep their public entries for destination options.
The XTC to MDTraj Trajectory adapter also uses Structures internally.
There is no registered generic Structures to MDTraj Trajectory export.
An open trajectory file carries a cursor and ownership that a resident
array cannot reproduce. Keep these routes and their resource tests.
The graph and execution counts remain unchanged.

### Resident OpenMM, MDTraj and MDAnalysis routes

On 14 December 2026, the [public comparison](../../devtools/scripts/audit_native_conversion_routes.py)
ran six external pairs and eight compositions on Linux with Python 3.14.10,
OpenMM 8.6.1, MDTraj 1.11.2 and MDAnalysis 2.11.0. Reproduce with
`python devtools/scripts/audit_native_conversion_routes.py --resident-bridges --repetitions 5`.
The example has four atoms, two groups, nonpositional labels, formal charges,
bond orders and a triclinic cell. Atom positions `[3, 0, 1, 0]` retain
`[0, 1, 3]`. The standalone Topology comparison requires the unique
request `[3, 0, 1]`. The PDB reader supplies the labels and chemistry
available after PDB serialization. Its atom IDs start at one.

Each entry gives median milliseconds after warmup and peak Python bytes
in a separate invocation. Native composition applies both selections on
the incoming leg. These small resident examples mostly measure fixed
costs. The measurements describe this run and carry no timing threshold.

| Source → destination | Registered | Via MolSys | Via Topology |
| --- | ---: | ---: | ---: |
| OpenMM Modeller → MDTraj Trajectory | 1.597 / 17,279 | 138.536 / 235,238 | |
| OpenMM PDBFile → MDTraj Trajectory | 1.735 / 14,208 | 122.567 / 235,842 | |
| MDAnalysis Universe → MDTraj Trajectory | 84.649 / 237,355 | 85.021 / 236,753 | |
| MDTraj Trajectory → OpenMM Modeller | 2.796 / 16,821 | 129.442 / 236,594 | |
| OpenMM Topology → MDTraj Topology | 0.771 / 14,041 | 126.208 / 234,628 | 125.712 / 233,305 |
| MDTraj Topology → OpenMM Topology | 0.589 / 14,041 | 124.380 / 235,705 | 127.146 / 236,417 |

**Fidelity.** At `2065a56be` the OpenMM to MDTraj routes lost atom IDs.
Modeller also lost its cell. Repeated atom positions in MDTraj Topology
to MolSys failed native extraction. The corrected routes preserve labels,
formal charges, retained bond endpoints and orders, selected positions and
available cells. The two standalone native Topology projections preserve
the inventory and lose both the retained bond and formal charges. These
belong to ChemicalStates. Use a joined system for chemical transfer.

Time needs a separate interpretation. The Universe supplies times
`[3, 0, 3]` ps for rows `[2, 0, 2]`. The OpenMM objects have no measured
times. The PDB projection numbers models in output order. Repeating a
Modeller pose twice gives `[0, 0]` directly and `[0, 1]` through MolSys.
MDTraj generates the latter from the length of the output. Treating these
two paths as interchangeable would change observable behavior.

**Independent input.** The [Trp-Cage control](../../tests/conversion_truth/test_resident_mdtraj_labels.py)
loads the bundled `1l2y.pdb` (SHA-256
`5d1bbb545a312dfff1ae1e64b6d8addecb2f561ddc4011aeb5bee9d1dfcd4438`).
Both paths retained all 304 atoms and 310 bonds or a reversed request
for the 20 alpha carbons. For models `[37, 0, 1]` and the first model as
a Modeller, maximum absolute position error was below 6e-8 nm. Median
times over three repeats for all atoms were 4.231 and 109.553 ms for
PDBFile, 2.451 and 106.627 ms for Modeller, registered and via MolSys
respectively. The [PDB and journal checks](../../tests/basic/test_recorda_call_provenance.py)
also reopen both projections of a single-chain fixture. At the baseline,
MDTraj's PDB formatter failed on native string labels after opening the file.

**Decision.** Share the Structures readers and the OpenMM topology export
for both OpenMM inputs. Keep the specialized bridge in both directions.
MDAnalysis already delegates to MolSys. Its [reader tests](../../tests/form/MDAnalysis_Universe/test_structural_contract.py)
observe visits `[2, 0, 2, 1]` for three requested rows and a cursor restore.
With velocities, time and cell present the baseline performed this sequence
four times. Consecutive field reads could also see different outcomes of
reader transformations. This change retains each requested visit and
snapshots all fields together. The Universe iterator still materializes
the selected structures before chunking. Keep that resource limit visible.

**File-backed control.** The same reader test uses the bundled
`traj_chicken_villin_HP35_solvated.dcd` (4,369 atoms, 20 structures,
SHA-256 `6137f2248eb8bc7b95bd1b8c4d91ca04821b988bf095c0807cabe9c163104607`).
Using MDAnalysis and the same interpreter on each revision, the Structures
request for atoms `[4368, 3, 0, 3]` and structures `[2, 0, 2]` went from 14
reader visits to four including restoration. With velocities absent, the
old velocity loop stopped after its first row and restore. Median time
over five repeats fell from 5.007 to 2.869 ms and peak traced Python bytes
from 217,087 to 164,759. The test compares coordinates, times, cell vectors
and the original cursor against the MDAnalysis reader. This measures
reader visits with a warm filesystem cache. It gives no disk byte count.

These decisions leave the graph unchanged. The audit counts possible
paths separately from complete semantic replacement of a route.

**Verification.** The implementation and tests are in
[`2db436128`](https://git.uibcdf.org/MolI/molsysmt/src/commit/2db4361286e3d34f8914e755c05ec817a92bc4ac).
With pytest-receptor and one worker, 2,514 adapter, conversion and route
checks passed. The file-backed MDAnalysis regression passed separately.
Another 63 checks covered Recorda, labels, the Trp-Cage control and the
MolSysViewer preflight. All 77 reference checks passed for the three
provider families. The revised PDB recipe passed on a separate rerun.
The adapter audit accepted all 96 forms. The static execution inventory
still lists 360 planned smoke edges out of 590 declared edges. That plan
counts separately from this targeted run.

### Chemical bridges through MolSys

On 14 December 2026 the [implementation](https://git.uibcdf.org/MolI/molsysmt/src/commit/16588c17ff2ad78ac97d3490259b508859e64e05)
retained the registered paths for six pairs. The
[comparison](../../devtools/scripts/audit_native_conversion_routes.py)
runs the same public request directly and through a joined MolSys with
the selection on the first leg. Reproduce with
`python devtools/scripts/audit_native_conversion_routes.py --chemical-bridges --repetitions 5`.

**Environment.** Linux, Python 3.14.10, one CPU thread per library.
The temporary Conda prefix used conda-forge OpenFF Toolkit Base 0.19.1,
OpenFF Units 0.4.0, Pint 0.25.3, RDKit 2026.09.2 and NumPy 2.5.5.
The active MolI development environment supplied the editable MolSysMT
checkout, ParmEd 4.3.1, OpenMM 8.6.1 and MDTraj 1.11.2 through
`site.addsitedir` after the prefix's own site packages. The shared
environment kept Pint 0.26.2, outside this OpenFF Units build's range.
The columns give median milliseconds after one warm-up and peak Python
bytes from a separate traced call. Native allocations are outside this
measurement. The small fixtures emphasize fixed conversion costs.

| Source to destination | Direct ms / bytes | Via MolSys ms / bytes |
| --- | ---: | ---: |
| ParmEd Structure to OpenMM Topology | 2.365 / 15,481 | 120.547 / 236,508 |
| ParmEd Structure to MDTraj Topology | 0.705 / 14,230 | 88.887 / 236,065 |
| ParmEd Structure to OpenMM Modeller | 1.939 / 14,174 | 98.239 / 235,926 |
| ParmEd Structure to MDTraj Trajectory | 2.099 / 14,208 | 100.319 / 236,165 |
| OpenFF Molecule to RDKit Mol | 2.407 / 14,112 | 138.557 / 246,511 |
| SMILES to RDKit Mol | 0.550 / 14,041 | 134.463 / 241,166 |

**ParmEd.** The four-atom fixture retains atoms `[0, 1, 3]` for
`[3, 0, 1, 0]`. Both paths preserve serials 17, 3 and 90, formal charges
−1, 0 and unknown, and the single bond between the first two atoms.
Use structure zero to give the native topology leg a single cell.
Modeller takes structure 2 and Trajectory takes `[2, 0, 2]`. Coordinates
and cell lengths agree within 1e-6 nm. In both OpenMM targets insertion
code A survives only on the direct route. The [provider's cached export](https://github.com/ParmEd/ParmEd/blob/9fa8b08b760f57d45a271854ffa4a17f3f2647c0/parmed/structure.py#L1655)
omits serials and formal charges. Build an independent selected hierarchy
and share it across all four targets. The [bridge tests](../../tests/form/parmed_Structure/test_bridge_contract.py)
check that changing the selected cell leaves the cache untouched.
[Relationship controls](../../tests/form/parmed_Structure/test_chemical_state_fidelity.py)
cover omitted mechanical charges, bond parameters and relationships.
In particular, a dative bond stays in native chemistry and is omitted
from the exported covalent graph, with a report and journal evidence.

**Independent input.** Load the same bundled Trp-Cage PDB identified
above using `parmed.load_file(str(msm.systems["Trp-Cage"]["1l2y.pdb"]))`.
Compare all serials, names, formal charges and unordered bond endpoints
to ParmEd and positions to the selected coordinate rows divided by ten.
Both paths retained 304 atoms and 310 bonds. Over three repeats,
MDTraj Trajectory for structures `[37, 0, 1]` took 6.644 ms directly and
75.966 ms via MolSys with maximum absolute error below 6e-8 nm.
OpenMM Modeller for structure 37 took 5.807 and 71.976 ms respectively
and matched the converted coordinates exactly.

**Small molecules.** Both paths preserve the isomeric graph, three
conformers in order `[2, 0, 2]` and assigned partial charges on return to
OpenFF for the charged alkene in the
[fixture](https://git.uibcdf.org/MolI/molsysmt/src/commit/16588c17ff2ad78ac97d3490259b508859e64e05/devtools/scripts/audit_native_conversion_routes.py#L603).
The carbon-13 label and stereocenter in the second fixture also survive
both SMILES paths. The [round-trip tests](../../tests/form/rdkit_Mol/test_openff_bridge.py)
also reverse the atom order and check the source copy. The
[OpenFF reader](https://github.com/openforcefield/openff-toolkit/blob/bdf350ce6c34b9d932e3f7ad2f8380b3bd5b5838/openff/toolkit/utils/rdkit_wrapper.py#L2309)
requires absolute double-bond labels and reads `PartialCharge`.
Use [RDKit neighbor directions](https://github.com/rdkit/rdkit/blob/f86b7dc9b31e2531200bbd1f54589bcbd968bb05/Code/GraphMol/Chirality.cpp#L3594)
on a copy and check relative assignments against graph-derived E/Z.

A separate [OpenFF Topology control](../../tests/form/openff_Topology/test_chemical_contract.py)
uses water and ammonium. The [provider export](https://github.com/openforcefield/openff-toolkit/blob/bdf350ce6c34b9d932e3f7ad2f8380b3bd5b5838/openff/toolkit/topology/topology.py#L1892)
supplies the hierarchy and cell. Restore formal charges before selection.
Without declared group metadata the native intermediate lacks the parents
required by OpenMM. Keep the direct route for those inputs.

**Verification.** With pytest-receptor, 582 selected checks passed in
the OpenFF prefix. Three PyTraj checks lacked their provider and one
SMILES recognition check skips when RDKit recognizes CCO. The two
ParmEd doctests and 58 documentation and add-on checks passed in the
shared environment. A repeat of the ParmEd, RDKit, conversion report
and native bond subset there passed 141 checks with the same three
PyTraj skips. These counts overlap the first run. The graph still has
590 declared edges and 230 external pairs. A path through a native form exists for 162 pairs.
Eligibility for substitution still depends on the requested fields,
source semantics and measured cost.

### Bounded Universe attribute reads

On 14 December 2026 the [reader change](https://git.uibcdf.org/MolI/molsysmt/src/commit/0b4a3d0ef2ba81ea4e0e3ef9442db2a79facb142)
addressed the initial allocation observed in the earlier
[resident comparison](#resident-openmm-mdtraj-and-mdanalysis-routes).
Use the same bundled villin DCD and Python 3.14.10 with MDAnalysis 2.11.0.
Start with the borrowed reader at frame 5. Construct
`msm.Iterator(universe, structure_indices=list(range(20))*repeats, chunk=2, coordinates=True, time=True, structure_id=True)`
and consume one item. Use 1 and 4 for `repeats`. Check the reader cursor
after the call. The input contains 20 distinct structures and 4,369 atoms.
Measure from construction through the first result. Count calls to the
reader's indexed access including restoration. Take the median time over
three warm calls and the peak Python bytes from a separate traced call.

| Requested rows | Revision | Visits at construction | Visits through first result | Peak Python bytes | ms |
| ---: | --- | ---: | ---: | ---: | ---: |
| 20 | d3d93e8b7 | 21 | 21 | 4,558,862 | 101.486 |
| 20 | 0b4a3d0ef | 0 | 3 | 1,995,814 | 72.631 |
| 80 | d3d93e8b7 | 81 | 81 | 17,153,175 | 124.410 |
| 80 | 0b4a3d0ef | 0 | 3 | 1,995,885 | 66.352 |

Each first result contained two position arrays, two times and IDs 0 and
1. Restoring frame 5 accounts for the third visit. These figures describe
initial delivery. A complete pass now pays a restore per data chunk.
Python allocation traces exclude untracked native memory. Preserving a
large list of requests or accumulating results still costs memory.

The [iterator controls](../../tests/form/MDAnalysis_Universe/test_structural_contract.py)
cover a borrowed DCD handle, repeated positions and atoms, partial final
chunks, labels alone, empty selections, missing cells and failed reads.
In a single-worker pytest-receptor run, 175 MDAnalysis, basic iteration
and chunked executor tests passed. [The streaming contract](../SCALABILITY.md#mdanalysis-universe-attribute-iteration)
defines the coverage and ownership boundaries.

### GROMACS topology routes through MolSys

The [parameterized conversions](../../tests/form/parmed_GromacsTopologyFile/test_parameterized_conversions.py)
cover three direct routes from a two-copy GROMACS topology. The
parameterized reader and writer reject atom subsets, reordering and
structure selection. A rejected write leaves an existing destination
untouched. Whole-axis readback verifies charges, force-field labels
and explicit pair terms. Conversion to `parmed.Structure` returns the
declared type, retains the selected terms and detaches results. Recorda
reports the actual atom and pair counts. These checks promote three
edges to `resident-files-v34`, with 373 planned and 215 deferred out of
588 declared.

The [route comparison](../../devtools/data/gromacs_topology_routes_20261220.json)
requests `[7, 4, 5, 4]` and retains `[4, 5, 7]`. All six results have
the expected atom names and selected covalent graph. Both routes to
ParmEd Structure retain the charge vector `[0, 0.25, 0]` in elementary
charge. The direct route also retains the explicit 1–4 adjustment.
The native projection reports the omitted adjustment, bond parameters,
Lennard-Jones terms and masses. Strict conversion of the parsed
topology rejects that projection. Direct topology exports to OpenMM
and MDTraj generate serials `[5, 6, 8]` for missing source serials.
Through MolSys the selected atoms still carry the `-1` marker.

| Target | Direct median (ms) | Via MolSys median (ms) |
| --- | ---: | ---: |
| ParmEd Structure | 116.5 | 95.2 |
| OpenMM Topology | 0.52 | 94.4 |
| MDTraj Topology | 0.58 | 90.4 |

Each median comes from five calls after one warmup on Ixtlilton,
Linux x86-64/Python 3.14.10, one pinned CPU, ParmEd 4.3.1, OpenMM
8.6.1 and MDTraj 1.11.2. The receipt records a separate run with
Python allocations traced. These are small resident-object timings.
They exclude file parsing and engine execution. Keep the direct
parameter-bearing and topology routes. Reproduce the comparison with
`python -B -m devtools.scripts.audit_native_conversion_routes --gromacs-bridges --repetitions 5`.

### OpenMM runtime routes through native domains

On 14 December 2026 we compared eleven public conversions with OpenMM
8.6.1 on Linux and Python 3.14.10. Run
`python devtools/scripts/audit_native_conversion_routes.py --runtime-bridges --repetitions 5`.
The [probe](../../devtools/scripts/audit_native_conversion_routes.py)
uses a four-atom ligand in a Reference Context. Its atom IDs start at 11,
the residue has insertion code B and the declared 3 nm cubic cell differs
from the live triclinic cell. The query requests atoms 3, 2, 1 and 3.
The State control also requests structure zero twice. Apply the selection
only once, on the first leg. Check the source positions, velocities, box,
time and step again after export.

| Source → target | Direct (ms) | Native intermediate | Via native (ms) | Result |
| --- | ---: | --- | ---: | --- |
| State → XYZ | 1.009 | Structures | 2.302 | Both retain all requested rows exactly. |
| Simulation → OpenMM Topology | 0.762 | Topology | 139.949 | Stable inventory alone lacks the bonds, charges and cell. |
| Simulation → OpenMM Topology | 0.762 | MolSys | 139.340 | The native snapshot supplies the live cell. Direct export preserves the declared cell. |
| Simulation → Modeller | 1.015 | MolSys | 159.135 | Positions, live cell, serials, charges and bond orders agree. |
| Simulation → PDBFixer | 11.228 | MolSys | 152.414 | The same fields agree after restoring native pose data. |
| Simulation → PDB file | 1.364 | MolSys | 145.593 | Both renumber atoms. Native export writes a blank formal zero. |

These medians follow one warmup. They measure small-call overhead on
one fixture. The [controls](../../devtools/tests/test_audit_native_conversion_routes.py)
check correctness independently of timing. All five native inventory or
pose routes lost the insertion code. Retain the direct Simulation routes.
The XYZ result suggests a shared coordinate implementation is feasible.
Check larger series, allocations and missing data before changing dispatch.

In the first run, the native PDBFixer route retained rounded CRYST1
vectors, dropped a known formal zero and lost two single-bond orders.
The [selected pose test](../../tests/form/openmm_Simulation/test_runtime_exports.py)
now checks exact native vectors and positions on the first of two
reordered structures, the distinction between zero and unknown, bond types
and orders, and the reopened Recorda counts. The PDB reader can still add
bonds. An alternate-location selection keeps its parser interpretation.

File delivery has a separate precision contract. Check each length to
0.00005 nm and each angle to 0.005° against the source CRYST1 parameters.
Reconstructing the skew cell yielded a maximum vector error of
0.00038318 nm even though all six fields met those bounds. The largest
coordinate error was 0.000043211 nm. Neither file retained bond orders.
PDBFixer export to MDTraj shares the OpenMM identifier restoration from
`2db436128`. The [downstream controls](../../tests/form/pdbfixer_PDBFixer/test_mdtraj_conversion.py)
now require both serials 57 and 83 in their source order.

## Deferred routes tested on 26 December 2026

On [46f6e5ad6](https://git.uibcdf.org/MolI/molsysmt/commit/46f6e5ad63bc5a92c98761da3205262d00468c45),
the [execution plan](../../devtools/scripts/audit_conversion_execution.py)
assigned 385 of 600 declared edges to smoke tests and deferred 215.
The [shared receipt](../shared_development_data.md#available-inputs)
`qualification/technical-audit-49-20261226-46f6e5ad6` includes replay
instructions, the five exploratory scripts and their results. Keep the
maintained test plan separate from this one-off investigation.

The offline probe exercised 155 deferred routes. The 60 outside the run
involved remote identifiers, PyTraj, CuPy or MolSysViewer. Of 146 basic
completions, two needed retries. The mmCIF container to MDTraj trajectory
route required `output_filename=None` and the OpenMM CharmmCrdFile identity
route used `copy_if_all=False`. Two other OpenMM destinations received
coordinates explicitly. The probe checked delivery and, where applicable,
form detection and nonempty files. It did not establish field fidelity.
See `observations.jsonl` for individual results and `checks.ndjson` for the
alternative paths and exceptions.

### Nine failures to resolve before promoting these routes

| Source | Destination | Observed failure and proposed regression |
| --- | --- | --- |
| `string:pdb_text` | `openmm.System`, `openmm.Simulation` | The System path imports the removed `molsysmt.tools`. The Simulation path requests `topology` on a string. Compare both with the working OpenMM Modeller path, including chemistry, force settings, positions where applicable and the effective reader policy. |
| `openmm.Topology` | `string:amino_acids_1` | The adapter forwards `atom_indices` to a group-based adapter. Project selected atoms to groups once, check the full and partial sequences and compare with the three-letter route. |
| `mdtraj.Topology` | `file:top`, `parmed.GromacsTopologyFile` | The adapters assume the input exposes `write` or `angles`. Require the necessary model information and refuse unsupported exports with a MolSysMT diagnostic before touching the destination. Never infer missing force-field terms from membership alone. |
| `string:smiles` | `file:smi` | The dispatcher interprets optional metadata as required. Supplying a scalar name fails argument validation. Test both unnamed and named molecules and read the result back. |
| `biopython.Seq` | `biopython.SeqRecord`, `file:fasta`, `file:pir` | The same metadata problem affects three routes. Verify sequence content and identifiers after reopening. Preserve array validation where `name` refers to an element axis. |

Six failures connect two Tier 1 forms. On five of these six,
`get_conversion_report` reported `equivalent` with `is_exhaustive=False`.
The PDB text to System report said `lossy`. The report describes anticipated
losses. Its classification alone cannot establish executability. Keep checks
for required inputs, supported providers and tested execution independent
of the fidelity classification. Also exercise OpenMM Topology to PDBFile
without coordinates, which exposed an internal shape lookup on `None`.

### Positive controls and scientific boundaries

The following controls use the bundled Trp-Cage input. The working Modeller
route produced 304 particles and five forces for both destinations. The
native topology route produced the expected one-letter sequence.

```python
import molsysmt as msm

path = msm.systems["Trp-Cage"]["1l2y.pdb"]
text = msm.convert(path, to_form="string:pdb_text", structure_indices=[0])
model = msm.convert(text, to_form="openmm.Modeller")
system = msm.convert(model, to_form="openmm.System")
simulation = msm.convert(model, to_form="openmm.Simulation")
for result in (system, simulation.system):
    assert (result.getNumParticles(), result.getNumForces()) == (304, 5)

topology = msm.convert(model.topology, to_form="molsysmt.Topology")
assert msm.convert(topology, to_form="string:amino_acids_1") == "NLYIQWLKDGGPSSGRPPPS"
```

- **Bond inference.** For the first structure of 1L2Y, conversion to MolSys
  from `path` produced 310 bonds. Reading `path.read_text()` or `text` produced
  zero. The two adapters document different defaults. All three inputs
  returned zero with `get_missing_bonds=False`. With `get_missing_bonds=True`
  and `bond_inference_engine="OpenMM"`, all three matched the same 310 atom
  pairs and allowed construction of a 304-particle System. Preserve explicit
  choices and expose the effective inference policy, evidence and counts
  in Recorda before changing any default or substituting a native route.
- **GROMACS.** The small `two_copies.top` control worked. For
  `msm.systems["187L GROMACS"]["187l.top"]`, ParmEd 4.3.1 reported missing
  pair parameters even for structural destinations. With `parametrize=False`
  ParmEd read 38,280 atoms, matching the bundled TPR count. Counts alone
  cannot validate a model. Evaluate an explicit structure-only mode against
  TPR atom order, groups, bonds and exclusions. Disclose unsupported terms
  and never fall back silently when the caller requested parameters.
- **Routing.** The [native route inventory](../../devtools/scripts/audit_native_conversion_routes.py)
  found a two-step native path on 163 of 230 external nonidentity edges.
  Candidate hubs overlap. MolSys participates in 160 paths, Topology in 92
  and Structures in 12. Prefer the smallest sufficient native domain after
  measuring equivalent selections, IDs, units, precision, chemical evidence,
  copy semantics, running time and peak memory. Keep specialized direct
  paths where materializing a native object loses information or streaming.

### Cross-form queries

The common probe checked reordered and repeated structures, empty
selections, bounds and coordinates across 24 forms. Of these, 23 met its
uniform expectation. XTC does not advertise `structure_index` and returned
`None`. TRR supplied the requested indices. On 187L both returned stored
step IDs `["20", "0", "20"]` for `[2, 0, 2]` and the expected coordinates.
Consider supporting positional indices on XTC without decoding coordinates.
Keep stored step IDs distinct from positions.

For 12 atoms and three structures, a single `get` of count, indices and
coordinates decoded structures YAML 28 times and MolSys YAML 17 times.
Count alone required 19 and 12 decodes. Converting once to a native object
before querying reduced the corresponding mixed-query counts to five and
three, including conversion. Investigate decoding once per public operation
and test file replacement between calls. The counters in `test_reads.py`
observe Python file access and `yaml.safe_load` only. They cannot measure
native HDF5 reads.

## Corrections and independent replay on 26 December 2026

Seven of the nine failing directions now deliver an object or file. The
other two advertised a parameterized GROMACS output from an MDTraj topology.
That source lacks atom force-field types, partial charges and force-field
terms. Both directions have been removed from the advertised graph.
`get_conversion_report` lists the missing inputs and `convert` refuses
before writing. A supplied OpenMM topology also needs coordinates for
coordinate-bearing destinations. The
[regressions](../../tests/conversion_truth/test_deferred_route_requirements.py)
include ordered sequence subsets, metadata, reopened files, copy isolation
and failed Recorda operations.

[Reader controls](../../tests/form/file_pdb/test_openmm_exports.py) now
compare PDB text and path exports to OpenMM. Both direct adapters use
OpenMM's bond policy and reject a request for declared bonds alone.
For native conversion the historical defaults still differ. On 1L2Y
the default native path gives 310 bonds, while the same PDB text gives
zero. With `get_missing_bonds=False` both give zero. Setting
`get_missing_bonds=True, bond_inference_engine="OpenMM"` on both native
imports recovers the same 310 pairs and 304 particles as the direct reader.

The v36 plan has 598 declared directions, 395 in the automated profile
and 203 outside it. The independent replay used the previous v35 inventory
to preserve the denominator. It returned 153 successful smoke results
without retries and two tested refusals. These probes check the destination
and file delivery. They do not establish chemical equivalence or expand
the exhaustive fidelity audit, which covers 44 of 467 direct Tier 1
directions. Keep the direct and native routes under comparison before
retiring more adapters.

The [XTC index guard](../../tests/form/file_xtc/test_native_codec.py)
checks header-only positions, including repeated and empty selections.
All 24 structure-axis probes passed. For the same 12-atom inputs as the
earlier audit, both YAML formats required one decode each for the mixed
query and one for the count-only query. The
[read scope tests](../../tests/basic/get/test_yaml_read_scope.py) also
replace the file and check the next call on all three native YAML domains.

### Structural TOP feasibility on 187L

The bundled TOP and TPR give the same 38,280 atom names, element types,
group names, group indices and molecule membership under the exploratory
unparameterized ParmEd import. Their labels differ. All TOP atom IDs
appear as `-1` in this projection. The group IDs also disagree.

| Check | Against the native TPR |
| --- | --- |
| Bond inventory | 36,950 projected pairs versus 26,419 in the TPR |
| Additional pairs | 11,872 H–H distances in rigid waters |
| Missing pairs | 1,341 bonds represented by function 1 constraints |
| Explicit exclusions expanded directly from TOP | 50,056 pairs, identical to the TPR exception axis |

The receipt expands the four molecule templates of this particular TOP.
Its 1,334 bond rows, 1,341 constraint pairs and 23,744 O–H pairs reproduce
the TPR bond set exactly. The 6,939 explicit pair rows belong to the
exclusion set. The comparison does not certify the pair parameters.
ParmEd warns about the functional form. Never treat its unparameterized
projection as a fallback for this system. Parameter resolution failures
now retain the original ParmEd cause and point to the compiled TPR.
A generic TOP reader still needs its own contract for includes, molecule
expansion, labels, constraints, rigid waters, pair parameters and exclusions.

## Sequence projections on 26 December 2026

The [v37 regression set](../../tests/conversion_truth/test_declared_sequence_edges.py)
adds 35 previously deferred directions. The profile now contains 430 of 598
directions and leaves 168 outside. Each new direction has separate direct
and public calls. Read back files and compare record order, identifiers,
letters and applicable fields. Two records deliberately share an ID.
The static graph check only verifies the partition. The execution results
come from pytest.

### Comparing direct and native sequence routes

Run the comparison from the repository root with Biopython and MDTraj in
the active environment.

```bash
python devtools/scripts/audit_native_conversion_routes.py --sequence-bridges --repetitions 3
```

The 162 chain A alpha carbon labels in the bundled 181L PDB supply the
expected three-letter codes. Biopython supplies the independent one-letter
projection. The MDTraj and legacy H5MSM 0.4 inputs both contain additional
groups. Before the repair, each direct three-letter conversion produced
904 characters, including water names, and one-letter conversion raised
an error. After the repair all three routes give 486 characters in the
three-letter representation and 162 letters in the one-letter representation.
Both outputs match the reference at every position.

These medians in ms cover one warmed source per case on Linux and Python
3.14.10. They include both legs when a native intermediate is requested.
The JSON records Python allocation peaks separately from timing. Native
allocations and total process memory are outside that measurement.

| Source | Destination | Direct | Via Topology | Via MolSys |
| --- | --- | ---: | ---: | ---: |
| MDTraj Topology | One letter | 2.790 | 126.180 | 126.395 |
| MDTraj Topology | Three letters | 2.168 | 129.228 | 124.551 |
| H5MSM 0.4 | One letter | 8.941 | 53.726 | 65.943 |
| H5MSM 0.4 | Three letters | 8.098 | 53.286 | 66.379 |
| Two FASTA records | One letter | 0.645 | 13.613 | 13.984 |

Keep the direct routes. Reading a narrow group inventory avoids building
a complete graph. Also, the FASTA result is `["AGW", "LD"]` directly
and `"AGWLD"` through either native inventory. The inventory retains
separate chains. Its scalar sequence projection joins them. Record boundaries
must be tested independently of the concatenated letters. A sequence-only
MolSys now also supplies all group positions to a SeqRecord export, which
previously returned an empty sequence.

### Inspecting fidelity and getters

Preflight covers the two sequence text alphabets projected onto either
alphabet, Topology or MolSys. These eight directions raise exhaustive
coverage from 44 to 52 of the 467 direct Tier 1 directions. Whole-record
metadata checks have narrower scope. See the
[conversion contract](../forms_and_conversions.md#reading-sequence-positions-and-records)
and [Recorda controls](../recorda_provenance.md#checking-sequence-projections).

The [getter probes](../../tests/form/test_sequence_query_scope.py) count
Biopython parses. A mixed chain query dropped from five parses to one.
A mixed system query dropped from four parses to one. Replacing the file
after a failed query changes the next result. The independent
[OpenMM PDBFile test](../../tests/form/openmm_PDBFile/test_ensemble_axes.py)
prevents a topology or coordinate reconstruction for system counts.

The inventory from `audit_form_attributes.py --json` now reports 3,736
declarations on 99 forms, with 2,255 direct, 129 derived, 1,352 bridge-only
and zero unreachable. Unadvertised getter candidates fell from 133 to 131.
Four new system-level sequence counts increase partial-level declarations
from 247 to 251 because the generic count attribute also has levels such as
atom, component and molecule. These cannot be assumed for a sequence. A
partial declaration calls for an element-level review. It is insufficient
evidence for adding a getter or advertising a capability.

## Small molecule projections on 26 December 2026

The [28 additional directions](../../tests/conversion_truth/test_declared_small_molecule_edges.py)
cover RDKit, OpenFF Molecule and Topology, SMILES strings and files and
MolSys to RDKit. Each case invokes the registered adapter and the public
conversion independently. Depending on the target, the checks compare
isomeric graph, atomic inventory, formal and partial charges, stereo,
chain labels or selected coordinates with the expected values. Rows
`[2, 0, 2]` distinguish ordering from membership. The
[profile](../../devtools/data/conversion_execution_baseline.json)
now selects 458 of 598 directions. The remaining 140 include 15 YAML
routes. Exhaustive preflight still covers 52 of 467 direct Tier 1 edges.
The new checks establish behavior on specified projections.

### Reading selected chemical graphs

Use the [chemical form contract](../forms_and_conversions.md#contractual-chemical-interoperability-forms)
when deciding whether to remove ordinary H on input. Parsing the written
inventory first keeps selections and query results on the same atom axis.
With two SMI records, the measured selected MolSys conversion and report
went from eight RDKit parses to two. The analogous single SMILES call
went from four to one. [The controls](../../tests/form/string_smiles/test_graph_projection.py)
exercise query isolation, strict loss, isotope refusal and Recorda replay.
The independent structure-axis probe found 15 preflight and execution
disagreements in 112 combinations during development and zero after
correction. The [conformer tests](../../tests/form/openff_Molecule/test_conformer_axis.py)
check the delivered data separately.

The inventory now has 3,758 declarations on 99 forms. There are 2,257
direct, 131 derived and 1,370 delivered via conversions. None is unreachable
by the static check. The 251 partial element levels and 131 unadvertised
getter candidates remain subject to review. Both SMILES adapters added
11 chemical declarations. The OpenFF adapters count structures directly.

### Comparing exports to RDKit

Reproduce with `python devtools/scripts/audit_native_conversion_routes.py --chemical-bridges --repetitions 3`.
The [development receipt](../release_1_0_status.md#graph-conversions-and-hydrogen-policy-on-26-december-2026)
includes the source, versions, command and observations.

| Input | Direct median (ms) | Via MolSys median (ms) | Direct map labels |
|---|---:|---:|---|
| `[H:23][O:7][2H:19]` | 0.578 | 142.823 | 23, 7, 19 |
| OpenFF Molecule with three conformer requests | 3.516 | 150.031 | 8 and 37 at positions 0 and 4 |

Both paths preserved the tested chemical graph. The OpenFF round trip also
checked the selected conformers and charges. Both native paths returned
zero map numbers throughout. Keep these direct converters until the native
path can reproduce the required labels. These local timings cover two
small examples and do not predict performance for other inputs.

## Declarative forms on 26 December 2026

Profile 39 exercises all 15 directions between YAML files, typed
dictionaries and native MolSys, Topology and Structures, including file
identity. Run the [edge tests](../../tests/conversion_truth/test_declared_yaml_edges.py)
with [access checks](../../tests/basic/test_declarative_access.py) and
[index assignments](../../tests/basic/test_native_index_assignments.py).
The [receipt](../release_1_0_status.md#conversion-and-access-by-form-on-26-december-2026)
contains the commands, versions, measured fields and the full static census.
125 directions remain outside this profile.

* Compare native selected axes, including structures `[2, 0, 2, 1]`.
  Preserve source order for stable inventory, supplied atom positions
  for isolated structural arrays and unchanged bytes for whole-file copies.
  Verify temperature, energy, time, units and partially missing observations.
  Reject incompatible destination writes before replacing existing content.
* Read one snapshot per declarative cursor. Check stride, final partial
  chunk, empty axes, repeated positions and continued availability of
  previously returned dictionaries. Compare against a source replaced
  between cursors. Test composite inventory and coordinates.
* Exercise actual edits on typed dictionaries and check a failed batch
  before publication. Reopen the converted files. Never silently accept
  an index change, a read-only path edit or a change to a transient
  chemical state. Verify Recorda evidence for the selected axes.

The static getter census includes 2,257 direct, 131 derived and 1,370
piped declarations. Review 251 partial element-level routes and 131
unadvertised getters on actual examples. The setter inventory has 519
candidates for declared attributes across 16 forms. Five bodies directly
raise on entry. Verify the MDTraj atom ID, coordinate and box setters,
PDBFixer group name and OpenMM State coordinates separately. A captured
State is immutable. Its system-level wrapper delegates to the same
refusal, illustrating the limit of classifying functions by their bodies.

| Iterator factory | Candidate | Direct refusal | Absent |
| --- | ---: | ---: | ---: |
| Inventory | 16 | 48 | 35 |
| Structures | 26 | 40 | 33 |

These counts include native delegation for declarative inputs. A pure
atom-position query also has a common route independent of the inventory
factory. Do not count that as proof that the adapter can deliver names,
IDs or structural data. Apply the [four checks](../forms_and_conversions.md#four-checks-per-form)
to every subsequent conversion family.

## Coordinate forms on 26 December 2026

The [coordinate profile](../conversion_execution.md#coordinate-execution-on-26-december-2026)
covers eleven directions. Twenty direct and public checks executed.
Both CuPy checks skipped. Removing TRJPK retired three registrations.
The [shared receipt](../release_1_0_status.md#coordinate-forms-and-structure-series-on-26-december-2026)
holds `form-access.tsv` and the complete access audit. The 98 forms
declare 3,751 attributes. They have 519 setter candidates on declared
fields, 17 inventory factories and 30 structure factories. These are
static counts. Positional atom traversal can use the common index route
without an inventory factory.

Keep the [four checks](../forms_and_conversions.md#four-checks-per-form)
together for MDTraj setters and iterators, then revisit the graph forms.
The execution profile still excludes 111 directions. A different
denominator applies to preflight, with exhaustive loss accounting on
58 of 467 direct Tier 1 directions.

## Resident MDTraj on 26 December 2026

[The resident changes](https://git.uibcdf.org/MolI/molsysmt/commit/80aa49c31c2e34dcd72a50dd6c2657a2276a310f)
were checked against provider arrays and independently specified water
inventories. The [52 inventory values](../../tests/form/mdtraj_Topology/test_inventory_values.py)
cover both forms. Individually and jointly requested chain types agree.
Component names follow the reconstructed chemistry in MDTraj and OpenMM.
Chain IDs remain available. A chain name is absent from both resident
forms and both MDTraj HDF5 access routes. A structure position does
not supply a stored structure ID.

[Assignment and iteration controls](../../tests/form/mdtraj_Trajectory/test_resident_access.py)
cover shared topology serials, reordered writes on both axes, unit conversion,
fractional clocks, cells, invalid edits, partial last blocks, independent
trajectory objects and Recorda. Inventory traversal snapshots the selected
values. [Lazy index blocks](https://git.uibcdf.org/MolI/molsysmt/commit/dbaef611c5291cd8812008c8789b2f293b897c6e)
avoid preallocating the full implicit axis. One test observes memory after
taking the first three positions of a strided 150,000-position axis.

Both the direct and public calls ran for 8/8 topology and 15/17 trajectory
destinations. PyTraj remains deferred. The [evidence](../release_1_0_status.md#openmm-forces-and-resident-mdtraj-on-26-december-2026)
maps each outgoing direction to its node IDs. The static audit now has
3,746 declarations, 525 setter candidates on declared fields, 19 inventory
and 31 structure iterator candidates. No change to the 595 directions.
Continue with the graph forms and the remaining file adapters under
[the four checks](../forms_and_conversions.md#four-checks-per-form).

## Graphs and cards on 27 December 2026

[NetworkX positions](https://git.uibcdf.org/MolI/molsysmt/commit/c658910f12b4910554c8b7d72ea0bb54a8370bdd)
and [RDKit conformers](https://git.uibcdf.org/MolI/molsysmt/commit/04a6877f3e5ed7c99b3652c17f96f8055821401a)
now have execution controls for conversions, available attributes,
validated edits and iteration. The [CHARMM issue](../pending_bugs/charmm_psf_crd_composition.md)
also exposed differences between path and parsed card access. Both
now deliver the same 13 fields and reject edits. Check the
[18 directions and exact reruns](../conversion_execution.md#graph-and-charmm-execution-on-27-december-2026)
and the [receipt](../release_1_0_status.md#graphs-and-charmm-cards-on-27-december-2026).
Profile v42 leaves 102 of 596 registered directions outside the plan.
Next review `file:mdcrd` and `file:top` with all four checks. Treat
PyTraj as deferred.

## TOP and MDCRD on 27 December 2026

[TOP occurrence expansion](https://git.uibcdf.org/MolI/molsysmt/commit/f0cf3458813980601ab4a5ac329d96cab732dc81)
and [MDCRD binding](https://git.uibcdf.org/MolI/molsysmt/commit/ac4b932ba124ccda1225516b3b27395968c401da)
add eight tested directions to [the plan](../conversion_execution.md#top-and-mdcrd-execution-on-27-december-2026).
See the [receipt](../release_1_0_status.md#gromacs-top-and-amber-mdcrd-on-27-december-2026)
for 16 corresponding node IDs and the complete static access table.

* TOP declares 21 fields. Three direct getters cover the count, working
  charges and atom force-field types. Native projections serve the rest.
  The [tests](../../tests/form/file_top/test_inventory.py) check repeated
  copies, the explicit graph, selection order, immutability, snapshot
  iteration and Recorda.
* A raw MDCRD has zero addressable fields. Its handler has six. The two
  partial levels in the static audit are expected. Atom positions and
  counts cannot be grouped without topology. The
  [tests](../../tests/form/file_mdcrd/test_layout.py) compare values
  with ParmEd and exercise box absence, selected reads, refused edits,
  truncated records, units, independent chunks, H5MSM and Recorda.

Continue with both resident GROMACS topology providers. Compare direct
and native routes before consolidating any converter. Preserve the
distinction between local labels, occurrence indices and force-field
terms.

## Parsed GROMACS topologies on 27 December 2026

[The nine new directions](../conversion_execution.md#parsed-gromacs-execution-on-27-december-2026)
bring the plan to 511 of 600. The same control exercises all 121 declared
fields across the two forms, refused edits, iterator order, reader copies
and H5MSM reopening. Use [the access contract](../forms_and_conversions.md#querying-parsed-gromacs-readers)
when comparing assignments, unknown labels and molecule occurrences.
The reverse ParmEd route now owns its graph and carries the requested
coordinate and box rows. Preserve direct paths for interaction terms
and serial number handling. The [receipt](../release_1_0_status.md#parsed-gromacs-topologies-on-27-december-2026)
identifies the tests and five-repetition comparison.

## Resident structures on 27 December 2026

The [parsed structure receipt](../release_1_0_status.md#parsed-pdb-and-mmcif-on-27-december-2026)
adds 13 tested directions. The [two form contracts](../forms_and_conversions.md#querying-parsed-molecular-structures)
also cover reads, refusals to edit, inventory traversal and structure
traversal. Reuse the native chemical state for OpenMM from a parsed
block. Keep a standalone structural projection when repeated atom
positions are significant. Next compare the eight OpenMM construction
and copy routes against their required input and state domains.

## OpenMM System on 27 December 2026

The [two outgoing directions](../conversion_execution.md#openmm-system-execution-on-27-december-2026)
now have checks for snapshots and Reference contexts. The [receipt](../release_1_0_status.md#openmm-particle-models-on-27-december-2026)
includes the reproducer for partial coordinates and the result with
the complete particle axis. Continue with the six directions from
native systems and OpenMM topologies.

## OpenMM construction on 27 December 2026

Profile v48 covers the [six construction directions](../conversion_execution.md#openmm-construction-on-27-december-2026).
The [record](../release_1_0_status.md#openmm-construction-and-access-on-27-december-2026)
also covers selected atom order in Recorda, live coordinate assignments,
snapshot traversal, and an independent Simulation topology. Continue with
PDB text to PDBFile and PDBFixer, then MolSys to PDBFixer.

## PDB poses and XYZ on 27 December 2026

Profile v49 adds [three PDB routes](../conversion_execution.md#pdb-poses-on-27-december-2026).
The [PDB receipt](../release_1_0_status.md#pdb-poses-and-access-on-27-december-2026)
covers graph queries, independent iteration, PDBFixer edits and read-only
representations. Profile v50 adds [two native projections](../conversion_execution.md#native-xyz-projections-on-27-december-2026)
to XYZ. Their [checks](../release_1_0_status.md#native-xyz-projections-on-27-december-2026)
distinguish absent inputs, empty selections and selected alternate sites.
All five directions have scoped preflight. The next local batch covers
five ViewerJSON directions and three involving `molsysviewer.View`.
Follow the [four controls](../forms_and_conversions.md#four-checks-per-form)
on these development forms independently of final pair qualification.

## Graphics and PDB identifiers on 28 December 2026

The [graphics replay](../conversion_execution.md#graphics-projections-on-27-december-2026)
added eight directions in v51. In v52, [PDB identifiers](../conversion_execution.md#pdb-identifiers-on-28-december-2026)
add 19 more. The [access review](../release_1_0_status.md#pdb-identifiers-and-write-ownership)
includes the read-only boundary and resident iteration. The next batch covered
three UniProt and 16 AlphaFold directions. The two CuPy directions lack
a provider here and 15 PyTraj directions remain deferred.

## UniProt and AlphaFold identifiers on 28 December 2026

[Profile v53](../conversion_execution.md#uniprot-and-alphafold-identifiers-on-28-december-2026)
adds three UniProt and 15 AlphaFold directions at [21b75e1fe](https://git.uibcdf.org/MolI/molsysmt/commit/21b75e1fef31d2ddece9346ad4d1681064e13849).
The [16th AlphaFold route](define_model_aware_alphafold_sequence_and_fasta_export.md)
refuses FASTA output before I/O. Keep it outside the 582 assigned
directions. The [four controls](../release_1_0_status.md#uniprot-and-alphafold-entry-checks)
include grouped reads, protected destinations, unsupported edits,
iteration, Recorda and the selected-entry follow-up at [4a8ce995b](https://git.uibcdf.org/MolI/molsysmt/commit/4a8ce995b596d83519f724790ffe2350295168d2).
Continue checking access on forms whose conversions already have cases.

## FASTA and PIR access on 28 December 2026

[Profile v54](../conversion_execution.md#fasta-and-pir-files-on-28-december-2026)
adds two PIR native outputs and covers 584 of 602 direct directions.
The [shared controls](../../tests/form/test_sequence_file_inventory.py)
check the getters and iterators on both files and reject edits to the file.
Compare Biopython Seq and SeqRecord next. Keep the length of an undefined
sequence separate from the availability of letters and labels.

## Biopython sequences and H5MSM access on 28 December 2026

The [Biopython checks](../conversion_execution.md#biopython-sequences-on-28-december-2026)
preserve arbitrary letters and the sequence position axis. The
[H5MSM checks](../forms_and_conversions.md#h5msm-inventory-cursors)
exercise both inventory and structure traversal. The partial label
getter shares the native missing-ID convention. The profile remains
at 584 assigned directions out of 602. Review the native builder and
topology partial element declarations next.

## Local PDB traversal on 29 December 2026

The [blank CRYST1 fix](../archive/resolved_bugs/blank_cryst1_cell.md)
exposed a separate traversal gap. PDB paths passed an unsupported
`step` argument and gzip paths and handlers lacked an iterator.
[3e7b5be11](https://git.uibcdf.org/MolI/molsysmt/commit/3e7b5be114819a75ec2d681b798892cf46c0c846)
routes public cursors through the existing native snapshot. The
[tests](../../tests/form/file_pdb/test_iterator_snapshots.py)
check order, repeated rows, replacement after opening, absence of
unrequested inference and the borrowed handler's lifetime. Across
plain, compressed, text and handler inputs, 1I6C produced the same
39 groups and the requested atom positions `[611, 1, 611]` for models
`[9, 0, 9]`. Each file cursor holds the whole ensemble in memory.

## Native access on 29 December 2026

In [bafe2ce37](https://git.uibcdf.org/MolI/molsysmt/commit/bafe2ce372b4375447e2f15a161f25a196a30b32)
a group can expose several components and apply the full requested
label to every affected row. Conflicting labels are rejected before
the field changes. Recorda associates the requested stable rows with
the edited chemical rows.

[3421b2690](https://git.uibcdf.org/MolI/molsysmt/commit/3421b269031b2cb2afd8d941aadc22a7a6537d2c)
restores both axes for a selected builder copy. Previously even a
request for two out of three atoms returned all three. The
[three destinations](../forms_and_conversions.md#preserving-staged-builder-data)
distinguish a staged declaration from a finalized system. Direct
molecule membership without groups now survives a builder query.
The builder delegates 39 existing getters to Topology and borrows the
joined domains for the remaining 57 missing element and field pairs.
The [controls](../../tests/form/molsysmt_MolSysBuilder/test_cross_domain_access.py)
include a nonreference state, null types, vacancies, edits, both cursors
and reopening the conversion record. A separate control verifies that
Topology refuses all 37 requests that need the component axis.

The focused offline selection passed 4,710 tests with 66 warnings under
Python 3.14 and pytest-receptor. The inventory now counts 261 partial
field declarations, down from 302, and 50 inventory and 55 structure
cursor candidates. It still counts 541 setter candidates. Of 602
conversion directions, 584 had an assigned execution plan.

## Chemical and sequence access on 29 December 2026

Six failures reproduced on `97a0ada09` in an isolated source tree.
Three affected the representation of unknown H5MSM labels, one expected
a TOP label string for an absent value and two expected an obsolete
iterator refusal. The [H5MSM change](https://git.uibcdf.org/MolI/molsysmt/commit/02a282020ad1549c838911fef12cf4aafc5d5b02)
preserves literal text independently of the null mask. The
[column controls](../../tests/form/file_h5msm/test_selected_atom_columns.py)
cover versions 0.5, 0.6 and 1.0. The
[state query controls](../../tests/form/file_h5msm/test_scoped_state_queries.py)
also check [whole-system internal bond positions](https://git.uibcdf.org/MolI/molsysmt/commit/91ee2fc6a6bfc5035bf28fa5410e7c2a8522c67b)
on a path and a borrowed handler. An explicit atom selection keeps
one list per atom, including repeated positions.

- [ChemicalStates and ChemicalStatesDict](https://git.uibcdf.org/MolI/molsysmt/commit/d6f1c6c4b830babd54873060983aca37c8f27595).
  [Four conversion directions and state-scoped reads and writes](../../tests/form/molsysmt_ChemicalStates/test_inventory.py)
  cover independent results, rejected edits, missing component members,
  neighbors and incident bonds. The reference state supplies atom, bond
  and component cursor rows. Use an explicit state in a query to override
  it. Each form rejects 56 parent and field combinations requiring a
  stable inventory. The [journal checks](../../tests/basic/test_recorda_call_provenance.py)
  reopen conversion and edit evidence.
- [FASTA, PIR and UniProt](https://git.uibcdf.org/MolI/molsysmt/commit/e5f65eab4c303d574efeaec095177c2467614054).
  The [sequence controls](../../tests/form/test_sequence_file_inventory.py)
  cover source positions and repeated group and record rows. The
  [offline UniProt replay](../../tests/form/string_uniprot_id/test_offline_access.py)
  counts retrievals. One valid cursor needs one record. Invalid atom,
  component, bond and structure requests fail before retrieval. The
  three forms expose no atomic inventory or trajectory.
- [NetworkX](https://git.uibcdf.org/MolI/molsysmt/commit/d068795759a515ae5dc79226b04e3812fb675f2a).
  [Graph controls](../../tests/form/networkx_Graph/test_resident_access.py)
  cover conversion, label edits, stored formal charges, incident counts
  and independent atom and bond snapshots. A subset containing only
  missing labels keeps its rows when another row carries the field.
  An edge loop counts once and parallel edges count separately.
- [OpenMM coordinate readers](https://git.uibcdf.org/MolI/molsysmt/commit/a7431cdf8f44eecce8228acbdba0c19b0743e912).
  The [CRD controls](../../tests/form/file_crd/test_card_access.py) distinguish
  equal group numbers across segments. The [GRO controls](../../tests/form/file_gro/test_provider_selection_contract.py)
  check literal positions, triclinic cells, empty shapes and two unit
  policies. Inventory reads work without calling the position getter.
  Both readers refuse edits. Atom-index and atom-count requests on
  groups follow the membership axis, including after conversion.

Linux, Python 3.14.10 and pytest-receptor ran offline with Recorda
source `90017534c` isolated from local provider edits. An intermediate
cross-form run passed 2,863 tests, skipped Vina because it was absent
and found one remaining obsolete H5MSM refusal expectation in the
[adapter validator tests](../../devtools/tests/test_validate_form_adapters.py).
The revised test checks both H5MSM cursor implementations and retains
an explicit refusal on OpenMM State. It passed in the final 905-test
selection below. That selection had 51 legacy H5MSM warnings, eight
structure-axis omission warnings and two pandas deprecation warnings.
The broader run was not repeated. These selections overlap.

```bash
python -B -m pytest --receptor=llm -q -m "not network" \
    tests/form/file_h5msm/test_scoped_state_queries.py \
    tests/form/file_h5msm/test_modular_query_projection.py \
    tests/form/file_h5msm/test_selected_atom_columns.py \
    tests/form/file_h5msm/test_selected_hierarchy.py \
    tests/form/test_unavailable_iterator_diagnostics.py tests/form/file_top/test_inventory.py \
    tests/form/molsysmt_ChemicalStates tests/form/molsysmt_ChemicalStatesDict \
    tests/form/test_sequence_file_inventory.py tests/form/string_uniprot_id \
    tests/basic/test_recorda_call_provenance.py devtools/tests/test_validate_form_adapters.py \
    devtools/tests/test_form_consolidation.py --doctest-modules molsysmt/basic/get.py \
    molsysmt/basic/iterator.py molsysmt/native/queries.py molsysmt/native/chemical_states_dict.py \
    tests/form/networkx_Graph tests/form/file_fasta tests/form/file_pir \
    tests/form/test_sequence_only_topology.py tests/form/test_sequence_query_scope.py \
    tests/basic/iterator tests/form/openmm_CharmmCrdFile tests/form/openmm_GromacsGroFile \
    tests/form/file_gro tests/form/file_crd tests/conversion_truth/test_declared_gro_edges.py
```

The consolidation inventory counts 3,982 read declarations including
153 derivations and 1,457 available only by conversion. All have a
route on at least one axis. The 258 partial declarations include
intentional refusals. Conversion assignments remain at 584 of 602.
Keep runtime verification and source fidelity distinct from those counts.

## Inventory and connectivity on 29 December 2026

[Implementation](https://git.uibcdf.org/MolI/molsysmt/commit/95ae6b65b6d57745b6f79b374e8a8c9438f32e51)
for [#29](https://git.uibcdf.org/MolI/molsysmt/issues/29).
The [three small sources](../../tests/form/test_inventory_without_graph.py)
have three atoms in two groups. Previously the Bio.PDB cursor returned
three components after constructing an empty state, although a direct
component query failed. The adapter now builds a Topology and aligned
Structures and leaves the chemical domain absent, including in native
chunks. Group rows retain `[[0, 1], [2]]`. All 14 component-level field
requests for Bio.PDB and ten each for CHARMM CRD and the OpenMM card
reader raised `NotWithThisFormError` in both get and Iterator. Read-only
sources still reject edits. The explicit supported fields on these forms
remain available on their own axes.

[Selection controls](../../tests/basic/select/test_identifier_membership.py)
distinguish an unavailable relation, an available graph with zero hits
and a quoted label or bound variable with the spelling of a column.
Projecting atom matches onto edges preserves the positions of bonds
whose endpoints both match. The [typed state check](../../tests/form/molsysmt_ChemicalStatesDict/test_queries.py)
uses different graphs, charges and components on two states and a
separate Topology. It forbids decoding, rejects unequal atom counts
and checks that the original reference state still applies afterwards.
The public selection operation retains its existing Recorda boundary.

On Linux x86-64 with Python 3.14.10 and isolated Recorda source
`90017534c`, both offline selections passed. The first ran 1,270 tests
and doctests with 12 warnings. The second ran 493 with 51 legacy H5MSM
warnings after adding the selected-state check. The two JUnit records
share 156 case identifiers, giving 1,607 distinct passing cases. A new
run of the first command will also discover the additional check.

```bash
python -B -m pytest --receptor=llm -q -m "not network" tests/form/test_inventory_without_graph.py \
    tests/form/biopython_PDBStructure tests/form/file_crd tests/form/openmm_CharmmCrdFile \
    tests/form/molsysmt_ChemicalStates tests/form/molsysmt_ChemicalStatesDict \
    tests/form/test_parent_bond_queries.py tests/basic/iterator tests/basic/select tests/basic/get \
    molsysmt/basic/select.py molsysmt/basic/iterator.py --doctest-modules --tb=short

python -B -m pytest --receptor=llm -q -m "not network" \
    tests/form/molsysmt_ChemicalStatesDict/test_queries.py \
    tests/form/file_h5msm/test_scoped_state_queries.py \
    tests/form/file_h5msm/test_modular_query_projection.py \
    tests/form/file_h5msm/test_selected_atom_columns.py \
    tests/form/file_h5msm/test_selected_hierarchy.py \
    tests/form/test_unavailable_iterator_diagnostics.py \
    tests/basic/test_recorda_call_provenance.py tests/form/test_sequence_only_topology.py \
    tests/form/test_sequence_query_scope.py tests/form/test_sequence_file_inventory.py \
    tests/form/test_inventory_without_graph.py tests/basic/select/test_identifier_membership.py \
    tests/basic/select/test_empty_bonded_to.py tests/form/test_deposited_atom_queries.py \
    devtools/tests/test_form_consolidation.py devtools/tests/test_validate_form_adapters.py \
    --doctest-modules molsysmt/basic/select.py molsysmt/basic/iterator.py --tb=short
```

Continue with the remaining external inventory cursors. Compare parent
rows, absent memberships and selected atom order against the source.
Keep setter candidates and unassigned conversion directions separate
from this evidence.

## MDAnalysis local positions on 29 December 2026

[Implementation](https://git.uibcdf.org/MolI/molsysmt/commit/e62fb72246dadb971a6d1ad7102de0486bc0323a)
for [#29](https://git.uibcdf.org/MolI/molsysmt/issues/29). On a view of
parent atoms `[3, 1, 2]`, the original atom-name query matched A3 at
position 2 while the getter returned A3 at 0. Conversion to a native
inventory sorted the retained atoms before applying the predicate.
The [local inventory tests](../../tests/form/MDAnalysis_AtomGroup/test_local_inventory.py)
now compare the selected rows, their coordinates and a native conversion.
Recorda reopens the selected positions `[0, 2]` for a view of parents
`[3, 1, 3, 2]`. The [reader tests](../../tests/form/MDAnalysis_AtomGroup/test_reader_iteration.py)
observe the actual frame visits, reader restoration on failure, repeated
positions, empty requests and a final short chunk.

The [chemical controls](../../tests/form/MDAnalysis_Topology/test_chemical_state_fidelity.py)
restrict bond metadata to retained endpoints. Repeated atom positions
can occur in neighbor lists. A bond pair must have a unique local position
for each endpoint. A missing bond table and missing charges leave the
chemical domain absent. A charge-only source preserves the assignments
with unavailable connectivity. An explicit empty table supplies zero
stored bonds and partial coverage. The three source forms reject atom-name
edits. AtomGroup and Universe also reject coordinate edits. The tests
compare the source labels, coordinates and cursor before and after rejection.

A separate exploratory comparison used the [four-atom Universe](../../tests/form/conftest.py)
with formal charges `[1, 0, 0, -1]`, its raw topology and a view of
parents `[3, 1, 2]`. For each form, query every declared inventory field
at each supported source level from atom through bond. Exclude atom-level
`n_atoms` and `bonded_atom_pairs`, bond-level `bonded_atoms` and structural
series. Compare the printed values of each getter with flattened blocks
of two from Iterator. All three forms matched on 249 row-valued combinations
each. Each rejected 49 aggregate counts for iteration. This comparison
checks row alignment. The independent regression tests supply the expected
values, units and endpoint identities.

The [combined inventory](../conversion_execution.md#reproducing-the-combined-inventory)
found one additional gap. Universe advertised velocities but the system
getter failed. [These controls](../../tests/form/MDAnalysis_Universe/test_structural_contract.py)
cover repeated frame order, nm/ps, an empty selection, a missing velocity
series and a missing reader. All 61 AtomGroup, 54 Topology and 61 Universe
declarations now have a route on every declared element. The generated
Topology isotope wrapper remains unadvertised. The reader has no verified
isotope assignment route. The 99-form audit still counts 257 partially
covered declarations and 84 unadvertised getter candidates.

On Linux x86-64, Python 3.14.10, MDAnalysis 2.11.0 and isolated Recorda
source `90017534c`, the three selections below passed 1,700, 127 and
366 tests respectively. The last repeated the affected paths after the
system velocity repair. Deduplication by JUnit class and case name gives
1,829 passes and one omitted PyTraj direction. The first and third runs
both skipped that direction. The second includes the intentional FASTA
refusal. None of these cases adds a successful conversion direction.

```bash
python -B -m pytest --receptor=llm -q -m "not network" tests/form/MDAnalysis_AtomGroup \
    tests/form/MDAnalysis_Topology tests/form/MDAnalysis_Universe \
    tests/form/MDAnalysis_topology_PDBParser tests/basic/get tests/basic/iterator \
    tests/basic/select tests/basic/test_set_contracts.py \
    tests/basic/test_recorda_call_provenance.py tests/form/test_inventory_without_graph.py \
    tests/form/test_unavailable_iterator_diagnostics.py \
    tests/form/test_parent_bond_queries.py tests/form/molsysmt_ChemicalStates \
    tests/form/molsysmt_ChemicalStatesDict tests/native/test_chemical_domain_separation.py \
    tests/_private/argdigest/test_quantity_digesters.py \
    tests/_private/argdigest/test_structure_shape_digesters.py \
    tests/conversion_truth/test_declared_native_edges.py \
    tests/conversion_truth/test_declared_pdb_edges.py \
    tests/conversion_truth/test_declared_docking_edges.py \
    devtools/tests/test_form_consolidation.py --doctest-modules molsysmt/basic/get.py \
    molsysmt/basic/iterator.py molsysmt/basic/select.py --tb=short

python -B -m pytest --receptor=llm -q -m "not network" \
    tests/form/MDAnalysis_AtomGroup/test_local_inventory.py::test_recorda_keeps_the_selected_occurrences \
    tests/form/string_alphafold_id/test_fasta_refusal.py \
    tests/form/file_h5msm/test_scoped_state_queries.py \
    tests/form/file_h5msm/test_modular_query_projection.py \
    tests/form/file_h5msm/test_selected_hierarchy.py \
    devtools/tests/test_validate_form_adapters.py --tb=short

python -B -m pytest --receptor=llm -q -m "not network" tests/form/MDAnalysis_AtomGroup \
    tests/form/MDAnalysis_Topology tests/form/MDAnalysis_Universe \
    tests/form/MDAnalysis_topology_PDBParser tests/basic/get/test_piped_attributes.py \
    tests/basic/iterator tests/basic/select/test_mdanalysis_structure_scope.py \
    tests/basic/test_recorda_call_provenance.py tests/form/test_inventory_without_graph.py \
    tests/conversion_truth/test_declared_native_edges.py \
    tests/_private/argdigest/test_quantity_digesters.py --doctest-modules \
    molsysmt/form/MDAnalysis_Universe/get_structural_attributes.py --tb=short
```

## ParmEd access on 29 December 2026

[Implementation](https://git.uibcdf.org/MolI/molsysmt/commit/6ad36f45b26bc50c8370a0b96ea0eafd8cdbd16c)
for [#29](https://git.uibcdf.org/MolI/molsysmt/issues/29). The original
`parmed.Structure` cursors rejected the arguments passed by `msm.Iterator`.
The GROMACS reader could already traverse coordinates and stable inventory.
Both now use the same inventory cursor, including bond and component rows.
The [two-copy control](../../tests/form/parmed_Structure/test_inventory_iteration.py)
checks `[7, 1, 7]` on structures `[2, 0, 2]`. An attribute block retains
each occurrence. An independent MolSys retains atoms `[1, 7]` and all
three structure positions. A guarded coordinate array verifies that native
conversion selects both axes together. Inventory predicates request zero
coordinate structures.

Both forms expose 69 attributes. The [GROMACS field check](../../tests/form/parmed_GromacsTopologyFile/test_reader_fields.py)
covers the new entity and component declarations, including missing labels.
Plain Structure now supplies force-field labels and bond pairs. Both forms
read B factors on the system axis. When the provider has only a cell, a
box block is available and coordinates are absent. A mismatched cell count
raises before returning an apparently valid subset. Edits of atom names,
charges and coordinates through `set` raise and preserve the source.

The [MOL2 report control](../../tests/form/parmed_Structure/test_file_projections.py)
checks stored poses after an atom edit. The live pose determines the
available coordinate structures. The report counts omitted stored poses.
Availability checks must leave ParmEd's cache intact. The [Recorda tests](../../tests/form/parmed_GromacsTopologyFile/test_resident_readers.py)
reopen the original molecule occurrence evidence after atom selection.

The exploratory comparison used the [two-copy topology](../../tests/form/parmed_GromacsTopologyFile/data/two_copies.top)
and its detached Structure. For each inventory field and compatible source
element, compare `get` with flattened blocks of two using NumPy equality
and elementary charge units. Omit unavailable values, aggregate atom-level
`n_atoms` and pair lists, and bond-level `bonded_atoms`. Each form matched
267 combinations. Each rejected 49 aggregate counts for iteration.
The combined inventory assigns 584 of 602 conversion directions. The
[access counts](../conversion_execution.md#comparing-conversion-and-access-coverage)
describe declared routes.

On Linux x86-64, Python 3.14.10, ParmEd 4.3.1 and isolated Recorda
source `90017534c`, both selections below passed. The first includes
the MOL2 regression and the second covers the two provider families and
the declared native routes. The runs passed 1,106 and 566 cases. JUnit
class and case names give 1,586 distinct passes. The second run skipped
48 cases requiring Amber LEaP and one requiring PyTraj.

```bash
python -B -m pytest --receptor=llm -q -m "not network" \
    tests/form/parmed_Structure/test_inventory_iteration.py \
    tests/form/parmed_Structure/test_file_projections.py \
    tests/form/parmed_GromacsTopologyFile/test_reader_fields.py tests/basic/select \
    tests/basic/get tests/basic/iterator tests/form/MDAnalysis_AtomGroup \
    tests/form/MDAnalysis_Universe --doctest-modules molsysmt/basic/get.py \
    molsysmt/basic/iterator.py --tb=short

python -B -m pytest --receptor=llm -q -m "not network" tests/form/parmed_Structure \
    tests/form/parmed_GromacsTopologyFile \
    tests/form/test_unavailable_iterator_diagnostics.py \
    tests/form/test_parent_bond_queries.py tests/basic/get/test_piped_attributes.py \
    tests/basic/iterator tests/basic/test_recorda_call_provenance.py \
    devtools/tests/test_form_consolidation.py devtools/tests/test_validate_form_adapters.py \
    --tb=short tests/conversion_truth/test_declared_native_edges.py \
    tests/conversion_truth/test_resident_inventory_coordinates.py \
    tests/basic/get/test_mixed_mechanical_pipes.py \
    tests/basic/get/test_tier1_attribute_pipes.py --doctest-modules \
    molsysmt/form/parmed_Structure/get_mechanical_attributes.py \
    molsysmt/form/parmed_Structure/get_structural_attributes.py
```

## Resident MDTraj and system queries on 29 December 2026

[MDTraj 1.11.2](https://git.uibcdf.org/MolI/molsysmt/commit/887a2d001012670afaf11656c11346339717d0ce)
uses one inventory cursor for both resident forms. On two waters, the
[raw bond pairs](../../tests/form/mdtraj_Topology/test_inventory_values.py)
follow positions `[3, 1, 3, 0]`. The component rows for `[1, 0, 1]`
give the second water, the first and the second again. Individual
getters, grouped queries and blocks agree. The 52 topology and 61
trajectory declarations have routes on every listed level. An
inventory predicate requests zero structures.

The [five-structure control](../../tests/form/mdtraj_Trajectory/test_resident_access.py)
first rejected a rotated cell after changing the time. The revised
assignment validates every field on one trajectory before publishing
changes. The invalid call preserves the XYZ buffer, time, cell, serials
and RMSD traces. A valid call updates the shared topology and selected
positions and invalidates those traces. Retain the [direct pose exports](../../tests/conversion_truth/test_resident_sequence_and_pose_exports.py)
and the [measured route decisions](../release_1_0_status.md#inventory-and-first-route-decisions).

[AMBER and PDBQT](https://git.uibcdf.org/MolI/molsysmt/commit/a3503ac66de132a881dc8905b89738492e7e481b)
now deliver the stored arrays on the system axis. The [restart fixture](../../tests/form/file_inpcrd/test_getters.py)
uses three atoms first without velocities or cell and then with both.
The source path and OpenMM reader preserve `[2, 0, 2]` on both particle
arrays and `[0, 0, 0]` in two blocks. Each path cursor opens the restart
once. An empty structure selection yields no blocks. The [PDBQT controls](../../tests/form/file_pdbqt/test_native_contract.py)
compare written values with serials 17, 3, 45 and 90 on the path, text
and handler. The charge and AutoDock arrays remain one value per atom.
Positions and B factors repeat with the selected structure.

[ViewerJSON](https://git.uibcdf.org/MolI/molsysmt/commit/67cffcc13029a7bbff6b7d5ce56d109525c67303)
preserves the optional charge column on a [system query](../../tests/form/molsysmt_ViewerJSON/test_graphics_routes.py)
including zero and None. Editing the returned list leaves the payload
unchanged. The [PBC control](../../tests/molsysviewer_molsysmt/test_pbc_tools.py)
confirms that `cubic` classifies mean angles, including for unequal lengths
and mixed structures. Use the stored vectors for geometry.

Linux, Python 3.14.10, PyUnitWizard 0.29.8 and an isolated Recorda
source at `90017534c0d4019111f143f5b25c0301a901bb5a`. The five runs
below use `python -B -m pytest --receptor=llm -q -m "not network"`.
Deduplicating JUnit class and case names gives 2,686 passing nodes.
One PyTraj and eleven Vina nodes skipped. These are focused checks on
successive revisions. The first run preceded the extra selection test.
After moving the new OpenMM getters before the adapter export list,
the initially failing restart test passed individually and in both
subsequent runs.

| Scope | Passed | Skipped |
| --- | ---: | ---: |
| Both MDTraj forms and selection | 1,272 | 0 |
| MDTraj, access, conversions and doctests | 792 | 1 |
| Box classification, add-on, CHARMM, physchem and doctests | 125 | 0 |
| Restart, PDBQT and shared access | 938 | 11 |
| Graphics, provider regressions and adapter checks | 347 | 0 |

```bash
python -B -m pytest --receptor=llm -q -m "not network" tests/form/mdtraj_Trajectory tests/form/mdtraj_Topology tests/basic/select --tb=short
python -B -m pytest --receptor=llm -q -m "not network" tests/form/mdtraj_Trajectory/test_resident_access.py tests/form/mdtraj_Topology/test_inventory_values.py tests/form/test_parent_bond_queries.py tests/form/test_unavailable_iterator_diagnostics.py tests/basic/get tests/basic/iterator tests/basic/test_set_contracts.py tests/basic/test_recorda_call_provenance.py tests/conversion_truth/test_declared_native_edges.py tests/conversion_truth/test_resident_mdtraj_labels.py tests/conversion_truth/test_resident_sequence_and_pose_exports.py devtools/tests/test_form_consolidation.py devtools/tests/test_validate_form_adapters.py --doctest-modules molsysmt/basic/set.py molsysmt/basic/iterator.py --tb=short
python -B -m pytest --receptor=llm -q -m "not network" tests/scientific_truth/pbc/test_box_classification.py tests/molsysviewer_molsysmt/test_pbc_tools.py tests/form/parmed_GromacsTopologyFile/test_reader_fields.py tests/basic/convert/mult_to_one/test_charmm_psf_crd.py tests/form/file_crd/test_card_access.py tests/physchem/test_reference_provenance.py tests/physchem/test_collantes_legacy_contract.py --doctest-modules molsysmt/pbc/get_shape_from_box.py molsysmt/pbc/get_shape_from_angles.py --tb=short
python -B -m pytest --receptor=llm -q -m "not network" tests/form/file_inpcrd tests/form/test_coordinate_only_atom_indices.py tests/form/test_unavailable_iterator_diagnostics.py tests/native/test_pdbqt_file_handler.py tests/form/file_pdbqt tests/basic/test_recorda_call_provenance.py tests/basic/get tests/basic/iterator tests/form/XYZ/test_public_coordinate_delivery.py tests/basic/convert/mult_to_one/test_charmm_psf_crd.py devtools/tests/test_form_consolidation.py devtools/tests/test_validate_form_adapters.py --doctest-modules molsysmt/basic/iterator.py molsysmt/basic/get.py --tb=short
python -B -m pytest --receptor=llm -q -m "not network" tests/form/molsysmt_ViewerJSON tests/basic/test_declarative_access.py tests/form/XYZ/test_public_coordinate_delivery.py tests/form/file_inpcrd/test_getters.py tests/form/file_pdbqt/test_native_contract.py tests/form/mdtraj_Trajectory/test_resident_access.py tests/form/mdtraj_Topology/test_inventory_values.py tests/basic/test_recorda_call_provenance.py devtools/tests/test_form_consolidation.py devtools/tests/test_validate_form_adapters.py --tb=short
```


## Resident hierarchy on 1 January 2027

The [shared projection](../../molsysmt/form/_engine_inventory.py)
gathers hierarchy values from the full MDTraj or OpenMM inventory.
The [crossing-bond fixture](../../tests/form/test_parent_bond_queries.py)
contains two three-atom groups and one ion. Atom positions 1 and 4 share
a bond. The molecule and entity assignments are both
`[0, 0, 0, 1, 1, 1, 2]`. Component membership is
`[0, 0, 0, 1, 0, 0, 2]`. Check the original edge order and the
separately sorted native edge table. The first component has two
molecules, entities and chains. A repeated component selection counts
chains per occurrence and distinct molecules and entities over the union.

The [two waters and an ion](../../tests/form/mdtraj_Topology/test_inventory_values.py)
give two chains for the water entity and one for the ion. The selection
`[1, 0, 1]` returns chain counts `[1, 2, 1]` and three distinct chains.
The [six-provider checks](../../tests/form/test_provider_nucleotide_counts.py)
compare single fields, grouped fields, empty selections and inventory
batches. [MDAnalysis chemistry](../../tests/form/MDAnalysis_Topology/test_chemical_state_fidelity.py)
also checks a reversed AtomGroup with a forbidden trajectory read.

The access audit distinguishes real fields from compatibility getters.
For example a bare MDTraj topology has no coordinate or structure axis.
The generated MDAnalysis isotope getter has no stored isotope source.
Keep these fields outside the declared capabilities.

The [OpenMM conversion control](../../tests/form/test_openmm_inventory_projections.py)
reopens the journal and checks the selected atoms, inference switch and
declared, inferred and retained bond counts. The [MDTraj edit](../../tests/form/mdtraj_Trajectory/test_resident_access.py)
checks the assigned positions, units and effective atom and structure
axes. The [AtomGroup selection](../../tests/form/MDAnalysis_AtomGroup/test_local_inventory.py)
retains repeated positions. These controls used Recorda `90017534c0d4019111f143f5b25c0301a901bb5a`.
The changed getters and iterators gather existing assignments. They
need no journal of their own. Review again if they choose a chemical
model, alter the source or change the underlying inventory reader.

On Linux and Python 3.14.10, the selection below passed 3,547 cases
with MDTraj 1.11.2, OpenMM 8.6.1 and MDAnalysis 2.11.0. The 12 warnings
concern PDB defaults, dummy cells and the DCD reader. A second run
passed 238 cases on MDTraj HDF5, OpenMM PDB, MDTraj selection and
projected hierarchy queries. Use one thread and OpenMM Reference.

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 RAYON_NUM_THREADS=1
export OPENMM_CPU_THREADS=1 OPENMM_DEFAULT_PLATFORM=Reference NUMEXPR_NUM_THREADS=1
export CUDA_VISIBLE_DEVICES="" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -B -m pytest -p pytest_receptor.plugin -p no:cacheprovider --receptor=llm -q \
  tests/form/mdtraj_Topology tests/form/mdtraj_Trajectory \
  tests/form/openmm_Topology tests/form/openmm_Modeller tests/form/openmm_Simulation \
  tests/form/pdbfixer_PDBFixer tests/form/test_parent_bond_queries.py \
  tests/form/test_provider_nucleotide_counts.py tests/form/test_openmm_inventory_projections.py \
  tests/form/MDAnalysis_Topology tests/form/MDAnalysis_Universe tests/form/MDAnalysis_AtomGroup \
  tests/basic/get/test_native_scalar_delivery.py --doctest-modules molsysmt/basic/get.py \
  -m 'not network'
python -B -m pytest -p pytest_receptor.plugin -p no:cacheprovider --receptor=llm -q \
  tests/form/mdtraj_HDF5TrajectoryFile tests/basic/select/test_mdtraj_comparisons.py \
  tests/form/test_projected_hierarchy_queries.py tests/form/openmm_PDBFile -m 'not network'
```

## Reader coverage on 1 January 2027

The review started at `b4428219f`. For each form use the
[attribute audit](../../devtools/scripts/audit_form_attributes.py)
with `--form`, inspect each getter at its catalogued levels and
compare with `msm.has_attribute(source, field, include_none=True)`
and `msm.get(source, **{field: True})`. The original 47 candidates
count fields per form. The table records 44 decisions on real inputs
and three deferred cases.

| Source | Field and observed behavior |
| --- | --- |
| MDTraj PDB and GRO | Two group counts are now public. Check the provider topology, a repeated atom selection and an empty selection. The two readers retain no deposited structure IDs. |
| DCD path and MDTraj DCD | The path has no time or velocity series. Conversion labels structures with source positions. A DCD reader has no group inventory. |
| HDF5 path | No stored structure ID. The [path control](../../tests/form/file_h5/test_file_h5_structural_attributes.py) checks time and velocities independently and verifies private reader closure. |
| MDTraj AMBER restart and Trajectory | The restart has no group axis or structure IDs. The trajectory has no stored structure IDs. The restart has provider time, including a possible implicit zero. |
| OpenMM Topology, Modeller, Simulation and PDBFixer | No independent chain names. Modeller and PDBFixer have no time. PDBFixer also lacks a structure ID. |
| OpenMM PDB and GRO | No time or original structure IDs. Use the original file for labels retained there. |
| OpenMM AmberPrmtopFile | The compatibility getter returns zero structures on a topology-only input. The public query returns None. |
| Native and MDTraj Topology | Both refuse coordinates, box and structure counts. MDTraj has no chain name. |
| ParmEd Structure | Direct structure labels are positional. Neither stored labels nor time are available. |
| StructuresDict and structures YAML | No group axis. The direct group count refuses the query. |
| CHARMM CRD | No box, time or structure ID in the card. |
| PDB handler and PDB text | No time. The text bond-order projection contains missing orders for the tested graph. |
| MDAnalysis Topology | The generated isotope getter returns missing entries. |
| Parsed PDBx container | Formal charge alone does not establish a partial charge. |
| Legacy H5MSM handler | An absent alternate series returns None. Dense alternate labels without site observations cause an explicit refusal. |
| PyTraj Trajectory | Structure count, ID and time remain deferred until the provider is available. |

The [GRO controls](../../tests/form/file_gro/test_provider_selection_contract.py)
check source cursor ownership, reader closure, repeated atoms and
structures, absent time, invalid indices and the [Recorda evidence](../recorda_provenance.md).
The PDB and AMBER tests cover [resident models](../../tests/form/mdtraj_PDBTrajectoryFile/test_axes.py)
and [single restart positions](../../tests/form/mdtraj_AmberRestartFile/test_conversion.py).
These three readers reject coordinate edits. Their new structural
iterators do not add inventory cursors.

The [rhodopsin test](../../tests/form/file_gro/test_mdtraj_connectivity.py)
reproduced 5,601 edges on `ab789897b` and 5,476 on `b4428219f` with
the same data and Rust extension. The [classification correction](../archive/resolved_bugs/folate_group_typing.md)
removed a five-atom override. YPL and LRT are catalogued small molecules.
Neither template matches the fixture atom names. Two YPL groups and one
LRT group lose 52 and 68 internal edges respectively, and five links
to neighbouring groups are absent. ASH and GLH remain unresolved.
The updated guard compares every endpoint across MolSys and MDTraj,
checks all five unresolved groups and tests the template mismatch.
The graph is a candidate inventory with incomplete connectivity.

The [atom count regression](../../tests/form/test_mdtraj_coordinate_streams.py)
checks the complete axis, repeats, empty and invalid positions, and a
combined coordinate query for DCD, XTC, Structures and StructuresDict.
TRR, H5MD and XYZ have independent selected-count controls. The
[inventory](../conversion_execution.md#comparing-conversion-and-access-coverage)
still counts partial declarations when other element levels lack routes.

On Linux/Python 3.14.10 the focused pytest-receptor selections passed
459 reader and conversion tests, 302 provider and absence controls,
100 reference and doctest checks, 124 reader and Recorda tests, and
527 coordinate and query tests. These selections overlap. Recheck
the provider and ownership controls after changes in the selected-axis
readers, capture policy or underlying metadata interpretation.

## Trajectory positions on 1 January 2027

The [position derivation](../../molsysmt/_private/attribute_derivation.py)
uses validated selections or the declared source count. The earlier
query for `atom_index` on the DCD, XTC and TRR paths and the two MDTraj
readers returned None even with valid coordinate selections. These
forms and H5MD now expose positions. MDTraj XTC, TRR and H5MD also
declare `structure_index`. These fields require neither an ID nor a
parent assignment. The [stream test](../../tests/form/test_mdtraj_coordinate_streams.py)
checks repeated positions, empty selections, selected coordinate counts,
the atom iterator and the borrowed cursor. The [TRR](../../tests/form/file_trr/test_native_codec.py)
and [H5MD](../../tests/form/file_h5md/test_h5md.py) controls compare
positions with the original selection and stored steps with provider
observations. These reads have no independent Recorda boundary.
Revisit if the source axis becomes variable or the query starts
reconstructing identity.

The Linux/Python 3.14.10 focused run passed 166 tests with three
structural off-axis warnings. The [access inventory](../conversion_execution.md#comparing-conversion-and-access-coverage)
counts these six new atom declarations as partial. The number of
conversion directions and the available iterator factories are unchanged.

## Joint queries and embedded inventory

On 1 January, `9ea71a891` enabled the [MDTraj HDF5 inventory iterator](../../tests/form/mdtraj_HDF5TrajectoryFile/test_iterator_contract.py)
for a path and an open reader. The tests forbid coordinate reads, check
the original cursor, and verify that the path has closed every private
handle before iteration. The selected labels, components and bond rows
follow source positions and preserve repetitions. A missing or mismatched
topology cannot supply labels. The public iterator now validates the
three Boolean bond field requests as it does other inventory attributes.

In `e70af67d7`, the [TRR control](../../tests/form/file_trr/test_native_codec.py)
on rhodopsin reduced two complete reads to one selected projection of
atoms [5, 1, 5] and structures [2, 0, 2]. The [H5MD control](../../tests/form/file_h5md/test_h5md.py)
uses independent source values, alternate unit policies and repeated
particles. The selected steps retain their labels. An axis-only request
needs no vector read. Missing velocities remain absent and mixed coverage
in the requested TRR rows raises an error. The [GRO control](../../tests/form/file_gro/test_provider_selection_contract.py)
checks one coordinate-bearing private reader per block. Metadata checks
can still scan the titles to establish time coverage.

The final source run passed 272 cases with pytest-receptor on Python
3.14. It included the four linked tests, HDF5 joint and selected queries,
MDTraj topology and stream tests, bond digesters, the CIF inventory
tests, the two form reference guards and the GRO and HDF5 doctests.
The form audit passed all 99 adapters. The 58 inventory candidates now
include the two HDF5 routes. These tests cover stored row access, which
does not create an independent Recorda operation. The conversion tests
verify the selected axes, omitted forces, velocity coverage, nested
GRO calls and failed reads. Review this boundary again if a getter
starts inferring chemistry or the adapter changes field interpretation.

## PDB and GRO provider inventories

The rhodopsin readers reported 5,547 atoms and 349 groups. A selected
group query for atom counts raised `NotWithThisFormError` on both
readers and a query for atom names returned None. Their MDTraj
topologies supplied the selected rows. In `240f04946`, both readers
delegate atom labels, group labels, memberships and counts to the
existing MDTraj topology. PDB also supplies chain IDs and positions,
provider bond positions and pairs, and counts. These are the provider's
edges. Their availability does not establish deposited bond evidence.

The [PDB control](../../tests/form/mdtraj_PDBTrajectoryFile/test_axes.py)
checks repeated atoms and structures together, a nonadjacent bond,
inventory snapshot independence and refusal of a topology with the
wrong width. The [GRO control](../../tests/form/file_gro/test_provider_selection_contract.py)
checks two groups, repeated membership, empty selections, the intact
cursor and refusal of edits. The GRO native conversion still supplies
the structural domain. Inventory access uses the resident topology
without changing that conversion.

The underlying conversion tests reopen the original PDB atom map and
the GRO selection, omissions and failure evidence. The getters and
inventory cursors only deliver stored rows. Recheck this boundary if
the provider starts reconstructing the graph or changing the reference
inventory. The 20 additional declarations have limited hierarchy.
The [consolidated counts](../conversion_execution.md#comparing-conversion-and-access-coverage)
describe coverage by field, including unsupported parent levels.

The final pytest-receptor run passed 441 tests and skipped four PyTraj
cases. It covered the linked reader controls, GRO bridge, coordinate
indices, MDTraj inventories and stream readers, HDF5 iteration,
inventory without a graph, form recognition, the MDTraj references
and both structural getter doctests. The audit passed all 99 forms
with zero unreachable declarations.

## Selected reader conversions on 2 January 2027

For rhodopsin, the selection [150, 0, 5, 366, 5, 4, 1000] retains six
distinct atoms in four groups. The PDB reader agrees with its MDTraj
topology and native MolSys for atom and group labels and chain IDs.
The GRO reader supplies the same atom and group labels as its provider
topology. Its native MolSys route carries seven coordinate occurrences
and no inventory. In `bdbedbd83` the reader also exports a separate
`mdtraj.Topology` using the existing provider extractor.

The [GRO test](../../tests/form/file_gro/test_provider_selection_contract.py)
checks the public and direct routes on literal records. It selects
[2, 0, 2], checks serials 17 and 45 in source order, and verifies the
induced graph, empty selection, independent ownership and caller cursor.
The [PDB test](../../tests/form/mdtraj_PDBTrajectoryFile/test_axes.py)
checks the same correspondence against a nonadjacent bond. The GRO
receipt records two source bonds and one retained bond. The test
reopens the nested operation, exercises output suppression and verifies
a failed conversion after a topology width mismatch.

The 155 focused tests passed with pytest-receptor, including the direct
GRO edges, the new doctest and the conversion audits. The static
inventory assigns 589 of 607 directions. Recheck the source map and
the graph if the provider changes. The existence of a native path
through MolSys does not guarantee retention of the GRO inventory.

## MDTraj reader projections on 2 January 2027

In `9d591881b`, a three-atom water GRO reader supplied serials 17, 3
and 45 and two provider bonds. Its MolSys conversion returned only
structures. Strict mode admitted the conversion with an equivalent
chemical-state report. The companion topology first raised an internal
error. The opposite order succeeded.

In `a69f57fc9` the [GRO regression](../../tests/form/file_gro/test_provider_selection_contract.py)
checks both orders and the reader alone. For [2, 0, 2], MolSys retains
[0, 2] with serials 17 and 45 and one bond. Structures retains all
three occurrences. The selected structure order [1, 0, 1] survives.
The reader graph has unknown bond evidence and partial connectivity.
A separate companion supplies its own topology. Before selection, the
pair checks the ordered labels, element, group membership and serial
numbers, including positions outside the selection. The reader cursor
stays in place.

The [PDB test](../../tests/form/mdtraj_PDBTrajectoryFile/test_axes.py)
checks the nonadjacent pair and the empty selection. The [HDF5 test](../../tests/form/mdtraj_HDF5TrajectoryFile/test_selected_fields.py)
checks a path and an open handle with and without an embedded topology.
Strict refusal precedes the coordinate read. Inventory targets report
the omitted structural fields. The report remains scoped. Recorda
retains the original atom map, provider graph, preflight findings and
rejection fields. The earlier GRO topology tests cover nested capture
and output filtering. Recheck the owner boundary after changes to the
provider graph, the projections or the retained axes.

On rhodopsin the full conversion matched six label fields and all
coordinates against the reader. The output retained 5,547 atoms,
349 groups and 5,480 provider bonds. The repeated selection
[150, 0, 5, 366, 5, 4, 1000] yielded six atoms, four groups and two
bonds. The focused pytest-receptor runs passed 320 reader, composition
and conversion cases and 55 reference, trajectory and audit cases.
The 99 adapters passed delivery validation. This is source evidence
on Linux and Python 3.14. The complete suite remains for qualification.

## Native bridges for MDTraj readers

In `679097cff` the native export keeps missing serials and chain IDs
as None, including through a MolSys intermediate. The literal label
"None" remains a string. Previously a missing chain became the label
"<NA>" and an absent serial became a pandas sentinel.

The [three comparisons](../../tests/conversion_truth/test_resident_mdtraj_labels.py)
use the literal water GRO, rhodopsin PDB and pentalanine HDF5. The
direct and native routes agree on the selected atom and group labels,
chain IDs, retained endpoints, orders and types. The [null control](../../tests/form/mdtraj_Topology/test_nullable_ids.py)
also checks repeated selections and literal names. The native route
exports string labels for numeric serials and group IDs. The direct
route can retain integers. This distinction and other provider-specific
fields preclude treating the two routes as interchangeable in general.
The existing conversion record owns the selection. Repeat these checks
when export label rules, provider graphs or retained atom axes change.

## Selected MDTraj provider fields

The [resident controls](../../tests/conversion_truth/test_resident_mdtraj_labels.py)
compare provider copies with native projections. A retained nonblank
segment ID has no native destination. A typed Double bond with no
integer order loses its label on a round trip through MolSys. The
preflight reports both losses and strict conversion stops before writing
a destination. A matching order, aromaticity or the explicit amide
convention can preserve the corresponding label.

For native Topology, the report now checks charges only on retained
atoms and bonds only when both endpoints survive. The [GRO controls](../../tests/form/file_gro/test_provider_selection_contract.py)
check both companion orders. The H5MSM test protects a pre-existing
file and the Recorda test reopens a failed request. The focused
pytest-receptor run passed 174 checks including the convert doctest,
with one legacy H5MSM warning. This is a partial audit of provider
semantics. Repeat it when the inventory or native bond schema changes.

## MDTraj to OpenMM pose and inventory

The [projection controls](../../tests/conversion_truth/test_resident_mdtraj_labels.py)
compare the selected positions, cell, formal charges, serials and bond
types with the MDTraj source. Direct OpenMM transfer preserves Double
without an integer order. A native intermediate loses that label.
Keep the provider route. A bare MDTraj topology now requires explicit
coordinates for Modeller and passes through OpenMM Topology before
gathering the selected atoms. An empty pose selection is rejected.

For a trajectory, Topology omits coordinates, time and any cell.
Modeller retains only the first requested structure and its cell.
With [2, 0, 2], it reads structure 2 once and reports two omitted
occurrences. Both targets report selected nonblank segment IDs.
Recorda reopens the effective inventory and pose and the strict
rejection. The focused pytest-receptor run passed 456 tests, with
four dummy PDB cell warnings and one legacy H5MSM warning. The
[resident example](../../docs/content/user/cookbook/delivering_coordinates.md)
also ran successfully.

The access audit covered MDTraj Topology and Trajectory and OpenMM
Topology and Modeller. All 235 declared reads have a delivery route.
The eight unadvertised field entries return absence or raise a
form-specific error. These include unavailable chain names, trajectory
structure labels, Modeller time and structural fields on MDTraj
Topology. The focused run covered serial, time, coordinate and cell
edits, inventory iteration, structure blocks and unavailable axes.
Retain the current declarations. Recheck the selected poses and
provider labels after changes to either provider or the bridge.

## MDTraj and ParmEd inventory and cell parameters

The [bridge controls](../../tests/form/parmed_Structure/test_bridge_contract.py)
compare both provider inventories and a trajectory with structures
[2, 0, 2]. The segment IDs survive both directions. An orthogonal cell
previously failed on return because conversion through rounded angles
changed its orientation. Direct transfer of the stored lengths and
angles preserves the orthogonal and oblique cells. Scaling positions
in float64 preserves the source float32 coordinates on return.
The comparison ran with both nm and angstrom display units.

The report identifies omitted time and generated labels. It rejects
an unknown numeric order on a retained bond. Excluding one endpoint
removes that requirement. Recorda reopens the successful projection,
the strict time rejection and the unknown-order rejection. The
[Trp-Cage example](../../docs/content/user/cookbook/form_teleportation.ipynb)
uses the 20 Cα atoms because the source lacks orders on all 310 bonds.

The access audit found 69 declarations with routes, including 58
through conversion. The direct structure label getter only returns
positions. ParmEd does not supply independent structure IDs or times.
The [iteration checks](../../tests/form/parmed_Structure/test_inventory_iteration.py)
cover repeated positions, shared cells, a stale coordinate cache and
refusal of unsupported edits. Repeat the comparison if the providers
change their cell storage, bond model or inventory axes.

## MDAnalysis chain and element projections

The [label controls](../../tests/form/MDAnalysis_Universe/test_copy_and_subset_metadata.py)
use one segment S1 and two chains A and B with explicit elements and no
atom type table. Compare against the provider's atoms on the retained
parent axis. Native chain names hold segment labels. MDTraj stores the
label on each group. Retain separate chain occurrences across segments.
The AtomGroup adapter delegates to the Universe route after resolving
local positions. Both native inventory targets coalesce repeated parent
atoms. Local queries and iterators retain repetitions.

An insertion code and a distinct residue number each produce a report
issue when their group is selected. A separate atom type that differs
from a supplied element is also reported. A retained group spanning
multiple chains cannot enter MDTraj. The source comparison checks that
selecting just one of these chains permits construction. Recorda retains
the parent map separately from the label policy and the count of
transferred segment labels.

The targeted run covered all four MDAnalysis form families, the
resident graph, registry checks, piped access and Recorda. It passed
369 cases with one missing PyTraj provider and eleven warnings.
The graph plan assigns 590 of 608 directions. Repeat the source comparison
when changing the atom or group axes, label policy or source provider.
