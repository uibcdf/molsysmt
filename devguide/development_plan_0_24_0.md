# MolSysMT 0.24.0 development plan

On 2 December 2026 the maintainer selected **MolSysMT 0.24.0** as the next
development milestone. The aim is for a scientist to combine topology and
trajectory files, edit a molecular system, and recover the same atoms, states
and measurements after saving and reopening it. The second aim is to extend
what can be measured or modelled with a known accuracy and resource cost.
The Studio add-on and the coordinated 1.0 review are deferred.

## Source tag validation decision for 0.25.0

On 21 December 2026 Diego approved publishing only the Forgejo source tag
for MolSysMT 0.25.0, with qualification on Linux x86-64 and Python 3.14.
The scoped exception applies to this tag. Run the fast release checks,
Ruff, all registered scientific evidence with zero skips and the complete
default pytest suite on the exact committed candidate. Keep the compiled
Rust input and the source and provider identities with the JUnit,
pytest-receptor and scientific evidence receipts. The tag carries the
scope in its annotation.

The package builds, package publication and other platform lanes are
outside this source-tag checkpoint. Keep the full release review
and installed MolSysViewer receiving under their existing trackers.
[Published 0.24.0 precedent](#source-tag-validation-decision-on-3-december) ·
[Release gate](release_gate.md) ·
[CI recovery](https://git.uibcdf.org/MolI/MolI-git/issues/9).

## Preflight for the next source tag

The 21 December 2026 preflight started from Forgejo `0c37de757`, 297
commits after the published `0.24.0` tag. Consider `0.25.0` for the
changes to native GROMACS I/O, parameterized molecular mechanics and
H5MSM persistence. The preflight preceded the
[maintainer's decision for 0.25.0](#source-tag-validation-decision-for-0250).
The [previous source-tag exception](#source-tag-validation-decision-on-3-december)
applied to `0.24.0`.

- The first fast preflight found a rounding call in the compressed XTC
  writer. The corrected Rust quantizer compares the fraction directly
  and preserves rounding half away from zero. All four Rust XTC tests
  passed, including both signed limits and adjacent representable values.
  Public exports of rhodopsin, 187L and the tie control agreed byte for
  byte before and after the change. The Linux/Python 3.14 focused run
  passed 161 tests with pytest-receptor, including the native trajectory,
  GROMACS and mechanical parameter checks. All 15 fast release checks
  passed on this development preflight.
- The Forgejo review found 101 open issues and two open PRs, the
  [MolSysViewer startup optimization #765](https://git.uibcdf.org/MolI/molsysmt/pulls/765)
  and the [installed Jupyter qualification draft #696](https://git.uibcdf.org/MolI/molsysmt/pulls/696).
  Keep both outside the proposed source cut unless the maintainer changes
  the scope. Include the current charge-assignment controls in the
  candidate checks and continue the historical archive audit under
  [#764](https://git.uibcdf.org/MolI/molsysmt/issues/764).
- The native GROMACS formats and the optional engine have separate
  receiving controls. The complete patched GROMACS installation for
  same-file H5MSM restart remains on
  [#766](https://git.uibcdf.org/MolI/molsysmt/issues/766) and belongs to the
  [integration build](https://git.uibcdf.org/MolI/gromacs-integration/src/commit/bacef9ebbbe81288de51659388b07502d883a623/qualification/ixtlilton-checkpoint-build.md).
  Keep that installation outside the proposed MolSysMT source-tag gate.

Prepare the candidate metadata and run the applicable
fast checks, the registered scientific evidence and the full required suite
with pytest-receptor on the exact candidate. Record its source revision,
Python and native build identities and retain the execution artifacts.

The first 0.25.0 suite attempt ran 23,021 of 38,560 selected cases at
`4854d9297`. It exposed filesystem-dependent string detection, gaps in the
conversion census, and stale tutorial and test assumptions. The attempt
also reached Ixtlilton's 128-task limit when concurrent OpenMM Reference
contexts started host-sized thread pools. Keep the partial receipt with
the candidate's evidence. The repeat uses one xdist group for cases that
request Reference while retaining the default test selection, the
explicitly requested engine, and the four-CPU quota. Qualify the corrected
commit from the beginning before publishing the source tag.

## After the 0.25.0 source tag

For current priorities follow the [1.0 execution ledger](release_1_0_status.md#resume-from-here).
The earlier resume sections below record the plans at their respective dates.

The Forgejo source tag points to `a1643f633`. The Linux/Python 3.14
qualification passed 38,488 tests with 80 skips and all 121 registered
scientific checks. The subsequent [Rust editable check](rust_kernel_optimization_guide.md#0-the-rule-that-produced-everything-below)
qualified the optimized development binary under [#767](https://git.uibcdf.org/MolI/molsysmt/issues/767).
The [complete GROMACS restart build](#gromacs-trajectory-qualification-checkpoint)
is a separate integration qualification under [#766](https://git.uibcdf.org/MolI/molsysmt/issues/766).

## Resume on 20 December 2026

Start on Forgejo `MolI/molsysmt` `main` from the tested product revision
[`98b630ca5`](https://git.uibcdf.org/MolI/molsysmt/src/commit/98b630ca51c6fe4f6d122dfbb13c3d9a99962250).
The published tag is `0.24.0`. The 1.0 platform and package qualification
remain deferred under [Forgejo #49](https://git.uibcdf.org/MolI/molsysmt/issues/49).
See [native partition energies](#counting-particle-pairs-in-native-partitions)
for the implementation, the H5MSM and Recorda contracts and the 19 December
regression. The [solvated check below](#comparing-nonbonded-queries-in-a-solvated-model)
gives a reference case for assessing consolidation on an assigned
molecular potential. The [three-size sweep](#comparing-three-solvent-sizes)
extends that check on the same implementation.

1. **Native mechanics [#762](https://git.uibcdf.org/MolI/molsysmt/issues/762).**
   Compare the shared pair calculation on explicit `NoCutoff` models.
   Keep the selection and result contracts explicit. The energy query
   accepts internal sums, empty sets and repeated or overlapping partitions
   within one axis. The partition report counts disjoint crossed pairs
   and publishes exceptions and coverage. For a live Context, the effective
   box, parameters and electrostatics belong to its engine adapter. A
   consolidation needs simpler code, scientific parity and bounded Recorda
   evidence for each supported entry point. The [three-size check](#comparing-three-solvent-sizes)
   supports the [shared private sum and opt-in native energy query](#using-the-shared-pair-sum-for-energy)
   in the explicit `NoCutoff` domain. The [overlap replay](#grouping-particles-in-overlapping-selections)
   checks shared membership, a bounded fallback and the effective strategy
   in Recorda. The [GROMACS CPU controls](#evaluating-gromacs-as-a-second-engine)
   compare the first matched potential in mixed and double precision and
   verify periodic images, an unshifted cutoff and neutral PME in double
   precision. The mapped pentalanine control checks an existing topology
   export with exclusions and scaled 1–4 pairs. Its [prepared-input replay](#executing-a-prepared-gromacs-model)
   isolates execution from topology export. The first native TOP writer
   qualifies a single connected molecule and feeds the same GROMACS compiler.
   The [21 December trajectory checkpoint](#gromacs-trajectory-qualification-checkpoint)
   gives the current GROMACS I/O work order and the 187L producer evidence.
2. **Consumer replay and data integrity.** BindingMT received the
   [#759 control](#bounded-solvent-relaxation) on 26 December.
   The [historical charge audit](#auditing-historical-charge-assignments)
   identifies the source-level regression and checks the mapped 2PK4
   receptor and the [BindingMT 0.4.0 panel](#verifying-the-bindingmt-panel-carriers).
   The [saved-set replay](#bounding-the-saved-parameter-set-exposure)
   checks the affected write routes. The [legacy recovery replay](#recovering-charges-from-trusted-legacy-archives)
   verifies preservation of the original values and coordinates across
   a change of reader. Use original assignments, units, states and maps
   when reviewing newly located outputs under
   [#764](https://git.uibcdf.org/MolI/molsysmt/issues/764).
3. **Getters and conversions.** Use the [form inventory](#getter-and-attribute-review-by-form)
   to choose the next native-route comparisons. Check atom identity, chemical
   state, units and missing fields at the destination. The
   [adapter regression](#checking-the-adapter-contracts) provides a local
   baseline. The [GROMACS topology comparison](forms_and_conversions.md#checking-gromacs-topology-routes)
   qualifies three direct routes and compares their native alternatives.
   Track the [loop and suite consumer handoffs](#work-to-resume) separately.

### Checking the working revision

Use `MolI_dev@3.14` or an equivalent development environment with OpenMM,
OpenFF Toolkit, OpenFF Units, OpenFF Interchange, Recorda, the local Rust
extension and pytest-receptor. Start at the checkout root and verify that
`molsysmt` and `molsysmt._rust` import from it. Use one CPU thread per
library and a disposable run directory as described in the
[resource guide](local_resource_lifecycle.md). Run these nodes before
changing nonbonded query dispatch, partition axes or site geometry.

```bash
export OPENMM_DEFAULT_PLATFORM=CPU OPENMM_CPU_THREADS=1 CUDA_VISIBLE_DEVICES=""
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 RAYON_NUM_THREADS=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -B -m pytest -p pytest_receptor.plugin -p no:cacheprovider --receptor=llm --tb=short -rs \
    tests/molecular_mechanics/test_native_partition_energies.py \
    tests/molecular_mechanics/test_non_bonded_partition_energies.py \
    tests/molecular_mechanics/test_virtual_site_evaluation.py \
    tests/native/test_particle_geometry.py \
    tests/third_party/openff/test_water_sites.py::test_native_molecule_selections_and_live_particle_selections \
    tests/third_party/openff/test_solvated_methanol.py::test_native_queries_on_interleaved_solute_and_water \
    molsysmt/molecular_mechanics/get_non_bonded_partition_energies.py \
    molsysmt/molecular_mechanics/get_non_bonded_pair_parameters.py
```

The 20 December working-tree check passed 108 tests on Linux x86-64
with Python 3.14.10. Its 36 warnings reported unused working force-field
assignments. The [independent historical replay](#first-check-from-an-independent-checkout)
also passed 247 tests and inspected 1,926 module origins. Its pinned sources
precede the native partition-energy implementation. Use the working-tree
check above for new changes.

### Comparing nonbonded queries in a solvated model

The [replay](../devtools/scripts/replay_native_nonbonded_20261220.py)
builds Ace–Ala–Nme with AMBER14 and adds TIP4P-Ew sites to a water cluster.
It uses one geometry, no cutoff and no periodic interaction. It writes
the verified mapped table as a saved set in H5MSM and reopens it in each
worker. ACE lies on the opposite axis from Ala and NME to retain crossed
exclusions and modifications. The independent sum reads the original
OpenMM force, gets its site positions from Reference and sums direct
Coulomb and 12–6 terms with `math.fsum`. It compares every energy cell
and uses the force's exceptions to verify native coverage.

Run with the CPU and temporary-directory settings above.

```bash
python -B -m devtools.scripts.replay_native_nonbonded_20261220
```

The workers run sequentially in fresh Linux processes. Each checks
the result, warms the timed call and records the median of three raw
repetitions. Timings cover public queries on the loaded MolSys.
`VmHWM` includes imports, H5MSM loading and the worker's calculations.
The script removes the H5MSM file and oracle data after use.

**Observation on 20 December at `3546689be`.** Ixtlilton, Intel Xeon
E5-2630 v4, Linux x86-64, Python 3.14.10, NumPy 2.5.5 and OpenMM 8.6.1.
There were 231 waters, 715 atoms, 946 particles and 223,608 crossed
particle pairs including five exclusions and ten modified pairs.
Both queries met the partition report's numerical tolerance.

| Partitions per axis | Direct median (s) | Reference masks median (s) | Direct max error (kJ/mol) | Reference masks max error (kJ/mol) |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 0.084 | 0.124 | 9.00e−9 | 4.91e−11 |
| 4 | 0.091 | 0.404 | 3.23e−11 | 4.23e−12 |
| 8 | 0.083 | 1.135 | 9.95e−12 | 1.63e−12 |

Peak process RSS was 173 MiB for the direct query worker and
245 MiB for the worker using OpenMM Reference. Solvation reported loss
of the peptide's working atom types. The calculation used the verified
table from the freshly assigned AMBER14/TIP4P-Ew potential. The pilot
covers one finite solvent cluster. It sets the scale for the next
experiment on model size and API consolidation.

#### Comparing three solvent sizes

The same model recipe ran at clearances of 0.65, 1.00 and 1.30 nm.
Each cluster used solvation seed 17 and preserved the three peptide
groups. The [receipt](../devtools/data/native_nonbonded_solvent_sweep_20261220.json)
records the source revision, replay script digest, raw times and errors. Each worker
reopened the saved H5MSM set. The chemical-state binding matched in all
native reports. The independent sum checked Coulomb, Lennard-Jones and
total energy per cell, as well as the excluded, modified and evaluated
counts. The OpenMM Reference masks supplied a separate total-energy
comparison. Every comparison met the report tolerance.

Run on Linux with the thread and temporary-directory settings above.
The recorded run used one logical CPU, sequential workers and no GPU.

```bash
python -B -m devtools.scripts.replay_native_nonbonded_20261220 --sweep
```

| Waters | Crossed particle pairs | Direct median at 1 / 4 / 8 partitions per axis (s) | Reference masks median at 1 / 4 / 8 partitions per axis (s) |
| ---: | ---: | ---: | ---: |
| 102 | 46,144 | 0.034 / 0.036 / 0.035 | 0.047 / 0.108 / 0.260 |
| 231 | 223,608 | 0.082 / 0.079 / 0.079 | 0.112 / 0.394 / 1.131 |
| 537 | 1,177,104 | 0.325 / 0.320 / 0.303 | 0.341 / 1.805 / 5.325 |

For eight partitions per axis the masks took 7.4 to 17.6 times as long
in these cases. The direct calculation visits the same crossed particles
as the partition count increases. The masks evaluate each row and column
and each nonempty union. At one partition the timing gap is much smaller.
The largest absolute total-energy error across the sweep was
9.01 × 10⁻⁹ kJ/mol for the direct route and 1.51 × 10⁻¹⁰ kJ/mol for the
masks. Peak worker RSS ranged from 163 to 172 MiB for the direct route
and 222 to 227 MiB for the masks, including imports and H5MSM readback.
These are finite-cluster observations on OpenMM Reference. They give
no timing for periodic methods or accelerator backends.

**Design boundary.** Keep the partition report and the energy query as
separate public contracts. Their explicit native paths already share model
binding, chemical-state and particle-selection checks. The candidate for
further sharing is the direct sum for two disjoint particle sets with a
complete native `NoCutoff` potential. The two public routes still need
their own results and provenance. In particular, the energy query supports
internal sums, zeros for empty sets, and repeated or overlapping sets
within one axis. The partition report requires unique, nonempty crossed
partitions and returns coverage and exception endpoints. OpenMM Contexts
retain engine evaluation of their live box, offsets and method.

**Regression.** The focused Linux/Python 3.14.10 check passed 163 tests
with pytest-receptor. It used the [working-tree check](#checking-the-working-revision)
without the two Interchange nodes and added the
[`get_non_bonded_potential_energy` tests](../tests/molecular_mechanics/get_non_bonded_potential_energy),
[mechanics Recorda tests](../tests/molecular_mechanics/test_query_recorda.py)
and the energy query docstring. The 36 warnings reported unused working
force-field assignments. The Interchange package was absent from this
environment.

#### Using the shared pair sum for energy

The experimental `engine="MolSysMT"` option of
`get_non_bonded_potential_energy` uses the [same direct pair terms and
tile accumulator](../molsysmt/molecular_mechanics/_non_bonded_sum.py)
as the partition report. Choose an explicit native particle table or
a validated saved set, one structure, `non_bonded_method="no cutoff"`
and CPU. The default OpenMM route still evaluates with OpenMM. Live
contexts keep their current coordinates, box, global parameters and
force offsets in that route.

For an internal energy the native calculation visits the upper triangle
and applies each exception once. For two axes it evaluates unique sets and
restores repeated rows and columns in the result. Disjoint sets share one
tiled pass. Overlapping sets can share a pass through the
[membership groups](#grouping-particles-in-overlapping-selections).
Empty sets give exact zero. Cross-axis
overlap and split virtual site parents raise the original selection
diagnostics. An undefined site or a singular evaluated pair raises a
structural diagnostic on the native route. Excluded pairs contribute
zero at any distance.

The [controls](../tests/molecular_mechanics/test_native_partition_energies.py)
compare analytic internal and crossed energies through forced tile boundaries.
They check a nonidentity map, chained virtual sites, both kinds of
exceptions, OpenMM Reference parity, the saved nonreference state and
Recorda with output capture enabled and disabled. The journal identifies
the effective evaluator and the evaluated pose on the original atom and
particle axes. The [water example](../docs/content/user/cookbook/delivering_coordinates.md#measuring-the-interaction-between-waters)
compares the two routes with the same saved potential.

Use the earlier replay to include the direct energy query in the
231-water comparison.

```bash
python -B -m devtools.scripts.replay_native_nonbonded_20261220 --with-native-energy
```

On Linux/Python 3.14.10, using one CPU, the new native query took
0.065, 0.068 and 0.068 s at one, four and eight partitions per axis.
The same OpenMM Reference masks took 0.100, 0.364 and 1.030 s.
The native query and direct report each agreed with the independent
sum to within 9.01 × 10⁻⁹ kJ/mol on all cells. These timings concern a
single pose with disjoint sets. The 198-test regression with pytest-receptor
covered the new path, existing OpenMM and prepared reports, platform
selection, Recorda and public doctests. The cookbook example executed.
Six prepared-model calls matched the reports and Recorda outputs from
`43622cec1` exactly across NoCutoff, CutoffNonPeriodic and PME, with
and without per-cell coverage.
The 36 warnings concerned unused working assignments. OpenFF Interchange
controls require the optional provider and remain outside this run.

#### Grouping particles in overlapping selections

After expanding virtual sites and identifying repeated sets, group
particles on each axis by the selections they belong to. The groups
are disjoint. The usual tiled kernel evaluates each crossed particle
pair once across those groups. Sum the intermediate Coulomb and
Lennard-Jones matrices separately into the requested cells and then
combine the terms. Reduce first along the axis with the smaller
intermediate matrix. Expand repeated sets back to the original shape
and retain the original atom and particle axes in Recorda.

Use separate sums for distinct set pairs when grouping would exceed
the larger of 65,536 cells or the requested matrix size, or when
estimated pair visits plus reduction additions would fail to reduce
the work. Retry by set pair if regrouping produces a nonfinite
intermediate. Singular evaluated pairs still raise the native error.
Recorda publishes the strategy under `non_bonded_sum`. Prepared and live
OpenMM evaluations keep their existing paths.

**Paired evidence.** Both workers reopened the same 231-water H5MSM on
one logical CPU. The baseline loaded the evaluator from `356c47d20`.
The grouped worker used the updated evaluator. A mild overlap adds one
water group to the first selection on both axes. A sliding window
contains half of the base sets on its axis. Both routes passed every
cell against the independent pair sum. The grouped worker recorded
`membership_groups` in all four cases. See the
[receipt with fingerprints and raw timings](../devtools/data/native_nonbonded_overlap_20261220.json).

| Selections per axis and pattern | Requested pair occurrences | Separate sums (s) | Grouped sum (s) |
| --- | ---: | ---: | ---: |
| 8, one shared group | 227,408 | 0.090 | 0.069 |
| 4, sliding | 894,432 | 0.226 | 0.071 |
| 8, sliding | 3,577,728 | 0.829 | 0.075 |
| 12, sliding | 8,049,888 | 1.820 | 0.075 |

All four requests contain the same 223,608 distinct crossed pairs,
including excluded pairs. Grouped total errors stayed below
6.27 × 10⁻¹¹ kJ/mol. Peak worker RSS was 167 MiB before and 169 MiB
after, including imports and H5MSM readback. These medians measure the
public native energy query with one finite model. The results apply to
these overlap patterns and include the cost of constructing memberships
and reducing the group matrices.

```bash
python -B -m devtools.scripts.replay_native_nonbonded_20261220 --overlap
```

Set the CPU and disposable-directory variables above. To repeat the
paired comparison with the same generated file, export the previous
`_native_non_bonded_energy.py` from `356c47d20` into scratch and load it
as that private module in the baseline worker before calling the same
replay timing function.

The [regressions](../tests/molecular_mechanics/test_native_partition_energies.py)
check the grouped path against an analytical interaction with chained
sites, a modified pair and an excluded coincident pair. They verify both
axis orders, original Recorda axes, repeated and empty selections, a
singular evaluated pair, cancellation across tiles and the memory guard.
The focused Linux/Python 3.14.10 regression passed 200 tests with
pytest-receptor. It included the OpenMM energy and partition contracts,
platform selection, Recorda and public doctests. All 36 warnings
concerned unused working assignments. The optional Interchange controls
remain outside this run.

### Auditing historical charge assignments

The [read-only replay](../devtools/scripts/replay_historical_charge_audit_20261220.py)
and [receipt](../devtools/data/historical_charge_audit_764_20261220.json)
cover the first pass on [#764](https://git.uibcdf.org/MolI/molsysmt/issues/764).
The constructor and direct property test pass a quantity representing
+1 and −1 elementary charge expressed in coulombs. The exact
`MolecularMechanics` modules at the 0.20.0, 0.21.0, 0.22.4, 0.23.0
and 0.24.0 tags lose the unit and retain magnitudes near ±1.60218 × 10⁻¹⁹.
Both totals still sum to zero. The property and constructor keep the
quantity at 0.19.0 and at the parent of `8eb1ec4ce`. Both lose it
at the `atoms_ff` refactor in `8eb1ec4ce`. Both store correctly normalized
values again at `32407d967`. These tagged-source checks used one
current dependency environment. Installed historical packages and
other charge write paths are outside this comparison.

The archived BindingMT 2PK4 mapped T1 control contains two working
assignments. The replay verifies the three retained H5MSM and PDBQT
artifacts against the owner's manifest. It removes the stored charges
from a detached copy of the full-H graph and computes Gasteiger charges
with RDKit. All 1,218 values match exactly. The calculation uses the
archived graph and state 0. The graph digest also matches through the
public assignment operation. RDKit 2026.09.2 reproduced the archived
RDKit 2025.09.6 values. The graph projection reopens in Recorda.

The reduced H5MSM binds its 799 atoms to the same source. Recomputing the
transfer of 419 nonpolar hydrogen charges to their mapped carbon parents
reproduces every stored charge exactly. The PDBQT values and atom positions
match on that axis to the format's rounding tolerances. The maximum
charge difference is 0.000498148 e. Both H5MSM files have zero saved
parameter sets. The audit qualifies those two working assignments and
their archived export.

Run the command from the repository root with RDKit and Recorda available
and the [BindingMT inputs](shared_development_data.md#inputs-owned-by-other-components)
mounted at the shared site root. Use `--versions-only` for the source
checks alone.

```bash
python -B -m devtools.scripts.replay_historical_charge_audit_20261220
```

The same checkout passed 109 tests with pytest-receptor for fixed-solute
minimization, periodic verification, charge normalization and saved
bindings. The 59 warnings came from the AMBER reader's OBC2 diagnostic.
The [#759 provider control](#bounded-solvent-relaxation) remains distinct
from the BindingMT reception and from this audit.

#### Verifying the BindingMT panel carriers

The 24 H5MSM carriers from BindingMT 0.4.0 contain working charges
without embedded assignment reports or saved parameter sets. The
original expanded graphs and preparation reports were preserved with
the [BindingMT panel registration](https://git.uibcdf.org/MolI/bindingmt/issues/8).
The [read-only replay](../devtools/scripts/replay_bindingmt_panel_charge_audit_20261220.py)
checks the [shared inputs](shared_development_data.md#inputs-owned-by-other-components)
against both owner manifests and their original per-artifact digests.

For 1HSG and 1STP, the replay recomputes the full Gasteiger vectors
with RDKit 2026.09.2. It checks the archived vectors by digest and
recomputes every projected charge using the removed hydrogens and
their validated parent atoms. The six prepared receptor and ligand
vectors match exactly. The archived PDBQT writer maps are checked
in both directions. Their largest absolute rounding difference is
0.000499717 elementary charge, within the 0.0005 bound for the
format. The exact PDBQT bytes also match the backend inputs embedded
in each archived result.

The replay verifies the embedded H5BDM assets against the original
result and the independently retained carrier. It checks the original
atom and state bindings and the receptor and partner coordinates in
all 91 saved poses. All 76,512 working charges across the 24 carriers
match their original values exactly in elementary-charge units. The
[receipt](../devtools/data/bindingmt_panel_charge_audit_764_20261220.json)
records each row, carrier and working vector. Saved alternatives, other
direct-write workflows and recomputation of derived scores remain outside
the scope of this comparison. The 64 focused charge and saved-set
regressions passed with pytest-receptor on Linux/Python 3.14.10.

Run from the repository root with RDKit, Recorda and BindingMT available
and the same shared inputs. Use `--row 0` to check one carrier after
replaying the input preparations.

```bash
python -B -m devtools.scripts.replay_bindingmt_panel_charge_audit_20261220
```

#### Auditing charges embedded in the original 181L studies

The earlier census counted registered standalone H5MSM files. The
[181L replay](../devtools/scripts/replay_181l_archive_charge_audit_20261222.py)
extends it to the original paired and comparison H5BDM archives registered by
BindingMT. It verifies the two owner manifests, the frozen ensemble ZIP, all
four receptor inputs and the two original H5BDM files.

One independent RDKit calculation for each original receptor graph reproduced
10,412 full-atom charges by digest. The replay verified the declared atom maps
and reproduced 3,952 hydrogen-to-parent transfers to the 6,460 retained
receptor positions. The four conversion calls reopened in Recorda. For each
ligand, the reference is the archived full-precision prepared charge vector
and the captured input submitted to the docking backend.

The six embedded H5MSM carriers contained 9,730 working partial charges in
elementary charge and zero saved parameter sets. Every charge matched its
archived preparation vector on the mapped atom axis. Atom names, IDs and the
receptor coordinates agreed, and the BindingMT reader verified the 12 mapped
pose bindings. Captured PDBQT values matched the ordered vectors within the
format's rounding bound across the 28 comparison runs and both paired runs.
The largest discrepancy was 0.0004996874415043318 elementary charge.

The [machine-readable results](../devtools/data/bindingmt_181l_charge_audit_764_20261222.json)
record the checked archives, native inputs and charge-vector digests.
Use the original [BindingMT data](https://git.uibcdf.org/MolI/bindingmt/issues/103)
at the shared site root. The replay extracts only working copies and uses
no docking engine. It qualifies the stored working assignments in this
population. Archived derived scores and historical files without source
assignments stay outside this evidence.

```bash
python -B -m devtools.scripts.replay_181l_archive_charge_audit_20261222
```

#### Bounding the saved parameter set exposure

Saved mechanical parameter sets arrived on the development branch on
15 December in `02d55b6a7`, after the `0.24.0` source tag. The
charge-write fix arrived on 16 December in `32407d967`. The
[saved-set replay](../devtools/scripts/replay_saved_charge_audit_20261220.py)
uses the committed producers at both ends of that window and at the
fix, with the same pinned Rust binary and Python dependencies.
Each producer stores a three-atom neutral assignment expressed in
coulombs, saves it for state 0 and then saves a second set with the
reference values expressed in elementary charge. The replay permutes
the atoms to `[2, 0, 1]`, writes H5MSM and reopens it with both the
producer and the current reader.

| Producer revision | Constructor and direct charge property | `msm.set` and `set_parameters` |
| --- | --- | --- |
| `02d55b6a7`, first saved-set implementation | Per-atom charge unit lost | Reference values recovered |
| `32de0190f`, last revision before the fix | Per-atom charge unit lost | Reference values recovered |
| `32407d967`, charge-write fix | Reference values recovered | Reference values recovered |

The first saved set in each of the 12 comparisons returned `matched`
after reopening, including the four assignments with incorrect
magnitudes. The three reference
values in the permuted order are −0.25, +0.75 and −0.50 elementary
charge. The affected values are −4.00544 × 10⁻²⁰, +1.20163 × 10⁻¹⁹
and −8.01088 × 10⁻²⁰ when read in that unit. The total stays neutral
at floating-point precision. The other saved set and the working
column retain the reference charges. The save is visible after
reopening Recorda. The current reader preserves the original saved
values exactly, so successful readback confirms internal consistency
and the original map. Verifying the charge magnitude requires the
original unit-bearing assignment.

The archived survey opened the headers of 137 registered H5MSM
entries across the two BindingMT owner manifests above and the
MolSysMT shared-data manifests. The 27 mechanics layers all use
schema 1, which predates saved sets. The other 110 headers lack a
mechanics layer. This inventory found no saved-set candidates in
those files. It covers registered standalone H5MSM entries and does
not inspect other archives, private outputs or their derived scores.
Prioritize any artifacts located from the affected development window
and require the original per-atom assignment before proposing a
replacement. Preserve the received files.

The [receipt](../devtools/data/saved_charge_audit_764_20261220.json)
records the original values, axes, producer results and inventory
counts. The 68 focused native charge, saved-set and file round-trip
regressions passed using pytest-receptor on Linux/Python 3.14.10.
Run from the repository root with the [pinned mechanics inputs](#first-check-from-an-independent-checkout)
and the shared inventories available.

```bash
python -B -m devtools.scripts.replay_saved_charge_audit_20261220
```

#### Recovering charges from trusted legacy archives

The [legacy replay](../devtools/scripts/replay_legacy_charge_recovery_20261220.py)
uses the original `0.19.0` code to write and reopen a full MolSys pickle.
The control is bundled alanine dipeptide with three synthetic nonzero
charges among 22 atoms. The producing reader recovers the charge
quantity in coulombs. Both the `0.24.0` and current readers reject the
complete pickle because its Topology still owns chemistry. That guard
runs before the restoration can finish.

The original mechanics archive also exercises the charge restoration
in isolation on the compatible atom inventory read from H5MSM. On
`0.24.0` this path treats the original coulomb magnitudes as elementary
charges. The current reader converts those quantities to the expected
values. This control distinguishes topology rejection of a whole
archive from charge normalization when only the mechanical payload
uses the old representation.

The `0.19.0` H5MSM export preserves the structural inventory and
coordinates but writes no mechanics layer. Its original working
charges are absent after reading. A complete recovery in this control
used the following steps.

1. Open the trusted original with its producing version. Record the
   per-atom values, their unit and the original atom correspondence
   before exporting to a separate H5MSM file.
2. In the current environment, reopen the structural export and verify
   its atom correspondence against the original. Apply the preserved
   source values with their explicit unit through
   `molecular_mechanics.set_parameters(partial_charge=quantity)`.
3. Write a fresh H5MSM 1.0 file and reopen it. Compare each charge and the
   structural data. Keep the original files for future verification.

The recovery reproduced all 22 charges. Atom IDs and coordinates matched
the original at readback. Recorda recorded the applied assignment for
all 22 atoms. The new Topology diagnostic tells users to preserve
mechanics data that the legacy exporter omits. MolSysMT did not rescale
any archived charges in place. During the first replay, mixing the
unpickled Pint registry and the current registry in one process exposed
a dimensionality cache failure. The replay runs the historical checks
and recovery in fresh processes. [PyUnitWizard #94](https://git.uibcdf.org/MolI/pyunitwizard/issues/94)

The [receipt](../devtools/data/legacy_charge_recovery_764_20261220.json)
pins both source revisions and the original fixture. It qualifies the
synthetic case and leaves the review of other historical data under
[#764](https://git.uibcdf.org/MolI/molsysmt/issues/764). The 181
focused native, unit and legacy H5MSM migration regressions passed with
pytest-receptor on Linux/Python 3.14.10.

```bash
python -B -m devtools.scripts.replay_legacy_charge_recovery_20261220
```

### Checking the adapter contracts

At `98b630ca5` the selected OpenMM particle transfer, ParmEd import and
export, OpenFF Toolkit molecule and topology, and RDKit bridge tests
passed 245 distinct cases through pytest-receptor on Linux/Python 3.14.10.
The initial selection passed 226 tests and skipped 19 for lack of
`tleap` on PATH. Those 19 passed in a separate run with the local
AmberClassic executable at checkout `656e5c6f`. The runs used OpenMM
8.6.1, ParmEd 4.3.1 and OpenFF Toolkit 0.19.1. OpenFF Interchange was
absent. The six warnings in the initial selection and one in the
LEaP retry reported unused working assignments.

This is a local regression baseline for [#762](https://git.uibcdf.org/MolI/molsysmt/issues/762).
It checks selected conversions and numerical controls, including an
independent peptide oracle. BindingMT and Praxis still own independent
receiving for their supported workflows. Use their original source,
map and state when deciding whether a direct route can be replaced by
a native route.

## Resume on 19 December 2026

Continue on Forgejo `MolI/molsysmt` from `main` under
[#762](https://git.uibcdf.org/MolI/molsysmt/issues/762). Start with
[native partition energies](#counting-particle-pairs-in-native-partitions)
and the [18 December handoff](#resume-on-18-december-2026).
The published tag remains `0.24.0`. Keep 1.0 qualification deferred.

Extend the cancellation check to a solvated nonperiodic model.
Compare the direct pair sum with the masked energy query as the number
of partitions grows. Measure accuracy, time and peak memory. Use the
same ordered atoms and model. Determine where a shared sum would preserve the [existing query contracts](#ownership-of-the-sixteen-exports).
Keep live Context settings and selections explicit. Do not infer a
cutoff or a periodic decomposition from the particle table. See
[work to resume](#work-to-resume) for the remaining handoffs.

## Resume on 18 December 2026

Continue on Forgejo `MolI/molsysmt` from `main` under
[#762](https://git.uibcdf.org/MolI/molsysmt/issues/762). Start with
[mapped Interchange transfer](#mapping-an-interchange-potential),
[the numerical comparison](#comparing-openff-interchange-potentials)
and the [per-atom unit check](#checking-interchange-charge-units). The
[17 December handoff](#resume-on-17-december-2026) covers PSF, ParmEd
and the native transport. The published source tag remains `0.24.0`.

Continue from [nonbonded selections and virtual sites](#assigning-virtual-sites-to-nonbonded-selections)
and [explicit potential measurements](#evaluating-explicit-native-potentials).
For the [partition report](#nonbonded-queries), follow the numerical
probe of the blocked sum. Separate the source of evaluated positions
from summation. Decide how to expose native particle counts, exception
endpoints and atom selections without changing prepared reports.
Keep the live Context contract and the [consumer handoffs](#work-to-resume).
No change to automatic parameterization or optional storage is needed.

## Resume on 17 December 2026

Continue on Forgejo `MolI/molsysmt` from `main` after the
[16 December handoff](#resume-on-16-december-2026). Start with
[PSF assignments and metadata](#checking-psf-assignments-and-metadata),
[reopening ParmEd files](#reopening-parmed-files),
[ParmEd structural projections](#checking-parmed-structural-projections),
[intermediate conversion losses](#checking-intermediate-conversion-losses),
[the OpenFF route comparison](#comparing-openff-export-routes),
[OpenFF atom assignments](#reading-openff-atom-assignments),
[the ParmEd Structure export](#exporting-a-native-potential-to-parmed),
[the periodic AMBER source checks](#keeping-the-same-prmtop-during-solvation),
[testing native transfer to ParmEd](#testing-native-transfer-to-parmed),
[checking AMBER pair precision](#checking-amber-pair-precision) and
[work to resume](#work-to-resume) for
[#762](https://git.uibcdf.org/MolI/molsysmt/issues/762).
Keep the direct OpenFF routes where they preserve additional information.
The [Interchange comparison](#comparing-openff-interchange-potentials)
now covers the mapped molecule at two geometries.
Keep the explicit mapped potential for energy and force calculations.
Keep complete force-field parameter collections with Interchange and
AMBER type definitions with the original parameter source.
See also [the GROMACS feasibility assessment](#evaluating-gromacs-as-a-second-engine).
The published source tag remains `0.24.0`. No release is scheduled.

## Resume on 16 December 2026

For the latest local evidence and next adapter experiment, see
[explicit AMBER import through ParmEd](#importing-amber-particles-with-parmed),
[mapping AMBER particles to a chemical state](#mapping-amber-particles-to-a-chemical-state),
[peptide planes in construction and repair](#building-and-repairing-peptide-planes),
[the direct AMBER reader](#reading-amberparm-parameters-directly),
[the ParmEd comparison](#comparing-ff14sb-with-parmed),
[the amide placement correction](#placing-the-amide-nitrogen),
[the six original water atoms](#keeping-the-original-water-atoms),
[the water pair controls](#transferring-mapped-virtual-sites),
[the constrained model](#transferring-distance-constraints),
[the AceAlaNme potential transfer](#transferring-the-acealanme-potential),
[OpenMM trajectory output](#writing-openmm-trajectories),
[complementary mechanical inputs](#complementary-mechanical-inputs)
and [work to resume](#work-to-resume). Keep the [mechanics integrity review](#mechanics-integrity-and-next-checks)
and [earlier development regression](#repeating-the-mechanics-regression)
with their original revisions.

Continue on Forgejo `MolI/molsysmt` from `main`. The latest product
revision at this handoff is [`0e8f9ace7`](https://git.uibcdf.org/MolI/molsysmt/src/commit/0e8f9ace7c0ebeb54e82aa669a46dc28d0cbbfa7).
The isolated replay below remains pinned to `a3bbbc188`.
The published source tag `0.24.0` points to `600e76ad4`. The December 5
pause below describes an earlier baseline. No new release, package build
or full qualification is scheduled here.

### First check from an independent checkout

Run from the repository root on Linux x86-64 with the Python 3.14
development dependencies. Use the Ixtlilton `MolI_dev@3.14` interpreter
if available. Keep ordinary clones of `MolI/recorda`, `MolI/smonitor`,
`MolI/argdigest`, `MolI/depdigest`, `MolI/pyunitwizard`, `MolI/ackredit`
and `MolI/pytest-receptor` beside `molsysmt`. The [replay](../devtools/scripts/replay_mechanics_20261216.py)
pins all eight Git revisions. Fetch the corresponding history if a shallow
clone lacks an object. The only extra MolSysMT input is the
[verified Linux wheel](shared_development_data.md#available-inputs).
Use a private temporary directory and allow about 300 MiB for extraction.

```bash
python -IBS devtools/scripts/replay_mechanics_20261216.py
```

This command exports committed code to a temporary tree. It bypasses
editable installation hooks and checks imported module paths. It takes
only `_rust.abi3.so` from the older wheel after checking the wheel, the
binary and the matching Rust source tree. It runs pytest-receptor and
requires 247 passing tests with no skips. It needs no GPU or network.
It never installs the wheel or changes the active checkout. It always
tests the pinned revision, even after local edits.

**Observed on 16 December.** The replay passed 247/247 with 1,926 module
origins inspected, including Recorda and SMonitor from Git independently
of uncommitted changes in sibling clones. Repeating the command with
eight local clones created with `git clone --shared --no-checkout`
gave the same result using the exported Git objects and the shared
extension. All seven sibling revisions were available from Forgejo.
The interpreter supplied Python 3.14.10,
NumPy 2.5.5, pandas 3.1.1, h5py 3.16.0 and OpenMM 8.6.1. The broader
working-tree regression selection passed 1,911 tests with 19 warnings.
Fourteen guide examples ran successfully. This covers the selected
mechanics paths. A new environment solve, full test matrix, other
platforms and a run by a second account remain unverified.

To test **your edits**, use your own development environment. Start from
the [development specification](../devtools/conda-envs/development_env.yaml)
and [Rust toolchain](../rust-toolchain.toml). Include Recorda to exercise
journal assertions. Build the local extension and verify import paths
before interpreting any result. Avoid repointing another developer's
editable installation. Run the following in your own checkout and prefix.

```bash
python -m pip install --editable --no-deps .
python - <<'PY'
from pathlib import Path
import molsysmt, molsysmt._rust, recorda, smonitor
for module in (molsysmt, molsysmt._rust, recorda, smonitor):
    print(module.__file__)
for module in (molsysmt, molsysmt._rust):
    assert Path(module.__file__).resolve().is_relative_to(Path.cwd() / "molsysmt")
PY
python -m pytest --receptor=llm --tb=short \
    tests/native/test_mechanical_parameter_sets.py \
    tests/native/test_particle_parameters.py tests/native/test_bonded_terms.py \
    tests/native/test_particle_geometry.py tests/form/file_h5msm/test_saved_parameter_sets.py \
    tests/basic/test_mechanics_read_write.py tests/third_party/openmm/test_rigid_water.py
```

### Mechanics integrity and next checks

**Observed after `32de0190f`.** The isolated replay passed 247/247 on
Linux in `MolI_dev@3.14` with the installed ParmEd 4.3.1. The replay
verified 1,913 module origins. The separate seven-file regression passed
127/127 after installation of OpenFF Toolkit 0.19.1 and OpenFF Units 0.4.0,
including both OpenFF charge transfers. Those runs predate the fixes below.

Two independent failures escaped that selection. Direct assignment of
±1.602176634e−19 C kept the magnitudes in a column interpreted as elementary
charge. The saved set still matched after reopening. Subsetting a two-atom
parent with three particles and one saved set discarded both inventories
while reporting an exhaustive exact conversion. The
[unit controls](../tests/native/test_molecular_mechanics_parameters.py)
now check both individual values. The
[inventory controls](../tests/native/test_particle_parameters.py) compare
the proposed loss with the actual subset and guard existing destinations.
[Forgejo #764](https://git.uibcdf.org/MolI/molsysmt/issues/764) tracks
the historical charge audit. Compare each particle with the original
unit-bearing source even when the total agrees. There is no general way
to infer a stripped unit or recover discarded particles.

Check the original magnitudes before unit scaling as well. A boolean
vector in coulombs became a floating-point vector during conversion.
Direct mechanical assignment could also expose values behind a mask.
The [charge input checks](../molsysmt/_private/argdigest/argument/_quantity_parsing.py)
reject those inputs on atom assignments, declared totals and tolerances.
The [formal](../tests/basic/test_set_formal_charge.py) and
[partial](../tests/basic/test_set_partial_charge.py) controls check that
a refusal leaves the previous state intact.

The focused regression for `32407d967` passed 1,130 tests with 12 warnings
from structural attribute drops and legacy H5MSM inputs. The subsequent
[charge check](#checking-the-total-particle-charge) adds a separate physical
comparison to the binding and transport controls. On `820607806`, the
combined development selection passed 1,287 tests with 13 warnings across
native mechanics, conversions, H5MSM, charges, pair queries, scientific
controls, Recorda and API inventories. The selection overlaps the earlier
run. Nineteen guide examples ran successfully.

A separate two-atom attachment probe produced three atoms while silently
retaining the two-atom particle map and a saved model, even in strict
mode. With atom columns present, attachment instead discarded the entire
mechanical domain, including the force-field request. Native heavy-atom
and cap repair skipped strict checks for particle-only models. Seven
[expansion controls](../tests/build/test_mechanical_inventory_expansion.py)
failed before the fix. The shared [native policy](CORE_SPECIFICATION.md#mechanical-evidence-and-edits)
now covers terminal attachment, fixed-state H addition, verified H
projection and native expansion. Review old outputs before reusing them.
Reproduce these controls with RDKit, OpenMM and Recorda installed.

```bash
python -m pytest --receptor=llm --tb=short \
    tests/build/test_mechanical_inventory_expansion.py \
    tests/build/test_apply_hydrogen_addition.py::test_projection_drops_mechanical_inventory_only_when_attaching
```

The focused selection passed 11/11, including a methanol check that
restores the original atom count after charge aggregation. Both derived
assignment reports stay with the reduced model. The broader repair and
mechanics selection before adding that last control passed 573 tests with
187 warnings. Three [heavy-atom](../tests/build/add_missing_heavy_atoms/test_add_missing_heavy_atoms_molsysmt_MolSys.py)
and [cap](../tests/build/add_missing_terminal_cappings/test_add_missing_terminal_cappings.py)
tests initially skipped on a missing `tleap` executable. All three passed
separately after removing the obsolete requirement. They exercise native
peptide construction and repair. This gives no evidence for the optional
LEaP engine. The warnings include attribute loss and unassessed geometry.
Inspect that coverage before using a repaired system.

**External repairs (2026-12-16).** At `c40959ca4`, seven controls
exposed silent losses in native round trips through OpenMM pH placement
and PDBFixer hydrogen placement, heavy-atom repair, terminal capping and
mutation. These rebuilds now transfer only independent settings and
disclose losses through SMonitor and optional Recorda. Reopening H5MSM
after a same-count rebuild confirms that no old particle table or saved
set is attached. Empty native projections and bypassed PDBFixer requests
preserve the original binding. See the [edit table](CORE_SPECIFICATION.md#mechanical-evidence-and-edits)
and [evidence contract](recorda_provenance.md).

All four Module 23 paths ignored the return values from both repairs.
The following selection passed 27 tests after correcting them. The course
controls execute the repair and mutation cells on local peptides. They
do not qualify the full downloaded systems.

```bash
python -m pytest --receptor=llm --tb=short \
    tests/build/test_mechanical_inventory_expansion.py \
    tests/documentation/test_mutation_examples.py
```

**Solvent inventory (2026-12-16).** At `45e85140e`, OpenMM and
PDBFixer discarded mechanical requests, particle parameters and saved
sets on a native round trip without warning. PDBFixer also accepted a
TIP4P-EW argument while building TIP3P. All three builders now apply
the [explicit solvent policy](CORE_SPECIFICATION.md#mechanical-evidence-and-edits)
once on a final native inventory. PDBFixer rejects other water models.
Use the [Recorda output](recorda_provenance.md#implemented-coverage)
to distinguish a stored request from the actual template and ion route.
The native neutralization estimate remains a pH 7 approximation.
Recheck earlier boxes before using them for energy or charge comparisons.

The [Module 25 controls](../tests/documentation/test_solvation_examples.py)
execute six builder calls on a local solute and check water-based rounding
and the actual cation and anion groups. All four paths previously used an
unsupported argument. The KCl exercise also left the default sodium ion in
place. The revised exercises add salt pairs only. Their starting structures
need separate assembly, pose, charge and parameter checks.

```bash
python -m pytest --receptor=llm --tb=short \
    tests/build/solvate tests/build/test_add_ions.py \
    tests/build/test_preparation_recorda.py \
    tests/molecular_mechanics/test_solvated_amber_model.py \
    tests/build/test_mechanical_inventory_expansion.py \
    tests/documentation/test_solvation_examples.py \
    --doctest-modules molsysmt/build/solvate.py
```

The joint local selection for repairs, native parameters, solvation,
periodic AMBER, documentation examples and five build docstrings passed
759 tests on Python 3.14.10, OpenMM 8.6.1, PDBFixer 1.12.0 and ParmEd 4.3.1.
The command above repeats the solvation subset. Of the 107 warnings in
the joint selection, 79 identified discarded attributes, 26 came from
OpenMM's OBC2 parameter check and two from pandas. Reassess GB parameters
before interpreting an implicit solvent calculation. These controls do
not qualify new force-field profiles.

### Parameterizing on demand

**Review of [#762](https://git.uibcdf.org/MolI/molsysmt/issues/762), 16 December 2026.**
For a prepared PDB, a calculation can own the OpenMM model for its
lifetime. Keep model storage optional. Retain the empty writable native
domain for now. Its removal would change the supported write and merge
paths without removing any force-field data from the file. Use the
[storage and execution contract](CORE_SPECIFICATION.md#parameterization-on-demand)
when evaluating a change.

On `805061b8b`, ordinary minimization of the bundled `trialanine/ala3.pdb`
changed coordinates without installing mechanical parameters. The
[controls](../tests/molecular_mechanics/potential_energy_minimization/test_on_demand.py)
cover both writeback modes, H5MSM and the Recorda construction evidence.
With a saved AMBER14 request, a mapped CHARMM36 call reproduced the
starting energy of an independent OpenMM PDB and XML construction.
The result still held the AMBER14 request. A subsequent calculation
using that request would evaluate a different model.

```bash
python -m pytest --receptor=llm --tb=short \
    tests/molecular_mechanics/potential_energy_minimization/test_on_demand.py
```

**Recorda coverage (16 December 2026).** At `22b78e4b5`, a session
limited to the molecular mechanics profile could omit the child conversion
and lose the ordinary model choice. The minimizer now owns the model
summary, endpoint evidence and coordinate destination. Read the
[Recorda contract](recorda_provenance.md) and use the
[reopened-journal checks](../tests/molecular_mechanics/potential_energy_minimization/test_recorda.py)
alongside the controls above. The current storage policy remains subject
to workflow experience. Before changing it, replay a stored request and
a one-call override, a supplied Context, a fixed-particle model and a
rejected charge override. Keep disabled capture free of observation work.

Two distinctions matter for design.

- **Storage and use.** In a diagnostic copy, replacing the domain with
  `None` still allowed ordinary minimization. `set` could no longer store
  a force field or partial charge, and [mechanics merge](../molsysmt/form/molsysmt_MolecularMechanics/merge.py)
  tried to copy the missing first input. This assignment is an internal
  probe. Keep the public empty container. At `c08eff1a3`, a stored
  partial charge column blocked both ordinary OpenMM construction and
  an explicit local force-field recipe. The direct mapped builder
  already used fresh charges without disclosing the unused column.
- **Model and optimizer.** On the same 33 trialanine atoms, OpenMM 8.6.1
  Reference gave 30.791018 kJ/mol with AMBER14 and 17 constrained
  covalent bonds involving hydrogen, and 41.853756 kJ/mol without
  constraints. These are initial energies at the deposited positions.
  Ordinary defaults choose the first policy. [Local construction](../molsysmt/molecular_mechanics/_local_minimization.py)
  with only a force field chooses the second even for `mobile_selection="all"`.
  With either policy set explicitly, the two constructors agree on energy
  and Cartesian forces. The fixed-particle optimizer requires an
  unconstrained model. These construction checks do not extend that scope.

**Explicit model selection (16 December 2026).** The
[mapped builder control](../tests/third_party/openmm/test_build_parameterized_system.py)
compares charges, potential energy and Cartesian forces with an independent
OpenMM construction from the trialanine PDB and `amber14-all.xml`.
On OpenMM 8.6.1 Reference, an artificial all-zero column and the AMBER14
assignment both summed to zero. The largest individual difference was
0.8055 e. The [mapped selection contract](CORE_SPECIFICATION.md#parameterization-on-demand)
now distinguishes a requested recipe from an automatic calculation.
The direct builder and mapped minimizer disclose unused working data
even without a report. Keep unsupported explicit overrides rejected.

The previous identity combined working atom values with chemical state
assignments. The mapped builder now uses identity version 2. Rebuild
version 1 evidence from trusted inputs. The separate working comparison
can change while the model still verifies. Check this with the
[verifier](../tests/third_party/openmm/test_verify_parameterized_system.py)
and [reopened journals](../tests/molecular_mechanics/potential_energy_minimization/test_recorda.py).
This change leaves the periodic AMBER carrier digest intact.

```bash
python -m pytest --receptor=llm --tb=short \
    tests/molecular_mechanics/potential_energy_minimization/test_on_demand.py \
    tests/molecular_mechanics/potential_energy_minimization/test_recorda.py \
    tests/third_party/openmm/test_build_parameterized_system.py \
    tests/third_party/openmm/test_verify_parameterized_system.py
```

#### Complementary mechanical inputs

On 16 December 2026 at `52e8c7685`, a native
33-atom trialanine combined with 32 mechanical charges passed assessment.
A read returned 32 values. A two-atom selection also succeeded. A first
write to a settings-only companion could create this mismatch. A mechanical
formal-charge annotation could also take precedence over ChemicalStates.
The [composition contract](forms_and_conversions.md#mechanical-parameters-and-complementary-forms)
now governs these reads and writes. Keep the raw positional contract
visible. Moving only one inventory can change charge correspondence
without changing the count. The saved binding detects this case.

With AMBER14 and CHARMM36 requests on different inputs, the
[construction controls](../tests/basic/convert/mult_to_one/test_composed_openmm_settings.py)
compare serialized forces with direct constructors and check zero versus
17 constraints on trialanine. A third input supplies the water model.
Reopen Recorda to distinguish sources of stored settings from explicit
arguments and from the coordinate destination. The mapped minimizer still
requires a single prepared native MolSys.

```bash
python -m pytest --receptor=llm --tb=short \
    tests/basic/test_mechanics_read_write.py \
    tests/basic/convert/mult_to_one/test_composed_openmm_settings.py \
    tests/basic/convert/mult_to_one/test_native_mechanics_composition.py
```

At `5a2f0915d`, the wider local selection passed 1,503 tests on Python
3.14.10 and OpenMM 8.6.1. It covered basic queries and edits, complementary
conversions, native mechanics, H5MSM, energy, forces, minimization and
the changed docstrings. The command above repeats the focused subset.
The 33 warnings covered OBC2 parameters (13), unused mechanical assignments
(10), off-axis structural attributes (9) and a PDB unit cell (1).
The historical charge audit in #764 remains separate.

**Reconstruction with a companion.** At `f0a9fc0f8`, four external repairs
returned empty settings. OpenMM and PDBFixer solvation lost requests
without a warning. Native solvation retained OBC2 in an explicit water
box. The [repair controls](../tests/build/test_mechanical_inventory_expansion.py)
exercise native, flat and versioned companions, both input orders and
particle and saved-set owners. The [solvation controls](../tests/build/solvate/test_mechanical_inventory.py)
compare single native outputs from all three engines and OpenMM export
to Modeller and native Topology. Reopen the parent operation to inspect
`mechanical_sources` and `mechanical_inventory_drop`. See the
[edit contract](CORE_SPECIFICATION.md#mechanical-evidence-and-edits).

```bash
python -m pytest --receptor=llm --tb=short \
    tests/build/test_mechanical_inventory_expansion.py \
    tests/build/solvate/test_mechanical_inventory.py
```

At `6aa4618e9`, the focused command passed 40 tests on Python 3.14.10,
OpenMM 8.6.1 and PDBFixer 1.12.0. This final selection added three
same-form solvation cases and checked the AMBER14 and TIP3P XML names
against the OpenMM execution record. The [worked example](../docs/content/user/cookbook/delivering_coordinates.md#checking-mechanical-data-after-a-rebuild)
ran locally. Its parent operation recorded 19 input atoms, 42 output
atoms and one saved set remaining on the input.

Before the last test additions, the wider selection passed 869 tests
including the five changed build docstrings, preparation, native model,
composition, periodic AMBER and local course controls. Its 275 warnings
included discarded fields, unassessed chemistry and 26 OpenMM OBC2
diagnostics. The two selections overlap. Neither certifies the full course
systems or a complete engine round trip. The next numerical control is in
[work to resume](#work-to-resume). The platform matrix remains pending.

#### Development order after the integrity fixes

Keep the [native evidence
and edit contract](CORE_SPECIFICATION.md#mechanical-evidence-and-edits)
as the common reference for [#762](https://git.uibcdf.org/MolI/molsysmt/issues/762).

1. Evaluate the explicit recipe contract on real workflows before
   extending it to ordinary calculation and conversion. Check both
   [control resolution](../molsysmt/_private/mechanical_model.py)
   and [mapped selection](../molsysmt/molecular_mechanics/_local_minimization.py)
   when a second form supplies conflicting data. A supplied atom column
   must never silently become a request to assign new parameters.
2. Apply the [combined repair checks](#complementary-mechanical-inputs)
   when extending a builder to another output. File-backed input, unrelated
   multi-target exports and the preservation of non-mechanical observations
   need their own evidence. Keep the next adapter experiment independent
   of full coverage of every form.
3. Use the experimental whole-inventory charge check when a model has
   a known charge convention and reference. Verify the actual map, individual
   parameters and unknown term coverage separately on each new adapter.
4. Retain the independent BindingMT [fixed-solute control](#bounded-solvent-relaxation)
   for [#759](https://git.uibcdf.org/MolI/molsysmt/issues/759) when changing
   the solvent mapping or constraint policy.
5. Qualify bounded effective-parameter profiles in order, starting with
   OpenMM, then ParmEd and OpenFF. Compare energies and Cartesian forces
   at multiple poses against independent references. Test exclusions,
   constraints, virtual-site parents and refusals for unsupported forces.
6. Follow the [migration order](#migration-order-and-acceptance) only on
   verified routes. Retain consumer paths until replayed. Keep the flat
   dictionary default and file schemas compatible during this work.
7. Measure memory, time and precision on representative inputs before
   changing default routes. Keep the compact rules and sparse exceptions
   proportional to the stored inventory. Run installed and independent
   checks separately from the deferred release decision.

At each step compare individual and joint getters, selectors and
conversion routes on affected forms. Test errors, journals, documentation
examples and course exercises with the implementation. Review incoming
consumer requests and the independent loop and getter work below at each
checkpoint. Keep the original replay pinned.

### Repeating the mechanics regression

Use the product revision [`f6900dce7`](https://git.uibcdf.org/MolI/molsysmt/src/commit/f6900dce754eed9fb616e7b2d6c702d1967385f9)
for these development checks. It includes the integrity fixes, the
experimental charge comparison and the expansion policy from `fc217c60f`.
Use the import-path check above with your own extension and the Linux
Python 3.14 development environment. This command uses Bash brace expansion
and explicitly loads pytest-receptor. Use a fresh [run directory](local_resource_lifecycle.md)
for temporary files and caches. Clear any local `PYTEST_ADDOPTS`.

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 OPENMM_CPU_THREADS=1 OPENMM_DEFAULT_PLATFORM=CPU \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
    NUMEXPR_NUM_THREADS=1 RAYON_NUM_THREADS=1 CUDA_VISIBLE_DEVICES="" \
    python -B -m pytest -p pytest_receptor.plugin -p no:cacheprovider \
    --receptor=llm --tb=short -m "not network and not heavy" \
    tests/native/test_{molecular_mechanics_parameters,molsys_mechanics_setters,mechanical_parameter_sets}.py \
    tests/native/test_{particle_parameters,bonded_terms,particle_geometry}.py \
    tests/form/molsysmt_{MolecularMechanics,MolecularMechanicsDict} \
    tests/form/file_h5msm/test_{saved_parameter_sets,mechanics_interchange}.py \
    tests/basic/test_{set_partial_charge,set_formal_charge,mechanics_read_write}.py \
    tests/build/test_{assign_partial_charges,assign_autodock_atom_types,add_ions}.py \
    tests/build/test_{merge_nonpolar_hydrogens,mechanical_inventory_expansion,apply_hydrogen_addition}.py \
    tests/physchem/test_get_partial_charges.py \
    tests/molecular_mechanics/test_{native_non_bonded_pairs,check_particle_charge}.py \
    tests/scientific_truth/molecular_mechanics tests/_private/argdigest \
    tests/conversion_truth/test_molsysdict_conversion_report.py \
    tests/basic/test_get_conversion_report.py \
    tests/basic/convert/mult_to_one/test_convert_complementary_h5msm_domains.py \
    molsysmt/native/molecular_mechanics.py molsysmt/molecular_mechanics/check_particle_charge.py \
    molsysmt/form/molsysmt_MolSys/set.py molsysmt/basic/{convert,get_conversion_report,set}.py \
    molsysmt/build/{add_terminal_atoms,add_missing_hydrogens,apply_hydrogen_addition}.py \
    molsysmt/build/{add_missing_heavy_atoms,add_missing_terminal_cappings}.py
```

**Observed on 16 December in `MolI_dev@3.14`.** The command passed
1,515 tests with no skips. Three warnings reported loss of atom parameters
and one reported a legacy H5MSM 0.4 input. The [isolated replay](#first-check-from-an-independent-checkout)
still exports `a3bbbc188`. Neither selection replaces installed-package
validation or the deferred platform matrix.

### Work to resume

1. **Native mechanics, [#762](https://git.uibcdf.org/MolI/molsysmt/issues/762).**
   Start with [complementary inputs](#complementary-mechanical-inputs)
   and [parameterization on demand](#parameterizing-on-demand).
   Read the [native contract and remaining design](#native-mechanics-interoperation)
   and the [ownership table](#ownership-of-the-sixteen-exports).
   `ChemicalStates` owns formal charge and bonds. `MolecularMechanics`
   owns model parameters, including charge on extra particles. The typed
   dictionary and H5MSM 1.0 transport the same data. Use `msm.get` and
   `msm.set` on the whole particle table. Never infer a partial charge
   assignment from formal charge. See the [charge controls](#checking-the-total-particle-charge).
   The [expansion controls](../tests/build/test_mechanical_inventory_expansion.py)
   cover specific native edits. Check each external reconstruction route
   separately against the [edit contract](CORE_SPECIFICATION.md#mechanical-evidence-and-edits).
2. **Engine adapters.** Follow the [migration order](#migration-order-and-acceptance).
   Use the [local minimization example](#local-minimization-responsibilities)
   when reviewing which decisions a new adapter actually needs to make.
   #760 and #761 are closed. The [first complete nonperiodic model](#transferring-the-acealanme-potential)
   now has numerical controls. General parameter conversions to and from
   OpenMM, ParmEd and OpenFF still need loss checks and numerical controls.
   The first [Interchange experiment](#comparing-openff-interchange-potentials)
   used explicit charges and no constraints. For
   [#759](https://git.uibcdf.org/MolI/molsysmt/issues/759), BindingMT
   verified the [initial boxes](#verifying-the-periodic-amber-model).
   The [one-iteration provider and consumer controls](#bounded-solvent-relaxation)
   passed on both. Keep consumer protocol decisions with BindingMT.
   Use the [mapped AMBER bridge](#mapped-amber-operations-in-openmm) for
   new code. The [single-state transfer](#keeping-the-original-water-atoms)
   now covers six original atoms and eight or ten particles. The
   [ParmEd control](#comparing-ff14sb-with-parmed) qualifies the first
   ff14SB example. The [explicit reader](#importing-amber-particles-with-parmed)
   covers files and live coefficients with optional storage and Recorda.
   The [AMBER precision checks](#checking-amber-pair-precision) cover
   ordinary mixing and explicit 12–6 tables. The [ParmEd export
   experiment](#testing-native-transfer-to-parmed) tests reordered atoms,
   inactive types and zero-amplitude torsions. The [periodic checks](#keeping-the-same-prmtop-during-solvation)
   now cover source changes during solvation and unsupported tables.
   The [ParmEd Structure export](#exporting-a-native-potential-to-parmed)
   now distinguishes an explicit table from a checked saved set. Keep
   force-field assignment and execution separate. The [OpenFF checks](#reading-openff-atom-assignments)
   now cover reordered atoms, mixed partial charge coverage, omitted map
   labels and fractional bond orders. The [route comparison](#comparing-openff-export-routes)
   identifies distinct contracts for RDKit and OpenMM. The [composed
   reports](#checking-intermediate-conversion-losses) cover selected OpenFF
   and RDKit projections. The [ParmEd inspection](#checking-parmed-structural-projections)
   identifies omitted force terms and guards automatic model construction.
   The [file checks](#reopening-parmed-files) now cover selected PDB,
   MOL2 and PSF output. The [PSF checks](#checking-psf-assignments-and-metadata)
   cover the working assignments and retire both bare topology writers.
   The [Interchange reader](#mapping-an-interchange-potential) checks
   a declared map against a native state and records the transfer.
   The [constrained transfer](#transferring-smirnoff-distance-constraints)
   keeps the entire assigned potential, including fixed harmonic terms.
   The [water dimer](#transferring-smirnoff-water-sites) checks the site
   geometry, charge increments, exclusions and forces on the parents.
   The [solute comparison](#combining-smirnoff-solutes-and-water) keeps
   solute 1–4 scaling and checks mixed charge sources. The
   [native measurements](#evaluating-explicit-native-potentials) accept
   detached and saved particle tables for energy and forces. The
   [partition report](#counting-particle-pairs-in-native-partitions)
   counts crossed particle pairs on the same native selections.
3. **Independent follow-ups.** Continue the [getter review](#getter-and-attribute-review-by-form)
   and compare direct conversions against native routes before retiring
   adapters. PyTraj is on hold. [#689](https://git.uibcdf.org/MolI/molsysmt/issues/689)
   and [#746](https://git.uibcdf.org/MolI/molsysmt/issues/746) have
   [paired loop](#paired-loop-minimization) and [steric radius](#steric-radius-sensitivity)
   inputs for CPU replay. [#755](#full-chain-structure-prediction-proposal)
   needs an original prediction archive and a consumer replay. Keep live
   inference with ModelMT under review. [#723](https://git.uibcdf.org/MolI/molsysmt/issues/723)
   still needs a published Praxis revision. [PR #696](https://git.uibcdf.org/MolI/molsysmt/pulls/696)
   is a draft for installed MolSysViewer checks, separate from the
   mechanics work. Check live [issues](https://git.uibcdf.org/MolI/molsysmt/issues)
   and [pull requests](https://git.uibcdf.org/MolI/molsysmt/pulls)
   before resuming. This list is a work order for the handoff.

At the next pause, update the [entry point](README.md#start-here),
tested revision, results, unverified cases, next decision and open
consumer handoffs together. Verify any new [external inputs](shared_development_data.md)
and [retire scratch resources](local_resource_lifecycle.md#at-the-end-of-a-run).

## Consolidation after the 11 December audit

The audit of `5e7703e57` found a silent atom correspondence error on apparently
successful conversions. These are priorities for development after the
source tag. They do not schedule another release.

1. **Atom identity and geometry.** The first corrections cover OpenMM and
   MDTraj inventories, composed structures, selected poses and PDBFixer.
   See the [permutation experiment](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#resident-atom-axes-and-native-routes).
   The [reader comparison](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#mdtraj-readers-and-compressed-pdb)
   covers PDB, AMBER restart, DCD and XTC selections, cell vectors and
   the limits of velocity retrieval. [PDB paths to OpenMM and PDBFixer](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#pdb-paths-to-openmm-and-pdbfixer)
   now include reordered records, empty axes, retained labels, compiled
   parameters and reopened H5MSM data. The [MDAnalysis and MOL2 comparison](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#mdanalysis-pdb-parser-and-mol2-exports)
   covers the whole parser, selected inventories and a single periodic pose.
   The [five MOL2 exports](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#mol2-exports-through-native-chemistry)
   now share the native reader. All ten registered MOL2 destinations have
   executable controls. The [reference and state tests](../tests/conversion_truth/test_reference_and_state_projection.py)
   now check nonmonotonic atom selections, repeated structures, preserved
   measurements and state-dependent chemistry. The [stereo tests](../tests/form/rdkit_Mol/test_chemical_metadata.py)
   check both endpoint orientations. The [XTC and DCD controls](SCALABILITY.md#xtc-and-dcd-structure-iteration)
   now compare selected and streamed rows and verify reader ownership.
   Track execution and semantic fidelity separately.
2. **Conversion architecture.** Evaluate a native hub before writing a new
   external converter. The [route pilot](forms_and_conversions.md#choosing-a-native-route)
   compares six destinations. Of 230 external pairs, 162 have a registered
   path through a native form. The [rhodopsin comparison](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#reference-trajectories-selected-states-and-stereo-neighbors)
   now has a [single-read control](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#reusing-the-pdb-reference-within-one-conversion).
   The [XTC and DCD comparison](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#selected-xtc-and-dcd-reads)
   measures provider output and process peak resident memory. The
   [resident comparison](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#resident-openmm-mdtraj-and-mdanalysis-routes)
   checks six OpenMM, MDTraj and MDAnalysis pairs. Two OpenMM inputs share
   Structures readers and a topology exporter. MDAnalysis now reads all
   requested fields together. The [chemical comparison](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#chemical-bridges-through-molsys)
   covers six more pairs. Keep their direct adapters for parent identity,
   chemical fidelity and measured cost. The [Universe iterator control](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#bounded-universe-attribute-reads)
   now measures visits and peak Python memory through first delivery.
   The [OpenMM runtime study](forms_and_conversions.md#choosing-a-native-route)
   now covers eleven routes. Continue with the [getter and attribute review](#getter-and-attribute-review-by-form)
   and the remaining external readers. Retain
   public adapters until a replacement has equivalent behavior and documented cost.
3. **Scientific evidence.** Keep the [generated matrix](scientific_evidence_matrix.md)
   synchronized with the public inventory. Extend independent oracles beyond
   construction success, starting with torsions, overlap exclusions,
   stereochemistry and OpenMM construction defaults. Keep the Collantes ECI
   and ISA discrepancies open until their numerical conventions and source
   tables can be established.
4. **Preservation and reproducibility.** Check edits for ownership,
   observational columns and failure atomicity under
   [#632](https://git.uibcdf.org/MolI/molsysmt/issues/632) and
   [#633](https://git.uibcdf.org/MolI/molsysmt/issues/633). Extend
   [Recorda coverage](recorda_provenance.md) to declined assignments, losses
   and effective budgets. Measure memory on realistic trajectories alongside
   small resident controls before recommending default paths.
5. **Modeling and independent reception.** Keep hidden experimental segments,
   negative controls and limitations in loop benchmarks. Validate side-chain
   proposals independently of protocol admission. The steric screen landed
   in [#737](https://git.uibcdf.org/MolI/molsysmt/issues/737) at `fd8c83ba5`
   and complete rotamers in [#738](https://git.uibcdf.org/MolI/molsysmt/issues/738)
   at `cafa97c5b`. Parameterized assessment remains separate under
   [MolSysSuite #140](https://git.uibcdf.org/MolI/MolSysSuite/issues/140).

## Getter and attribute review by form

This work accompanies the [native route study](forms_and_conversions.md#choosing-a-native-route).
Evaluate the query on the original object before proposing an intermediate
conversion. A form can supply a getter from an in-memory component, a derived
quantity or another form. The same attribute can be absent on a particular
instance or apply to just one element level.

The [15 December inventory](../devtools/data/form_attribute_routes_20261215.csv)
at `121648d18` covers 96 registered forms and 3,668 declared form/attribute
pairs. For each declaration, count a direct getter first (2,223), then a
registered derivation (129), then a conversion path (1,316). These counts measure structural
reachability in the Linux development profile. They include methods that
may fail or decline a request at runtime. No declaration lacks every route.

Compared with the [14 December inventory](../devtools/data/form_attribute_routes_20261214.csv),
263 declarations gained coverage at the group level across 22 forms.
The [native group counts](../tests/form/molsysmt_MolSys/test_group_type_counts.py)
added in `9b3d9b845` explain the difference. In a fresh process, temporarily
mask the twelve `get_n_<kind>_from_group` callables for the group and molecule
types in [the hierarchy](../molsysmt/native/_group_hierarchy.py) on
`molsysmt.MolSys`, `file:molsys_yaml`, `molsysmt.MolSysDict`,
`molsysmt.TopologyDict` and `molsysviewer.MolSysView`. Running the inventory
with these names set to `None` reproduced all 96 previous rows. Restoring
them left 251 partial declarations, down from 514. Shared routes explain
why one native change reaches multiple forms. The native tests check values
on MolSys and Topology. External conversions still need their own controls.

The [OpenFF Topology review](archive/resolved_proposals/evaluate_coordinate_and_box_transport_from_openff_topology.md)
adds 15 declarations through native routes. The
[geometry controls](../tests/form/openff_Topology/test_geometry.py)
separate single-pose delivery from independent molecular ensembles and
exercise optional chemical assignments. Mixed conformer counts no longer
block connectivity queries. PyTraj remains outside the runtime review.

Five forms declare no queryable fields. Check `MDAnalysis.topology.PDBParser`,
`biopython.PDBStructure`, `file:mdcrd`, `file:top` and `string:uniprot_id`
separately. Document what can be read from the object itself and what
requires extra inputs, conversion or an external lookup. Keep network
access explicit. For the other 91 forms there are two overlapping queues
for review.

- 251 declarations across 48 forms lack at least one element level listed
  in the global catalog. Determine whether each level has a meaningful
  interpretation. For example, the stable Topology does not own chemical
  components. XYZ explicitly supports atom-level coordinate queries.
- 130 form/attribute pairs across 27 forms have a getter name but no
  declaration. Check for unfinished methods, unavailable data, or a real
  field hidden by registration. Test each proposed activation against the
  source, including an instance missing the field.

Reproduce the summary and inspect one form with the
[route inventory](../devtools/scripts/audit_form_attributes.py).

```bash
python devtools/scripts/audit_form_attributes.py
python devtools/scripts/audit_form_attributes.py --form openmm.Simulation
python devtools/scripts/audit_form_attributes.py --json
```

**Work order**

1. Start with OpenMM, PDBFixer, MDTraj and the native structure axis. The
   [first controls](forms_and_conversions.md#querying-live-and-resident-forms)
   cover independent snapshots, selected coordinates, missing fields and
   topology reuse. The [bond projections](#first-reproducible-gap-in-the-getter-inventory)
   now cover five parent levels. The [charge and label controls](forms_and_conversions.md#formal-charges-and-missing-labels)
   cover individual and mixed queries, zero values and missing entries.
   Native and H5MSM controls also compare isotope mass numbers from the
   stable inventory with state-dependent annotations on the same axis.
   Keep the existing OpenMM scalar count contract under separate review.
2. Check MolSysBuilder and the native domains against their ownership
   rules. Prioritize counts on groups, inner bonds, empty parents,
   nonconsecutive membership and state-dependent attributes. Document
   unsupported combinations. Validate atom, group, molecule, chain,
   entity, component, bond and system queries where applicable.
3. Check file paths and open handlers in pairs, starting with H5MSM,
   HDF5, mmCIF, PDB and trajectory readers. Compare with the provider's
   own records and test repeated, empty and out-of-range selections,
   missing series, units, read counts, cursor restoration and memory.
   Check sequence-only records separately from coordinate readers.
4. Extend to chemistry providers, dictionaries and optional forms using
   the same procedure. Keep an unavailable provider visible as untested.
   PyTraj remains on hold. For each case compare individual and combined
   queries, the form and instance reports, and the source after reading.
   Record test references, provider versions, known losses and ownership.
   When a query delegates to a scientific conversion, check the owning
   Recorda operation. A read of an existing field creates no new evidence
   of chemical assignment.

**Decision rule.** Prefer a common implementation when it preserves
labels, selected positions, missingness, units and scientific semantics.
Compare wall time, reads and allocations before replacing a direct path.
Keep partial coverage distinct from incorrect delivery. The inventory is
a dated diagnostic. The regression tests check actual values.

### First reproducible gap in the getter inventory

In a topology with one chain, one group and three carbon atoms, add
bonds (0, 1) with order 1 and (1, 2) with unspecified order. The public
checks on the initial 14 December inventory at `7edaf367a` reproduced the following gaps.

| Request on `top` | `openmm.Topology` | `mdtraj.Topology` |
| --- | --- | --- |
| `msm.get(top, n_bonds=True)` | 2 | 2 |
| `msm.get(top, element="group", n_bonds=True)` | `NotImplementedMethodError` | `NotImplementedMethodError` |
| `msm.get(top, element="group", bond_index=True)` | `NotImplementedMethodError` | `NotImplementedMethodError` |
| `msm.get(top, element="bond", bond_order=True)` | `[1, None]` | `NotImplementedMethodError` |
| `msm.get(top, element="bond", bond_type=True)` | `[None, None]` | `NotImplementedMethodError` |

The [OpenMM](../molsysmt/form/openmm_Topology/get_topological_attributes.py)
and [MDTraj](../molsysmt/form/mdtraj_Topology/get_topological_attributes.py)
modules had 50 and 52 getter bodies respectively that raised unconditionally.
These are method counts. Some methods are outside the advertised scope.
Each adapter now implements ten bond queries at each of five levels
(group, component, molecule, entity and chain). MDTraj also implements the
two bond-level getters above. On this fixture both topologies return
`[2]`, `[[0, 1]]`, `[1, None]` and `[None, None]` respectively for the
four queries following the system count. A wrapper can delegate correctly
to an unimplemented method, so the regression exercises the results.

The [parent tests](../tests/form/test_parent_bond_queries.py) compare
each field with an independent scan of the input edges. See the
[query rules](forms_and_conversions.md#bond-queries-on-resident-topologies)
for source order, missing labels and grouping. The inventory moved from
3,629 to 3,642 declarations after registering the additional routes and
updating the catalog. The numbers of partially covered declarations
and unadvertised candidates changed from 539 and 142 to 514 and 132.
These are structural indicators. Expanding the catalog also increases
the number of element levels to check. The [builder control](../tests/form/molsysmt_MolSysBuilder/test_attribute_contract.py)
compares the stored membership with an independent MolSys and reopens
the grouped order and pair query from H5MSM.

### Atom rows and stored annotations

At `9efd6b385`, Modeller, PDBFixer and MDTraj trajectories returned
`None` for a standalone formal charge query despite supplying the stored
list with `atom_name=True`. The [regression](../tests/form/test_atom_annotation_queries.py)
now checks both routes against known zero, missing and signed values.
At `67c86d158`, the 3,653 declarations included 11 additions. Four previous
conversion routes on the raw topologies gained direct getters. The structural
inventory then had 130 unadvertised candidates and 514 partial declarations.

The [neighbor checks](forms_and_conversions.md#neighbors-and-legacy-h5msm)
cover isolated and repeated atoms plus internal edges between selected
parents. The 0.3 control leaves a gap in the group axis. The 0.4 and 1.0
controls compare every group and atom of two archived proteins. A
five-atom control checks reordered labels, missing isotope mass numbers,
unpaired electrons, explicit and implicit hydrogen counts, permission
for implicit hydrogens, stereochemistry and atom aromaticity alongside
formal charge.

### H5MSM attribute discovery and state resolution

The [four-atom control](../tests/form/file_h5msm/test_scoped_state_queries.py)
uses two states with distinct charges and bond endpoints. Both legacy 0.4
and modular 1.0 paths deliver the same atom IDs, isotopes, charges, selected
neighbors and coordinates. Tests cover explicit and structure-associated
state selection, the default reference, predicates, mixed-state refusal
and handle closure.

Count `h5py.File` constructions from the actual path, excluding wrappers
around existing IDs. On this control `get_attributes` went from 118 to 2
opens on 1.0 and from 146 to 3 on 0.4. The modular query reads the same
58 static dataset slices as one four-field request, down from 2,808.
The legacy reader emits one migration warning per catalog call, down
from 27. Both catalogs report 44 available attributes. These figures
describe this fixture and do not predict elapsed time on other files.

The [atom row controls](../tests/form/file_h5msm/test_selected_atom_columns.py)
also exercise 0.5, 0.6 and 1.0. On the packaged 1.0 files for 1BRS and
2NZT, requesting atom IDs for positions `[2, 0, 2]` previously made 46
dataset reads, including static domains with 91,052 and 220,090 values
respectively. The projected query reads two IDs and two mask entries
in two dataset operations. A coordinate-only query for the same positions
still reads six scalars. These are logical reads, not physical disk bytes.
Mixed chemistry queries still decode the required domains.

The [hierarchy controls](../tests/form/file_h5msm/test_selected_hierarchy.py)
on the same two files now read four datasets for a group or chain ID,
six for a molecule ID and eight for an entity ID, down from 46 for each
request at `df643b742`. Asking for all four indices and IDs together
reads 16 datasets. For `[2, 0, 2]` these contain 20 selected values
including masks. For `list(range(n_atoms - 1, -1, -2)) + [1, 1, 3]`,
all eight results agree with the resident MolSys over 2,579 positions
in 1BRS and 6,776 in 2NZT. The two projections read 14,774 and 34,682
values respectively. Keep migration timing separate from read performance.

### One OpenMM state per joint measurement

A query for coordinates, velocities, time, box and atom count on a Context
at `df643b742` could read four States. A selected particle count could
also fail at the atom level. The [runtime controls](../tests/form/openmm_Simulation/test_runtime_exports.py)
change the live state after the first capture. Check one capture per joint
measurement, a fresh clock on a subsequent call, no vector request for
time plus inventory, and a periodic spatial selection where the current
box differs from the original topology. Use an explicitly captured State
to keep a common instant across separate calls.

When changing OpenMM getters, run the [form reference checks](../tests/documentation/test_openmm_form_references.py)
alongside the runtime checks. At `a32e26879`, five attribute tables
omitted delivered fields and four links missed the `has_attribute`
definition. Compare the form declarations with both an empty and a
partially assigned instance. The [PDBFile control](../tests/form/openmm_PDBFile/test_ensemble_axes.py)
preserves unknown, zero and positive formal charges on repeated atom
positions. A successful presence check can describe a partial column.

```bash
python -m pytest --receptor=llm tests/documentation/test_openmm_form_references.py \
    tests/form/test_atom_annotation_queries.py tests/form/openmm_PDBFile/test_ensemble_axes.py \
    tests/form/openmm_Simulation/test_runtime_exports.py tests/form/openmm_Context/test_contract.py \
    tests/form/openmm_State/test_immutable_positions.py
```

### MDTraj HDF5 query comparison

On bundled pentalanine, ask for atom names, coordinates, time and box
at atoms `[3, 0, 3]` and structures `[4999, 0, 4999]`. Before the
[shared query](../tests/form/mdtraj_HDF5TrajectoryFile/test_joint_queries.py)
the path made eleven opens and eight record reads. An open reader
loaded all 5,000 structures and 62 atoms twice. The path now opens
once and both routes read structures 0 and 4,999 once each with atoms
0 and 3. These are MDTraj calls. Physical disk reads depend on storage
and compression. Atom names and group indices alone read zero records.
The former topology route could reject these valid structure indices
after transferring them to a topology with no structures.

### PDB and mmCIF query comparison

The [source row tests](../tests/form/test_deposited_atom_queries.py)
compare the first eight PDB records of 181L and the mmCIF atom-site
table of 1VII with direct and resident queries at atoms `[7, 0, 7]`
and `[]`, structures `[0, 0]`. Check atom IDs and names, group and
chain IDs and coordinates after conversion from angstroms to nm.
The same path-versus-resident comparison agreed on the unmodified
181L and 187L mmCIF inputs identified in [#752](https://git.uibcdf.org/MolI/molsysmt/issues/752)
with 1,441 and 1,433 observed atoms respectively.

Multi-model controls with two variants at the same site retain the
source observations and match each format's direct and resident queries
at atom indices `[1, 0, 1]` and `[]`, structures `[1, 0, 1]`. In model 1
PDB keeps A at 10 Å (occupancy 0.3) and mmCIF keeps B at 11 Å
(occupancy 0.7). In model 2 both keep A. Recorda reports the import
policy and counts before selection. Preserve these semantics when
comparing routes. Next check reader lifetimes and profile-specific
losses before retiring a direct converter.

## Molecular mechanics and OpenMM ownership review

[Forgejo #762](https://git.uibcdf.org/MolI/molsysmt/issues/762) tracks the
15 December 2026 review at `e2fbd869b`. This section proposes an order of
work. The [public exports](../molsysmt/molecular_mechanics/__init__.py)
and [stability registry](api_stability_registry.md) still describe the
available paths. No namespace migration has taken place.

### What the caller receives

A [native MolecularMechanics](../molsysmt/native/molecular_mechanics.py)
instance holds requested settings, per-atom fields and assignment reports.
[H5MSM](h5msm_format.md) can preserve admitted mechanics data. A complete
OpenMM System also includes masses, forces, exceptions, ordered parameter
terms, constraints and possibly a periodic box. Saving the native carrier
alone cannot recreate those terms. Several legitimate models can share
one carrier, including OBC2 with and without ACE.

Reuse `MolSys.molecular_mechanics` as the common source of declared
settings. Its [dictionary form](../molsysmt/native/molecular_mechanics_dict.py)
is a Python dictionary with up to 19 recognized keys. The
[native round trip](../tests/native/test_molecular_mechanics_parameters.py)
retains charge values through that projection. Assignment reports survive
the H5MSM 1.0 round trip and are absent from the dictionary. Keep the
native domain when the origin of an assignment matters.

For calculations on existing models, verify each producer's result against
its inputs. The [periodic adapter](../molsysmt/third_party/openmm/_solvated_minimization.py)
provides a working System, verified particle correspondence and evidence
for a single initial wet structure and chemical state. A dry-to-particle map remains distinct from the
map for the complete solvated system. This approach preserves the public
model dictionaries and keeps engine objects outside native storage.

On both [verified periodic controls](#verifying-the-periodic-amber-model)
the dry and wet carriers had no populated fields in
`molecular_mechanics.to_dict()`. Querying `get_model_recipe(wet["system"])`
gave `particle_mesh_ewald`. A recipe read from a supplied System can report
effective settings. Recovering the original force-field files, map and
construction choices requires the producer's report. A new parameterization
of the carrier would be a different calculation.

The review found four distinct representations in use. All schema names
in the table omit the `molsysmt.` prefix. The scopes apply to these
specific versions.

| Report schema | Source of positions | Atom correspondence | Verification boundary |
| --- | --- | --- | --- |
| [`openmm_parameterization@1`](../molsysmt/third_party/openmm/build_parameterized_system.py) | Selected prepared structure and exported coordinates | `report.atom_map` maps prepared atoms to particles. Optional `report.source_atom_map` composes earlier edits. | [`verify_parameterized_system`](../molsysmt/third_party/openmm/verify_parameterized_system.py) checks the immediate source and compiled model. The upstream map needs separate evidence. |
| [`amber_obc2_ace_model@1`](../molsysmt/third_party/openmm/amber/import_amber_model.py) | The dry carrier supplies a pose in the imported scope when needed. | Top-level `atom_map` maps carrier atoms to particles. A partner can omit carrier atoms. | Re-read the original topology and compare labels, graph, state, parameters and System. A complete bijection is required for dry local minimization. |
| [`amber_obc2_polar_model@1`](../molsysmt/third_party/openmm/amber/get_amber_polar_model.py) | Same pose source as the dry parent | Detached carrier map | Check the parent and modified System identities and the removal of the surface term. Do not infer support for dry minimization from matching keys. |
| [`solvated_amber_model@1`](../molsysmt/third_party/openmm/amber/_amber_solvation.py) | Initial periodic MolSys in particle order | Top-level `atom_map` maps **dry** atoms to particles. Water and ion particles have reverse index −1. | [`verify_solvated_amber_model`](../molsysmt/third_party/openmm/amber/verify_solvated_amber_model.py) needs both dry inputs, the original file and the initial periodic result. The construction record covers only the initial positions. |

The dictionaries keep the engine object, coordinate scope, atom
correspondence and evidence together. The same keys can describe
different atom axes and lifetimes.
The [OpenMM adapter](../molsysmt/third_party/openmm/_local_model.py)
checks the periodic profile with both dry inputs before using wet particle
order. It recognizes dry imports by schema or the legacy combination of
source file and map. Both require an independent read of the topology.
Check the [scope of verification](#local-model-evidence) separately for
the prepared carrier and a precursor. Matching atom counts alone would
accept a wrong permutation.

### Native mechanics interoperation

Use one native system and a shared atom inventory. ChemicalStates owns
the formal charge and connectivity of a state. Multiple partial-charge
models and force fields can apply to that same state. Changing a partial
charge must leave the chemistry intact. Keep [public reads and writes](../tests/basic/test_mechanics_read_write.py)
consistent across the parent, the native mechanics object and the plain
dictionary. The current 19 fields include a legacy mechanics formal-charge
column. H5MSM can preserve a conflicting value there. Its presence neither
identifies a chemical state nor certifies a parameterization.

The current [conversion controls](../tests/form/molsysmt_MolecularMechanics/test_mechanics_conversions.py)
check selections, units and explicit loss of assignment reports.
[Interchange controls](../tests/form/file_h5msm/test_mechanics_interchange.py)
cover standalone and attached H5MSM storage, ParmEd typing with absent or
assigned charges, and supplied OpenFF Molecule and Topology charges.
For [#763](https://git.uibcdf.org/MolI/molsysmt/issues/763) the
[OpenMM controls](../tests/basic/convert/mult_to_one/test_composed_openmm_settings.py)
compare actual serialized forces with direct construction. With a separate
OBC2 request and constraints disabled, alanine dipeptide now has 22 particles,
zero constraints and a CustomGBForce. The previous route silently built
12 constraints and omitted that force.

**Implemented experimental contract.** The [native controls](../tests/native/test_mechanical_parameter_sets.py)
and [H5MSM controls](../tests/form/file_h5msm/test_saved_parameter_sets.py)
exercise `molsysmt.mechanical_parameter_set@1`. One working domain
remains editable through `get` and `set`. Its saved sets form an ordered
collection with independent zero-based indices. A state can have zero,
one or several sets. Retrieving one never selects a model for a simulation.

| Evidence | Meaning and verification |
| --- | --- |
| `chemical_state_index`, `chemical_state_id` | Resolve the state once on save and check that position and label on read. Changing the reference alone leaves the saved choice intact. |
| `source_atom_indices` | For each current atom, its position at first capture. Identity initially, composed through complete permutations. |
| `source_formal_charge` | Original formal charges in current atom order, in elementary charge. A missing column and missing entries remain distinct from zero. Known legacy values must agree at capture. |
| `chemical_graph_sha256` and `atom_ids_sha256` | Ordered elements, isotope assignments, chemical atom columns, bond data except bond labels, completeness, atom and group template inputs and ordered atom IDs. Coordinates are outside this binding. |
| `parameters_sha256` | Working scalar settings in canonical units, stored atom columns and any mapped particle table. Named assignment reports keep their own validators. |
| `binding_sha256` | Digest of this binding, including its ordered map and parameter digest. The checks detect accidental inconsistency. They do not authenticate a producer. |

`matched` returns a verified copy. `stale` means the source changed,
`unavailable` covers absent evidence or source domains, and `invalid`
signals inconsistent stored data. A report can explain a withheld result.
Ambiguous or out-of-range parameter indices raise an argument error.
H5MSM rejects malformed binding data on decoding and preserves a valid
snapshot of earlier chemistry even if it has since become stale. Parameter
sets carry the declared settings and any existing assignments. Saving a
request alone proves neither complete parameterization nor physical validity.

The [OpenMM receiving test](../tests/basic/convert/mult_to_one/test_composed_openmm_settings.py)
saves two settings for chemical state 0 of alanine dipeptide. After a
complete H5MSM round trip, retrieving each set and supplying it last to
`convert` reproduces the entire serialized System of an explicit request.
Both have 22 particles. The `none` variant has zero constraints and
`hbonds` has 12. The parent's working value remains `hbonds`.

The [versioned dictionary checks](../tests/form/molsysmt_MolecularMechanicsDict/test_versioned.py)
exercise explicit `format_version="1.0"` transport. The typed wrapper and
H5MSM share validation of settings, atom tables, saved atom maps and digests.
The tests recover both saved alternatives after editing the working values,
check named reports and missing values, and reject incompatible bindings on
retrieval. The existing 19-field flat projection remains the default from
native mechanics. Strict conversion rejects the loss of a saved collection.
The [form contract](forms_and_conversions.md#mechanical-parameters-and-complementary-forms)
distinguishes the file schema from the dictionary schema.

The [particle controls](../tests/native/test_particle_parameters.py)
cover distinct atom and particle axes, mass, charge, Lennard-Jones sigma
and epsilon, nonidentity maps and a charged extra particle. A synthetic
three-particle control compares potential energy and Cartesian forces in
OpenMM Reference after H5MSM and dictionary transport. The test constructs
the two isolated nonbonded systems explicitly. It qualifies the values
for that control only. General engine conversion remains open.

The [native pair controls](../tests/molecular_mechanics/test_native_non_bonded_pairs.py)
cover Lorentz-Berthelot and geometric mixing, direct pair replacements,
excluded pairs and a charged extra particle. The public pair inspector
accepts atom or particle requests. The native route needs no OpenMM
installation and preserves unknown coverage for old particle tables.
Two independent four-particle Reference controls compare energy and
Cartesian forces after typed dictionary and H5MSM transport. They cover
all six pairs in isolation without cutoffs or periodic corrections.
The [prepared peptide check](../tests/molecular_mechanics/test_non_bonded_pair_parameters.py)
copies the standard nonbonded terms of AceAlaNme onto a nonidentity map.
All 231 pair rows match the OpenMM query exactly, including 57 exclusions
and 41 modified exceptions. This test copies the terms explicitly.

The [bonded controls](../tests/native/test_bonded_terms.py) cover ordered
harmonic bonds, harmonic angles and periodic torsions. They reproduce
OpenMM Reference energy and Cartesian forces separately for each family
after typed dictionary and H5MSM transport. Unconstrained AceAlaNme uses
21 bonds, 36 angles and 42 torsions on a nonidentity map. All 42 carry
unknown kind because the compiled force lacks role labels. A separate
four-particle case covers repeated quartets, mixed spatial periodicity,
a charged extra particle and a labeled improper whose reordering changes
the energy. The controls reconstruct only those standard terms explicitly.

The [geometry controls](../tests/native/test_particle_geometry.py) check
distance constraints and ordered site definitions in the `@4` payload.
The [water controls](../tests/third_party/openmm/test_rigid_water.py)
exercise real TIP3P, TIP4P-Ew and TIP5P templates. Explicit rigid water
checks the O–H and H–H targets even for groups named `WAT`. The
[site transfer checks](#transferring-mapped-virtual-sites) now exercise
the public bridge on single waters and interacting pairs.

### Building and repairing peptide planes

**Observed on 16 December 2026.** After `46de983b8` the ordinary template
builder was correct for AceAlaNme, but three other paths made their
own choices about the same plane. In particular, an angle around the
N–CA or CA–C bond cannot determine the omega dihedral about C–N.

- ACE used the first backbone C even with an observed N–H. NME used
  the last backbone N, ignored the carbonyl O and put its methyl on
  the CA side. Hydrogen placement on NME used tetrahedral geometry.
- Native hydrogen repair collected the preceding carbon but counted
  only intra-group heavy neighbors when choosing the geometry. Both
  caps and ordinary groups now use the same parent loop and include the
  inter-group bond. Removing and rebuilding H in ACE–ALA–GLY–NME changed
  the three C–N–H angles from the old repair's 106.56° to 119.57°.
- The proline builder could rotate a whole ring out of the peptide
  plane to increase heavy-atom separation. The starting omega of AP
  was 139.25° and that of PP was 145.57°. Both are now 180°, matching
  independent LEaP construction to 0.001°. Rigid alignment of CA and
  CD around N preserves the complete template ring. No orientation
  search is needed for this case.

The [native placement rules](BUILD_ECOSYSTEM.md#buildadd_missing_terminal_cappings)
now use the external bisector for the missing direction of a trigonal
center. The new methyl lies across the peptide link from CA. A missing
N-bound H leaves one free orientation. Record the extended phi assumption.
Reject incompatible terminal atoms and undefined planes. Existing
coordinates remain fixed. Inspect the [Recorda evidence](recorda_provenance.md#checking-terminal-completion)
and screen for contacts with the environment. The builder assumes trans
for **new** links and does not convert an observed cis peptide to trans.

**Withheld positions.** Take groups 1 through 34 inclusive of the
bundled `1vii.pdb`. Attach both caps using the [public example](../docs/content/user/cookbook/applying_chemical_templates.md#retaining-reconstruction-evidence).
Measure the resulting junctions without minimization.

| Quantity | At `46de983b8` | After the correction |
| --- | ---: | ---: |
| ACE C–N–H (degrees) | 53.82 | 120.22 |
| O–C–N of the NME link (degrees) | 18.06 | 119.51 |
| NME C–N–H (degrees) | 106.78 | 120.00 |
| NME omega (degrees) | 0 | 180 |
| Carbonyl O to NME N (nm) | 0.04151 | 0.22005 |

[The regression](../tests/build/add_missing_terminal_cappings/test_cap_geometry.py)
keeps the 556 original atoms in both structures, rotates and translates
the second one and checks every generated position. ACE C and NME N
are within 0.00343 and 0.00484 nm of the withheld C and N. Repeating
on the 30 overlapping five-group fragments starting at indices 1 to 30
gave median errors 0.00305 and 0.00545 nm and maxima 0.00482 and
0.00932 nm. These are local controls on one protein. The
[missing-template limitation](#placing-the-amide-nitrogen) remains.

**Side chains.** Orienting the rings exposed a 0.0924 nm contact
between VAL HG23 and PRO HD2 in ACE–ALA–VAL–PRO–NME. A heavy-atom
minimum of 0.2214 nm hid it. Among orientations with equal heavy-atom
clearance, the native search now uses all pairs across the rotating
bond, excluding direct bonds. Stop resolving a tie once the closest
such pair reaches 0.12 nm. Measuring only across this cut allows
independent contacts to improve even when another pair is just as
close elsewhere, as in GRKFRRKFKK. The peptide plane stays fixed.

With the same planar placement, switching from heavy-only scoring to
this tie rule raised the first example's minimum to 0.1545 nm and
the second's from 0.0768 to 0.1289 nm. In the [40 ten-residue sequences](../tests/build/build_peptide/test_build_peptide_molsysmt_MolSys.py)
from seed 20260216, 28 had a pair below 0.12 nm before the tie rule
and none did afterwards. The smallest heavy-atom distance increased
from 0.167 to 0.202 nm. This coarse screen does not replace a steric
assessment, parameter validation or minimization.

The change also altered the starting conformations of two side-chain
tests. Keep the [conflicting valine](../tests/build/add_missing_heavy_atoms/test_add_missing_heavy_atoms_parity.py)
at a specified N–CA–CB–CG1 torsion of 60° and the [partial proline](../tests/build/add_missing_heavy_atoms/test_side_chain_rotamers.py)
at a preceding C–N–CA–CB torsion of 142.5° after removing CG and CD.
The first still rejects the inconsistent fit and the second still
rejects the exo candidate before choosing endo. The new starting
proline with the same two missing atoms accepts the exo candidate.

Four mutation checks had depended on the old starting phi of AceValNme.
[Use a fixed phi](../tests/build/mutate/test_mutation_report.py)
of −65° to exercise successful ring closure. At −180° with a fixed
backbone the mutation correctly reports incomplete reconstruction
and leaves CB, CG and CD missing. The [worked mutation](../docs/content/user/tools/build/mutate.ipynb)
now sets the angle on the synthetic input.

**Local checks at `05d119d6e`.** Repeat the construction selection with
the development tools and [LEaP setup](#comparing-ff14sb-with-parmed).
Run from Bash in a fresh temporary workspace as for the [mechanics
regression](#repeating-the-mechanics-regression).

```bash
python -B -m pytest --receptor=llm --tb=short --doctest-modules \
    -m "peptide_parity or (not network and not heavy)" \
    tests/build/mutate tests/documentation/test_mutation_examples.py \
    tests/build/add_missing_terminal_cappings/test_{cap_geometry,add_missing_terminal_cappings}.py \
    tests/build/build_peptide tests/build/test_native_placers.py \
    tests/build/add_missing_hydrogens/test_add_missing_hydrogens_engine_MolSysMT.py \
    tests/build/add_missing_heavy_atoms/test_{side_chain_rotamers,add_missing_heavy_atoms_parity}.py \
    tests/third_party/openmm/test_particle_transfer.py tests/scientific_truth/external/ambertools \
    molsysmt/build/{add_missing_hydrogens,build_peptide,add_missing_terminal_cappings}.py \
    tests/documentation/test_peptide_synthesis_course.py devtools/tests/test_static_view_transparency.py
```

The selection passed 538 tests with 117 warnings, including discarded
attributes, unresolved groups and short contacts in other inputs.
Review models built before `be43509b5` and reconstruct affected ends
from the source. Loading a system leaves observed coordinates alone.
The [four regenerated scenes](notebook_compilation_and_visualization.md)
include the capped course peptide. A separate 279-test selection passed
with 77 warnings after restoring `return_recorda` on the MolSysViewer
[peptide](../tests/molsysviewer_molsysmt/test_build_sequence_tools.py)
and [solvent](../tests/molsysviewer_molsysmt/test_solvation_tools.py)
methods in `9a6b97194`. The checks reopen both native operations and
verify that the original scene is unchanged.

### Placing the amide nitrogen

**Observed on 16 December 2026.** Comparing the same three AceAlaNme
poses across parameter sources exposed a separate construction defect.
In `8d28d8cd3` the two C–N–H angles in the native starting coordinates
were 52.30° and 21.69°. Together they contributed about 908 kJ/mol to
the ff14SB angular energy of 972.68 kJ/mol. Both parameter sources
reproduced that high energy. Agreement at a fixed pose can coexist
with a physically implausible pose. Recheck earlier starting coordinates
and repeat geometry-dependent measurements on corrected models.

The previous placement translated each incoming N to the requested
C–N distance and optimized heavy contacts. Rotating about C–N leaves
the C–N–H angle unchanged and the subsequent tilt could distort the
amide. The [native builder](../molsysmt/build/build_peptide.py) now
uses a common carbonyl direction for amino acids and ACE. At a
template N with two neighbors including H, align the external bisector
of the two unit directions toward the preceding C. Align their difference
in the carbonyl plane, with the carbon substituent on the O side. The
two right-handed frames define a proper rotation of the complete group.
Keep this plane fixed during clash relief. At this checkpoint proline
retained the ring search, now [superseded](#building-and-repairing-peptide-planes).
An absent template does not qualify for this rule.

The [geometry and journal tests](../tests/build/build_peptide/test_amide_geometry.py)
exercise ordinary, capped and proline-containing sequences and inspect
the actual [construction method](recorda_provenance.md#checking-peptide-construction).
The two corrected angles are 120.85°, retaining the template H–N–C
angle of 118.30°. LEaP places C–N–H at about 120° and C–N–C at 121.9°.
The native angular energy is 5.55 kJ/mol at the starting pose, without
minimization. In the forty seeded ten-residue cases the smallest
nonbonded heavy-atom distance changed from 0.155 to 0.167 nm. This
sample cannot establish clash freedom. When tests remove the template
database, CYM, GLH, HIP and LYN cases still produce warnings for 0.068
or 0.080 nm contacts, reproduced independently on the preceding revision.

### Counting particle pairs in native partitions

**Decision on 19 December 2026, starting at `679cd5325`.** Keep the
[public partition query](../molsysmt/molecular_mechanics/get_non_bonded_partition_energies.py)
and one blocked sum. Resolve a MolSys, one structure and an explicit
potential through the [shared checks](../molsysmt/_private/particle_evaluation.py).
Use the [native report](forms_and_conversions.md#mechanical-particle-tables)
for the particle counts and oriented exceptions. A complete pair table
and site rules suffice. The native calculation runs without OpenMM.
The [Recorda contract](recorda_provenance.md) distinguishes the supplied
atom positions from the evaluated particle positions. Existing automatic
construction, prepared reports and live Context queries keep their
contracts. See the [worked example](../docs/content/user/cookbook/delivering_coordinates.md#counting-particle-pairs-between-waters).

**Checks.** Repeat the [16 water cases](#assigning-virtual-sites-to-nonbonded-selections)
using the public query with `particle_parameters`, `non_bonded_method="no cutoff"`
and `return_cell_coverage=True`. Pass the six atoms in the same order.
Use `_literal` only for the independent answer. The largest absolute
difference was 1.71e−13 kJ/mol for the particle sum and 2.07e−13 kJ/mol
for OpenMM Reference masks. The [methanol controls](../tests/third_party/openff/test_solvated_methanol.py)
check both solute–water cells after H5MSM transport. The
[permuted peptide](../tests/molecular_mechanics/test_non_bonded_partition_energies.py)
compares each term, count and exception on 35 crossed pairs. Eight
prepared reports and their Recorda outputs matched the starting
revision by digest across NoCutoff, CutoffNonPeriodic, PME and a
singular geometry, with and without cell coverage.

**Cancellation check.** Use the [alternating charge lattice](../tests/molecular_mechanics/test_native_partition_energies.py)
with 320 particles per side and 102,400 crossed pairs. The absolute
pair energies sum to 1,676,223 kJ/mol while the signed sum is
−529.12004047 kJ/mol. Compare every cell with `math.fsum` of the
individual Coulomb plus 12–6 terms. To check OpenMM, supply empty
bonded families and constraints, use the same atoms and call
`get_non_bonded_potential_energy` on Reference. The largest absolute
differences in kJ/mol were as follows.

| Equal partitions per axis | Direct | Reference masks |
| ---: | ---: | ---: |
| 1 | 3.52e−12 | 1.18e−8 |
| 2 | 1.43e−12 | 2.89e−9 |
| 4 | 1.51e−12 | 3.42e−10 |
| 8 | 1.38e−12 | 7.07e−11 |

Both calculations satisfied the report tolerance. This synthetic
case tests cancellation and block boundaries. It does not establish
performance or accuracy for a particular solvent or device.

**Limit.** The [geometry controls](../tests/molecular_mechanics/test_native_partition_energies.py)
cover reordered and dependent sites. Normalizing only the first arm
of a local frame left a nonzero floating-point cross product for
`[1, 3, 5]` and `[3, 9, 15]`. Both directions now enter the test at
unit length. A transverse displacement in that case gives
`undefined_virtual_site_direction`. Axial offsets remain defined.
The native method excludes periodic and cutoff interactions.

**Reproduction.** Extend the [nonbonded selection run](#assigning-virtual-sites-to-nonbonded-selections)
with these paths under the same CPU and pytest-receptor settings.

```text
tests/molecular_mechanics/test_native_partition_energies.py
molsysmt/molecular_mechanics/get_non_bonded_partition_energies.py
molsysmt/molecular_mechanics/get_non_bonded_pair_parameters.py
tests/third_party/openmm/test_verify_parameterized_system.py
```

The Linux Python 3.14 development run passed 1,867 tests in 371.17 s.
The 107 warnings covered 80 unused working assignments and 27 legacy
H5MSM reads. After adding the collinearity and cancellation controls,
a focused rerun passed 77 tests in 16.33 s, with five unused assignment
warnings. To repeat the focused run use the new native test module,
both doctest files, `tests/native/test_particle_geometry.py`,
`tests/molecular_mechanics/test_virtual_site_evaluation.py` and the
three nodes below. The two selections overlap.

```text
tests/molecular_mechanics/test_non_bonded_partition_energies.py::test_native_peptide_matches_prepared_report_for_each_partition
tests/third_party/openff/test_water_sites.py::test_native_molecule_selections_and_live_particle_selections
tests/third_party/openff/test_solvated_methanol.py::test_native_queries_on_interleaved_solute_and_water
```

The 15 fast checks passed. The user examples ran locally. A focused
Sphinx build checked the API, tutorial, cookbook, two Foundations pages
and five course modules. The notebook code and stored outputs match
`679cd5325`. Full qualification remains deferred under
[Forgejo #49](https://git.uibcdf.org/MolI/molsysmt/issues/49).

### Assigning virtual sites to nonbonded selections

**Observation at `6d0ca29a6` on 18 December 2026.** Take the two rigid
poses in the [water controls](../tests/third_party/openff/test_water_sites.py).
Use the six native atoms in order `[3, 0, 4, 1, 5, 2]`. In a live
OpenMM 8.6.1 Reference Context, measure the interaction between waters
first with all particles and then with only O and H. The latter leaves
each water positively charged. Values below are in kJ/mol, rounded for
display. The original live selections were valid for the respective
particle subsets.

| SMIRNOFF water | Pose 1, complete | Pose 1, O and H | Pose 2, complete | Pose 2, O and H |
| --- | ---: | ---: | ---: | ---: |
| TIP4P-Ew | −1.367989 | 538.937431 | −2.802590 | 389.942610 |
| TIP4P-FB | −1.096193 | 542.306394 | −2.831188 | 392.359495 |
| OPC | −1.438786 | 896.389634 | −3.172912 | 651.965601 |
| TIP5P | 1.988126 | 113.538404 | −1.077026 | 82.128491 |

**Decision.** Apply the [membership rule](CORE_SPECIFICATION.md#parameterization-on-demand)
independently to each internal set, row or column in
[`get_non_bonded_potential_energy`](../molsysmt/molecular_mechanics/get_non_bonded_potential_energy.py).
Reuse the complete explicit potential, state checks, engine masks and
[Recorda profiles](recorda_provenance.md). The private
[partition helper](../molsysmt/molecular_mechanics/_particle_partitions.py)
indexes extra sites once and follows only the dependencies reached
by each set. An incomplete set fails before any subset calculation.
The [worked example](../docs/content/user/cookbook/delivering_coordinates.md#measuring-the-interaction-between-waters)
compares both native sources to a live TIP5P Context. The automatic
parameterization and storage defaults remain unchanged.

**Selection defects found during comparison.** In the original OpenFF
mixture, the atom getter returned three members of molecule 0 but the
selector returned none. Atom expansion required a group even for a
direct molecule assignment. It now shares the [stable membership resolver](../molsysmt/native/_atom_molecules.py)
with native queries. In a three-atom control, only atom 2 carried
formal charge in the saved state. The previous force selection
`formal_charge!=0` returned no rows because it read the reference
state. [Both measurements](../tests/molecular_mechanics/test_particle_evaluation.py)
now test expressions against the selected model's chemical state.

**Checks.** Sum Coulomb terms using the OFFXML charges and independently
constructed sites. Add the oxygen pair's 12–6 energy. For the O and H
subset only H–H electrostatic terms remain. Check the corresponding
live queries against each sum, and native water selections against the
complete sum. In [methanol and water](../tests/third_party/openff/test_solvated_methanol.py),
check each solute–water matrix entry after H5MSM readback against its
own Coulomb and mixed 12–6 sum. Both comparisons use absolute tolerance
1e−10 kJ/mol and zero relative tolerance on Reference. The tests include
both poses for all four models.

**Boundary.** The [prepared partition report](#nonbonded-queries) still
requires a bijective prepared map and declines virtual sites. Its cell
counts refer to prepared atom pairs.

**Pair inventory.** On a copy with the table assigned, give
[`get_non_bonded_pair_parameters`](../molsysmt/molecular_mechanics/get_non_bonded_pair_parameters.py)
the Cartesian product of atom sets `[1, 3, 5]` and `[0, 2, 4]`.
Repeat with `particle_pairs` and the two complete `_members(data)`
lists in the water control. All crossed pairs were ordinary.

| Axis | Pairs | Nonzero charge product | Nonzero epsilon | Both zero |
| --- | ---: | ---: | ---: | ---: |
| Atoms, all four models | 9 | 4 | 1 | 4 |
| Particles, TIP4P-Ew, TIP4P-FB and OPC | 16 | 9 | 1 | 6 |
| Particles, TIP5P | 25 | 16 | 1 | 8 |

A normal pair with two zero terms still counts as evaluated. Reserve
exclusions for explicit exceptions. A native report needs to retain
the requested atom partitions and identify the particle pairs used for
coverage, exceptions and summation.

**Numerical probe of the existing blocked sum.** For both poses in
each water model, pass the independent particle positions from
`_literal` to the [partition arithmetic](../molsysmt/molecular_mechanics/get_non_bonded_partition_energies.py).
Use the expanded particle rows and columns, an identity index vector
for `_crossed_exceptions`, the canonical charge, sigma and epsilon
columns and no cutoff. Repeat with two synthetic replacements. Exclude
particles 0 and 3, then halve the ordinary charge product of the last
site in each water as one pair. Both replacements have zero epsilon.
Subtract the oxygen pair energy and half the site pair energy from
the original analytical sum. Compare that result separately against
the blocked sum and the public masked query on Reference.

Over these 16 cases the largest absolute errors were 1.71e−13 and
2.07e−13 kJ/mol respectively. The edited TIP5P cell had 24 evaluated
pairs, including one modified pair, and one exclusion. The other edited
models had 15 evaluated pairs including one modification and one
exclusion outside the evaluated count. This probe used the private
arithmetic with independently supplied site positions. A supported
native report still needs an explicit source for those positions,
their evidence and a contract for its particle axis.

**Reproduction.** Use the [explicit potential checks](#evaluating-explicit-native-potentials)
and add these paths to the same pytest-receptor selection.

```text
tests/molecular_mechanics/get_non_bonded_potential_energy
tests/molecular_mechanics/test_non_bonded_partition_energies.py
tests/molecular_mechanics/test_non_bonded_pair_parameters.py
molsysmt/molecular_mechanics/get_non_bonded_potential_energy.py
tests/molsysviewer_molsysmt/test_nonbonded_energy_tools.py
tests/molsysviewer_molsysmt/test_mechanical_analysis_panel.py
tests/_private/test_topology_expansion.py
tests/native/test_atom_molecule_membership.py
tests/basic/select
molsysmt/basic/select.py
tests/form/file_h5msm/test_selected_hierarchy.py
tests/form/file_h5msm/test_modular_query_projection.py
tests/form/molsysmt_Topology/test_atom_membership_order.py
```

On Linux with Python 3.14, all 1,829 selected tests passed in 353.29 s.
The 94 warnings cover 67 unused assignments and 27 legacy H5MSM
reads. A failed partial selection publishes the bounded input axes
under the rejection only. The journal checks cover disabled capture
and a 33-row selection whose indices are replaced by counts and a
digest. The [selector fix](https://git.uibcdf.org/MolI/molsysmt/commit/d919d4d634f0a838ab7f37e40d105a5c0384c450)
is independent of the OpenMM adapter. The 15 fast gates passed.
Platform qualification under [Forgejo #49](https://git.uibcdf.org/MolI/molsysmt/issues/49)
remains deferred.

### Evaluating explicit native potentials

**Decision on 18 December 2026.** Use the existing energy and force
queries with an explicit source. The [native contract](CORE_SPECIFICATION.md#parameterization-on-demand)
keeps automatic construction separate. The [table selector](../molsysmt/native/_mechanical_parameter_sets.py)
also serves ParmEd export. The [OpenMM adapter](../molsysmt/third_party/openmm/_particle_evaluation.py)
reuses the particle compiler. The caller supplies the method separately.
No new model container or persisted execution state is involved.

**Observation at `70a160050`.** Automatic construction refused both
queries on the methanol and TIP5P MolSys with working partial charges
and a particle table. Adding a retrieved MolecularMechanics to the
composite input produced the same refusal. A live Context worked after
manual mapping. Leave that behavior intact. The explicit options
identify the potential without asking the automatic route to choose.

**Independent check.** The [analytic tests](../tests/molecular_mechanics/test_particle_evaluation.py)
map A, B and C to particles 3, 0 and 2. All positions lie on x at
0.1, 0.5 and 0.9 nm. Particle 1 is the weighted average of A and B
with weights 0.25 and 0.75. Its harmonic tether to C has length 0.2 nm
and stiffness 100 kJ/(mol nm²). At x = 0.4 nm for the site, the extension
is 0.3 nm, giving 4.5 kJ/mol. The three x forces in atom order are
7.5, 22.5 and −30 kJ/(mol nm). Moving C to 1.1 nm gives 12.5 kJ/mol and
forces of 12.5, 37.5 and −50 kJ/(mol nm). Both cases leave A and B
0.4 nm apart despite a 0.2 nm constraint. The tests also cover
decomposition, repeated atoms and structures, a nonreference saved
state, stale chemistry, unchanged live Contexts and [journal evidence](recorda_provenance.md).

The [four mixed potentials](#combining-smirnoff-solutes-and-water) use
two poses each. After reopening each parent from H5MSM, compare both
the detached table and the saved set with the combined Interchange
export on OpenMM Reference. Forces must return twelve atoms in native
order even with fourteen or sixteen particles. Compare energies to
1e−10 kJ/mol and Cartesian forces to 1e−9 kJ/(mol nm) with zero relative
tolerance. The [viewer test](../tests/molsysviewer_molsysmt/test_molecular_mechanics_tools.py)
uses AceAlaNme and checks both parameter sources without scene updates.
This check concerns the source checkout. The installed viewer and GPU
qualification remain separate.

**Reproduction.** Use the [mixed calculation environment and selection](#combining-smirnoff-solutes-and-water)
with the local MolSysViewer checkout and these additional paths.

```text
tests/molecular_mechanics/get_forces
tests/molecular_mechanics/get_potential_energy
tests/molecular_mechanics/test_particle_evaluation.py
tests/molecular_mechanics/test_query_recorda.py
tests/molecular_mechanics/test_platform_contract.py
tests/molecular_mechanics/test_virtual_site_evaluation.py
tests/molecular_mechanics/test_model_recipe.py
molsysmt/molecular_mechanics/get_forces.py
molsysmt/molecular_mechanics/get_potential_energy.py
tests/_private/argdigest/test_behavior_grouping_digesters.py
tests/_private/argdigest/test_threshold_and_force_digesters.py
tests/form/parmed_Structure/test_projection.py
tests/molsysviewer_molsysmt/test_molecular_mechanics_tools.py
devtools/tests/test_smoke_addon_test_command.py
devtools/tests/test_molsysviewer_tools_api_inventory.py
devtools/tests/test_native_viewer_integration.py
```

All 1,242 selected tests passed in 222.09 s. The 18 warnings identify
unused working assignments when an explicit model was chosen. The
[Forgejo #49](https://git.uibcdf.org/MolI/molsysmt/issues/49) platform matrix
and installed-package checks remain deferred.

### Combining SMIRNOFF solutes and water

**Decision on 18 December 2026.** The same [Interchange reader](forms_and_conversions.md#reading-openff-interchange-collections)
can transfer solute and water assignments together. Validate all four
valence collections against the original atom graph. Apply the water
site rules separately and extend only the exclusion graph. Record the
number of atoms with [each charge source](recorda_provenance.md#reading-an-interchange-potential).
The [recipe](../docs/content/user/cookbook/delivering_coordinates.md#checking-charge-sources-in-a-solute-and-water-mixture)
uses preset methanol charges and the OPC library assignments.

**Control.** In the [mixture tests](../tests/third_party/openff/test_solvated_methanol.py),
place methanol between two waters in the topology. Supply the synthetic
charges only for methanol. Interchange 0.5.5 warns about applying site
increments to preset charges. Require every site to use a water with
library charges. Read the global particle assignments by key, since the
charge iteration order differs from particle order. Permute the twelve
atoms with `[5, 10, 1, 2, 11, 4, 7, 3, 6, 8, 9, 0]`. The report compares
six available working charges. The reader checks all fourteen or sixteen
effective charges. Methanol has twelve exclusions and three scaled 1–4
pairs. The two waters add twelve or twenty exclusions. Intermolecular
pairs remain unscaled.

**Numerical comparison.** Use both [water poses](#transferring-smirnoff-water-sites)
and the corresponding [methanol poses](#comparing-openff-interchange-potentials),
translating methanol by (0.03, −0.36, 0.10) nm. Leave these coordinates
unprojected. Compare the combined export with `add_constrained_forces=True`
and the native builder after H5MSM and typed dictionary transport on
OpenMM 8.6.1 Reference. Both systems have ten constraints. Check the
methanol potential, water pair, water harmonic terms and all cross
interactions independently from the OFFXML values. The cross calculation
uses the solute half-minimum radii and the water oxygen sigma.

| Water | First energy (kJ/mol) | Second energy (kJ/mol) | Harmonic contribution from both waters (kJ/mol) |
| --- | ---: | ---: | ---: |
| TIP4P-Ew | 48.37054164 | 42.26342585 | 6.45165399 |
| TIP4P-FB | 48.45489539 | 42.23215051 | 6.45165399 |
| OPC | 141.61385992 | 135.11357827 | 99.94144679 |
| TIP5P | 51.37347493 | 43.88952156 | 6.45165399 |

The two exports agreed within 2.85e−14 kJ/mol. The independent energy
agreed within 4.3e−13 kJ/mol.
The largest Cartesian force difference between exports was below
9.1e−13 kJ/(mol nm). Parent forces agreed with central differences
(±1e−6 nm, recomputing sites) within 1.19e−6 kJ/(mol nm).

**Why the OPC offset matters.** The combined force field assigns two
O–H stretches and a bend even to a single rigid water. At the OPC target
distances they contribute 49.9707233934 kJ/mol. The default Interchange
export drops them. The dedicated OPC file has no such terms. This is a
difference in absolute potential energy under fixed geometry. It does
not establish a change in intermolecular interactions or an assessment
of solvent quality. The tests cover nonperiodic evaluations, without
integrating dynamics or assigning physical methanol charges.

**Live Context observation.** In a separate TIP5P probe with the
recovered table, set the twelve mapped positions for each pose in a
sixteen-particle OpenMM Context and call `computeVirtualSites()`. The
public energy query reproduced both values above. The full force query
returned sixteen rows. With `selection=table["atom_to_particle"]` it
returned twelve rows in native order. They agreed with the corresponding
Interchange export forces within 2.28e−13 kJ/(mol nm). The live positions
were unchanged. The Recorda outputs included `potential_energy`,
`force_model`, `force_axes` and `potential_forces`. This probe supplied
the Context and the map explicitly.

**Reproduction.** Repeat the [water site selection](#transferring-smirnoff-water-sites)
including the new test module in `tests/third_party/openff`. Load
`openff-2.3.0.offxml` (SHA-256
`7a0d7195a4b717e29fe14aa2cf1bc3203e87ce4aef9cc2ef10fb5145b7edcf63`)
before the listed water file in one Toolkit force field.
All 848 tests passed in 151.59 s with nine warnings for unused stored
OpenMM settings. All four mixtures also passed reading, Recorda capture
and transport with OpenMM, SimTK and ParmEd imports blocked. The
[Forgejo #49](https://git.uibcdf.org/MolI/molsysmt/issues/49) platform matrix
and installed-package checks remain deferred.

### Transferring SMIRNOFF water sites

**Decision on 18 December 2026.** Extend the [mapped reader](#mapping-an-interchange-potential)
to dedicated, nonperiodic rigid water potentials. Keep the same atom
permutation and the existing [native site representation](#transferring-mapped-virtual-sites).
The [water contract](forms_and_conversions.md#reading-openff-interchange-collections)
defines the scope. The [exercise](../docs/content/user/cookbook/delivering_coordinates.md#finding-the-missing-charge-in-a-water-dimer)
shows why the sum over atoms alone can be misleading.

**Two-water control.** The [tests](../tests/third_party/openff/test_water_sites.py)
permute the six atoms with `[3, 0, 4, 1, 5, 2]`. Interchange places the
sites after the atoms. Each dimer has four chemical bonds, six distance
targets and twelve degrees of freedom before removing overall motion.
TIP4P-Ew, TIP4P-FB and OPC have eight particles and twelve excluded
pairs. TIP5P has ten particles and twenty excluded pairs. The two
orientations per water reverse the normal. No extra chemical bond
or structure coordinate is required.

Use the [same environment](#comparing-openff-interchange-potentials)
and the following `openff-forcefields` 2026.11.0 inputs.

```text
09cf687cc60c0cdb34e01bfa9f24f8204ca9bb7915704f6b46a1255a506f4c8c  tip4p_ew-1.0.0.offxml
a2d850bac2731a039e682bd97b374fbfa1377e203a2cf014e1f6d60a985876d2  tip4p_fb-1.0.1.offxml
46bec4be05cb148e130ef3a78cca494da67d595e9abad6c671b8d73d2532c904  opc-1.0.2.offxml
4b6dae09d6ecc5017b5507a347f537f6b85bdc923a9de0c3aeaab154972d694e  tip5p-1.0.0.offxml
```

**Numerical check.** Recover each saved potential through H5MSM and
the typed dictionary. Put one water in the xy plane with the first
O–H bond on the x axis. Rotate the second by mapping (x, y, z) to
(z, x, y), then displace it by (0.31, 0.05, −0.08) or (0.42, 0, 0.02) nm.
Compare the combined Interchange export and the native builder on
OpenMM 8.6.1 Reference with no cutoff. In both poses the routes gave
identical energies and Cartesian forces. Independently place the sites
using the bisector and normal. Sum the intermolecular Coulomb terms
and the O–O 12–6 term from the literal OFFXML constants. The largest
absolute deviation was 2.07e−13 kJ/mol. Both position checks passed
within 1e−14 nm.

| Model | First energy (kJ/mol) | Second energy (kJ/mol) | Largest parent force component error against finite differences (kJ/(mol nm)) |
| --- | ---: | ---: | ---: |
| TIP4P-Ew | −1.36798937 | −2.80258988 | 1.21e−7 |
| TIP4P-FB | −1.09619297 | −2.83118765 | 9.52e−8 |
| OPC | −1.43878646 | −3.17291245 | 2.35e−7 |
| TIP5P | 1.98812551 | −1.07702555 | 2.51e−8 |

The central differences displace one parent coordinate by ±1e−6 nm
and recompute all sites without projecting distances. They check the
potential derivative and force redistribution. This leaves constraint
forces during integration and periodic water outside the comparison.

**Charge units.** In a fresh TIP4P-Ew assignment, converting the
`charge_increments` quantity in place to coulombs before reading the
effective charges made Interchange 0.5.5 report about 8.40e−20 elementary
charges per H while retaining −1.04844 on the site. The same per-particle
check as for [preset charges](#checking-interchange-charge-units) catches
this case. See the [Recorda fields](recorda_provenance.md#reading-an-interchange-potential).

**Reproduction.** Add `tests/third_party/openff` to the
[distance constraint selection](#transferring-smirnoff-distance-constraints).
All 830 selected tests passed in 140.98 s with nine warnings about unused
stored OpenMM settings. The three OpenFF recipes and transport of the four
water models also ran with OpenMM, SimTK and ParmEd imports blocked.
The [Forgejo #49](https://git.uibcdf.org/MolI/molsysmt/issues/49) platform
matrix and installed-package checks remain deferred.

### Transferring SMIRNOFF distance constraints

**Implemented on 18 December 2026 under [#762](https://git.uibcdf.org/MolI/molsysmt/issues/762).**
The [Interchange reader](../molsysmt/third_party/openff/_interchange.py)
now keeps assigned distances and all harmonic terms. Use the
[transfer contract](forms_and_conversions.md#reading-openff-interchange-collections)
and [Recorda fields](recorda_provenance.md#reading-an-interchange-potential)
when comparing models. The [mapped transfer](#mapping-an-interchange-potential)
still requires a complete atom permutation. The native schema and OpenMM
builder already represent both families independently.

**Why retain both?** The [methanol result](#checking-constrained-smirnoff-exports)
depends on coincident targets and equilibrium lengths. The
[rigid water exercise](../docs/content/user/cookbook/delivering_coordinates.md#checking-the-energy-of-rigid-water)
uses the same `openff-2.3.0.offxml` file with preset charges
(−0.834, 0.417, 0.417) e in O, H, H order. The two O–H targets of
0.09572 nm and H–H target of 0.15139006545247014 nm fix a 104.52°
angle. The equilibrium O–H length is 0.09711625418245 nm and the
equilibrium angle is 108.6776125931°. Evaluating the literal OFFXML
parameters on the exact triangle gives 0.93094051 kJ/mol for the two
stretches and 2.29488648 kJ/mol for the bend. The default Interchange
0.5.5 OpenMM export omits all three terms.

**Observed on OpenMM 8.6.1 Reference.** The [tests](../tests/third_party/test_openff_interchange.py)
construct the target triangle analytically and a second, distorted pose.
After permutation, H5MSM and typed dictionary recovery, the native
builder reproduces the full export (`add_constrained_forces=True`)
at both poses. The full energies are 3.22582699 and 6.62110291 kJ/mol.
The default export gives zero for both. At the target geometry the
largest Cartesian force component is about 806.85 kJ/(mol nm), with
zero net force and torque to numerical precision. These are gradients
of the potential before applying constraint forces.

The two-water test interleaves native atoms and translates the second
triangle by (0.33, 0.06, 0.08) and (0.50, 0.06, 0.08) nm. The default
energies are −8.98224544 and −1.81618573 kJ/mol. Both full energies
increase by 6.45165399 kJ/mol, preserving the energy difference between
the poses. The largest Cartesian component difference between the two
full routes was 1.14e−13 kJ/(mol nm). Central differences of the full
potential at a displacement of 1e−6 nm agreed within 4.17e−7 kJ/(mol nm).
These observations do not establish equivalence of integration protocols.

**Reproduction.** Use the [comparison environment and command](#comparing-openff-interchange-potentials)
with both constrained and unconstrained OFFXML files and these five
additional paths.

```text
tests/basic/test_permute_atoms.py
molsysmt/third_party/openff/get_particle_parameters.py
tests/third_party/openmm/test_rigid_water.py
molsysmt/third_party/openmm/get_particle_parameters.py
molsysmt/third_party/openmm/build_system_from_particle_parameters.py
```

All 806 selected tests passed in 128.72 s with nine warnings about
unused stored OpenMM settings. Both OpenFF recipes and the rigid water
H5MSM and dictionary transfer ran with OpenMM, SimTK and ParmEd imports
blocked. The [Forgejo #49](https://git.uibcdf.org/MolI/molsysmt/issues/49)
platform matrix and installed-package checks remain deferred.

### Mapping an Interchange potential

**Implemented on 18 December 2026.** The experimental
[OpenFF reader](../molsysmt/third_party/openff/get_particle_parameters.py)
accepts a MolSys, a populated Interchange and an explicit bijection.
The [contract](forms_and_conversions.md#reading-openff-interchange-collections)
keeps chemical validation, parameter transfer and engine execution separate.
The [exercise](../docs/content/user/cookbook/delivering_coordinates.md#mapping-an-openff-potential)
shows optional saving and [Recorda inspection](recorda_provenance.md#reading-an-interchange-potential).

The [controls](../tests/third_party/test_openff_interchange.py) apply the
methanol permutation both before reading and after assignment. Each
route saves a set, reopens H5MSM and a typed dictionary, then compares
energies and mapped forces at both poses against the provider export
and the [independent calculation](#comparing-openff-interchange-potentials).
Swapping only two equivalent methyl hydrogens preserves the graph but
changes the map and particle digests. Two working partial charges then
differ. Neither input changes. Repeated methanols can exchange places
as complete molecules. Splitting them across the map fails.

Other refusals cover ethanol versus dimethyl ether with aligned
elements, opposite R/S and E/Z declarations, partial connectivity and
formal charge edits that preserve the total. The controls also cover
selecting a second chemical state and counting only available working
charges. The transfer cannot establish the identity of symmetry-related
atoms or the provenance of the original charge assignment.

**Reproduction.** At [`993a8ae99`](https://git.uibcdf.org/MolI/molsysmt/src/commit/993a8ae9918581039577bb1b99767cdc31e0a703),
repeat the [comparison command](#comparing-openff-interchange-potentials)
with the following two additional paths. The dependency contract file
already in that command now tests the public reader with the provider
unavailable.

```text
tests/basic/test_permute_atoms.py
molsysmt/third_party/openff/get_particle_parameters.py
```

**Observed locally.** All 783 selected tests passed in 112.51 s with
seven warnings about unused stored settings during OpenMM construction.
The example also ran with OpenMM, SimTK and ParmEd imports blocked.
Reopening the native input through H5MSM gave the same particle digest.
In a separate interpreter without Interchange, Toolkit conversion still
worked and the reader identified the Conda package on use. Focused Sphinx
checks resolved the new course, foundation, recipe, tutorial and API
links. The 15 fast checks passed. The [Forgejo #49](https://git.uibcdf.org/MolI/molsysmt/issues/49)
matrix and installed-package qualification remain deferred.

### Checking constrained SMIRNOFF exports

**Observed on 18 December 2026.** The [methanol control](../tests/third_party/test_openff_interchange.py)
compares two exports of one Interchange 0.5.5 assignment under
`openff-2.3.0.offxml` (SHA-256
`7a0d7195a4b717e29fe14aa2cf1bc3203e87ce4aef9cc2ef10fb5145b7edcf63`).
Use the [same environment](#comparing-openff-interchange-potentials) with
OpenMM 8.6.1 Reference. Repeat the command below and verify that the
optional test runs.

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -p pytest_receptor.plugin \
    -p no:cacheprovider --receptor=llm --tb=short -rs \
    tests/third_party/test_openff_interchange.py -k constrained_export
```

The assigned collections contain five harmonic bonds and four constraints.
Both OpenMM exports contain the three C–H constraints at 0.1092445809108 nm
and one O–H constraint at 0.09711625418245 nm. The default export keeps
only the C–O bond potential. Setting `add_constrained_forces=True` keeps all
five. Both exports retain seven harmonic angles.

| Geometry | Default energy (kJ/mol) | All terms (kJ/mol) | Largest absolute force difference (kJ/(mol nm)) |
| --- | ---: | ---: | ---: |
| First methanol pose as supplied | 44.8067793532 | 45.4433854102 | 718.365 |
| After `Context.applyConstraints(1e-12)` | 44.6543092568 | 44.6543092568 | 1.902e−8 |

The four omitted harmonic energies sum to 0.6366060570 kJ/mol at the
supplied coordinates. The largest distance residual after projection
was below 7e−14 nm. Here each target equals its equilibrium length.
This explains the agreement at the projected geometry. The force
comparison uses potential gradients at fixed positions. It does not
measure constraint reaction forces or integration accuracy.

**Follow-up.** The observed cancellation in methanol depends on the
targets equalling the equilibrium lengths. See the [rigid water counterexample](#transferring-smirnoff-distance-constraints)
and the resulting transfer policy.

### Comparing OpenFF Interchange potentials

**Internal experiment, 18 December 2026.** At [`3e4856e12`](https://git.uibcdf.org/MolI/molsysmt/src/commit/3e4856e123100a22ab74325a1b34bcce6509128a) the
[reader](../molsysmt/third_party/openff/_interchange.py) reads the live
collections directly. The [contract](forms_and_conversions.md#reading-openff-interchange-collections)
limits this comparison to explicit preset charges and unconstrained,
nonperiodic SMIRNOFF parameters. Keep OpenFF Toolkit chemistry separate
from the potential. The [controls](../tests/third_party/test_openff_interchange.py)
use the [mapped methanol](#checking-psf-assignments-and-metadata),
acetamide, cyclopropane and a methanol–formaldehyde pair.

**Why read the collections?** Interchange 0.5.5 writes a center-of-mass
motion remover and a switching flag into its combined OpenMM export.
OpenMM Reference ignores switching with `NoCutoff`. Motion removal affects
dynamics. Neither changes the potential evaluated here. A compiled
periodic torsion also lacks the role label available in the collection.
Keep the [OpenMM transfer](forms_and_conversions.md#transferring-an-openmm-potential)
checks intact. Use the provider export as an independent route to the
same evaluator. The direct reader also worked when OpenMM, SimTK and
ParmEd imports were blocked, including H5MSM and dictionary transport.

**Numerical comparison.** With Toolkit 0.19.1, Units 0.4.0,
Interchange 0.5.5, OpenMM 8.6.1 Reference and
`openff_unconstrained-2.3.0.offxml` from `openff-forcefields` 2026.11.0
(SHA-256 `65b926cf38ae4bc2f6f9cac907c3cadba154cc84988dd10ab2c3895aaf2dd995`),
compare against `to_openmm_system(combine_nonbonded_forces=True)`.
The native route compiles the detached table with
`build_system_from_particle_parameters`. The methanol regression
permutes the six atoms before saving a parameter set, clearing the
working table and recovering the set through H5MSM and a typed
dictionary. Place particles and compare forces in the corresponding
atom order.

| Test system | Poses | Maximum absolute energy difference (kJ/mol) | Maximum absolute Cartesian force difference (kJ/(mol nm)) |
| --- | ---: | ---: | ---: |
| Methanol | 2 | 7.11e−15 | 1.14e−13 |
| Acetamide | 1 | 1.42e−14 | 5.12e−13 |
| Methanol and formaldehyde | 2 | 0 | 4.55e−13 |

The two methanol energies were 45.4433854102 and 39.5666828702 kJ/mol.
The separate `_methanol_reference` calculation uses the literal OFFXML
constants, projected H–C–O–H angles, three amplitudes divided by three,
the two hydrogen half-minimum radii and three scaled H–H pairs. Its
five-point energy derivative with step 1e−5 nm agreed with forces within
8.54e−10 kJ/(mol nm). This checks the conventions independently of both
exporters. Synthetic charges distinguish methyl hydrogens. The comparison
does not assess their chemical suitability or validate a charge model.

Acetamide supplies 20 proper Fourier terms on ten paths and six ordered
impropers. Cyclopropane checks a shorter ring path overriding a torsion
endpoint pair. The combined system has 21 intramolecular exceptions
and 24 ordinary cross pairs. The native block carries neither a force
field definition nor a binding to an arbitrary external MolSys.

**Reproduction.** Use the [local environment and LEaP setup](#checking-parmed-structural-projections)
with the [optional Interchange provider](dependency_contract_audit.md#conda-only-optional-providers)
and the versions above. Verify the imported checkout in `MolI_dev@3.14`,
use isolated caches, clear `PYTEST_ADDOPTS`, disable GPU access and set
the [thread limits](#repeating-the-mechanics-regression). Run the following
from the repository root.

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -p pytest_receptor.plugin \
    -p no:cacheprovider --receptor=llm --tb=short -rs -m 'not heavy and not network' \
    tests/third_party/test_openff_interchange.py \
    tests/third_party/openmm/test_particle_transfer.py \
    tests/third_party/parmed \
    tests/form/openff_Molecule \
    tests/form/openff_Topology \
    tests/form/rdkit_Mol/test_openff_bridge.py \
    tests/test_openff_dependency_contract.py \
    devtools/tests/test_audit_dependency_contract.py \
    tests/native/test_particle_parameters.py \
    tests/native/test_bonded_terms.py \
    tests/native/test_particle_geometry.py \
    tests/native/test_mechanical_parameter_sets.py \
    tests/form/molsysmt_MolecularMechanics \
    tests/form/molsysmt_MolecularMechanicsDict \
    tests/form/file_h5msm/test_saved_parameter_sets.py \
    tests/form/file_h5msm/test_mechanics_interchange.py \
    tests/form/file_h5msm/test_mechanics_layer.py \
    tests/molecular_mechanics/test_native_non_bonded_pairs.py \
    tests/molecular_mechanics/test_check_particle_charge.py \
    tests/scientific_truth/molecular_mechanics
```

**Observed locally.** All 715 selected tests passed in 97.49 s,
including 24 Interchange controls. Seven warnings concerned unused
mechanical settings in OpenMM construction. With Interchange absent,
the module still imported and DepDigest identified the optional
`openff-interchange-base` package on use. For the permuted methanol,
the reopened OpenMM build journal reported six particles, 15 exceptions
and three proper terms. The particle digest matched the saved values
and their map. The [Forgejo #49](https://git.uibcdf.org/MolI/molsysmt/issues/49)
Linux matrix remains in the nightly backlog. Installed-package checks
and release qualification remain deferred.

**Follow-up.** The Interchange topology is a distinct subclass whose
position methods reject access. The [public transfer](#mapping-an-interchange-potential)
projects its chemistry without asking for positions. Ordinary molecule
conversion still leaves the particle table absent.

### Checking Interchange charge units

**Observed with Interchange 0.5.5.** The Toolkit molecule setter
rejects charges in coulombs. Editing the potential dictionary directly
can bypass that protection. After converting the same physical values
to coulombs, the SMIRNOFF electrostatics collection adds the numerical
magnitudes as elementary charges. Its OpenMM export then receives
different values. This reproducer uses the provider alone.

```python
import numpy as np
from openff.toolkit import ForceField, Molecule
from openff.units import unit
import openmm as mm

mol = Molecule.from_smiles("CO")
mol.partial_charges = np.array([0.05, -0.63, 0.06, 0.05, 0.07, 0.40]) * unit.elementary_charge
ff = ForceField("openff_unconstrained-2.3.0.offxml")
ic = ff.create_interchange(mol.to_topology(), charge_from_molecules=[mol])
electrostatics = ic["Electrostatics"]
for target in [unit.elementary_charge, unit.coulomb]:
    for potential in electrostatics.potentials.values():
        p = potential.parameters
        p["charge"] = p["charge"].to(target)
    system = ic.to_openmm_system(combine_nonbonded_forces=True)
    nb = next(f for f in system.getForces() if isinstance(f, mm.NonbondedForce))
    print(target, nb.getParticleParameters(0)[0])
```

The first result was 0.05 e. The second was 8.01088317e−21 e. On
the mapped methanol above, the net charge stayed within 1e−14 e of
zero but the first energy fell to 11.65424767 kJ/mol. The maximum
change in a Cartesian force component was 122.17 kJ/(mol nm). The
[per-atom check](../tests/third_party/test_openff_interchange.py)
compares the explicit quantities and effective charges before transfer.
It accepts consistent charge edits and rejects discrepancies without
rewriting the provider. Retain the original quantities and units when
examining an edited model. This observation is specific to direct edits
in the tested version.

### Checking PSF assignments and metadata

**Implemented on 17 December 2026.** The [PSF changes](https://git.uibcdf.org/MolI/molsysmt/src/commit/0b611cf7fbc211f1ed009451d82d8306b19c4d62)
and [metadata changes](https://git.uibcdf.org/MolI/molsysmt/src/commit/5606e1142f301d4fc4d0a2c6567d528326b81e99)
address two sources of divergence in [#762](https://git.uibcdf.org/MolI/molsysmt/issues/762).

**Reading assignments.** At `8a3fa334f`, importing the parsed OpenMM
object through its topology discarded the PSF partial charges and
force-field labels. The [reader](../molsysmt/form/openmm_CharmmPsfFile/_projection.py)
now serves both the path and the parsed object. It reads the current
assignments into MolecularMechanics and the explicit covalent graph into
ChemicalStates. An empty graph stays empty. The [PSF controls](../tests/form/file_psf/test_contract.py)
compare selected and repeated atoms, zero charges, H5MSM recovery and
[Recorda output](recorda_provenance.md#reading-pdb-and-mol2-projections).
A joint query for IDs, charges and labels at fixed indices parses the PSF
once. The next call sees an edit to the file.

**Writing and recovery.** A bare native or OpenMM topology lacks both
working columns. The [writing contract](forms_and_conversions.md#writing-parmed-files)
rejects those two routes before creating a file. The MolSys writer and
preflight share the selected inventory. On reading into MolSys, preflight
reports the loss of particle masses and strict mode rejects the conversion.
Rebuilding the carbon test atom from MolSys changed 13.0034 Da to the
ParmEd reference mass of 12.0107 Da. The [caffeine example](../docs/content/user/cookbook/delivering_coordinates.md#reopening-three-parmed-exports)
also shows how OpenMM 8.6.1 normalizes type labels. Keep the source or
copy the complete file for custom masses, original tokens and higher-order
term lists. The report does not enumerate each spelling change or omitted
interaction.

**Metadata ownership.** The [typed dictionary](../molsysmt/native/molecular_mechanics_dict.py)
uses the [mechanics payload](../molsysmt/_private/mechanics_payload.py)
to check reports for working and saved parameters. H5MSM and the
dictionary share a [declarative encoder](../molsysmt/_private/declarative_metadata.py).
Only H5MSM creates and reads datasets. The [paired tests](../tests/form/molsysmt_MolecularMechanicsDict/test_versioned.py)
check exact large integers, Unicode, NumPy types, independent arrays
and rejected values. Comparing a working assignment and a two-set
example against `0b611cf7f` gave byte-identical manifests and arrays.
The schema and units are unchanged.

**Local replay.** Use `MolI_dev@3.14` with OpenMM 8.6.1, ParmEd 4.3.1
and the [LEaP setup](#checking-parmed-structural-projections).
Verify the imported checkout, use one CPU thread and disable GPU access.
Combine the [ParmEd file selection](#reopening-parmed-files) and the
[mechanics regression](#repeating-the-mechanics-regression), listing
`tests/basic/test_get_conversion_report.py` once. Append these paths
to the same pytest-receptor invocation.

```bash
tests/basic/convert/one_to_one/test_convert_from_file_psf.py \
tests/basic/convert/mult_to_one/test_convert_mult_to_molsysmt_MolSys.py::test_convert_file_psf_and_file_dcd_to_molsysmt_MolSys \
tests/basic/get/test_tier1_attribute_pipes.py \
tests/form/openmm_CharmmCrdFile/test_contract.py \
tests/_private/test_conversion_fidelity_audit.py \
devtools/tests/test_audit_conversion_execution.py \
tests/form/openff_Molecule tests/form/openff_Topology \
tests/form/rdkit_Mol/test_openff_bridge.py tests/test_openff_dependency_contract.py \
tests/form/file_h5msm/test_{mechanics_presence,mechanics_layer}.py \
tests/documentation/test_{native_topology_tutorial,native_form_references,openmm_form_references,file_form_references}.py
```

**Observed locally.** The [conversion inventory](conversion_execution.md#psf-execution)
for `resident-files-v33` has 588 declared edges, 370 planned for
execution and 218 pending. The PSF selection exercises ten additional
routes directly and through the public API. The POPC membrane control
covers 78,974 atoms, with five structures when paired with DCD.
With product code at `5606e1142` and the accompanying spelling and
documentation checks, 2,656 tests passed in 291.79 s. Four skipped
because PyTraj was absent. Seven warnings covered dropped atom
assignments (3), unused mechanical settings, legacy H5MSM, a pandas
deprecation and an implausible PDB cell. All 42 docstring examples in
the changed modules and the caffeine exercise passed separately.
Only Markdown sources changed in the twelve notebooks.
The [Forgejo #49](https://git.uibcdf.org/MolI/molsysmt/issues/49) Linux
matrix remains pending for this development batch. Keep it in the
nightly backlog until a complete run passes. Installed-package and
release qualification remain deferred.

**Preparing the OpenFF comparison.** OpenFF Toolkit 0.19.1 and Units
0.4.0 loaded `openff_unconstrained-2.3.0.offxml`. Mapped methanol
gives the order H, H, C, H, O, H. Use the following two poses
in nm and synthetic partial charges in elementary charge units. The
unequal methyl hydrogen charges help detect permutations. They have
no chemical interpretation.

```python
import numpy as np
from openff.toolkit import ForceField, Molecule
from openff.units import unit

import molsysmt as msm

methyl_hydrogens = "([H:6])([H:1])[H:4]"
mol = Molecule.from_mapped_smiles("[H:2][O:5][C:3]" + methyl_hydrogens)
q = np.array([0.06, 0.40, 0.05, 0.05, -0.63, 0.07])
first = np.array([
    [-0.036, 0.103, 0.0], [0.175, 0.090, 0.0], [0.0, 0.0, 0.0],
    [-0.036, -0.0515, 0.089], [0.143, 0.0, 0.0], [-0.036, -0.0515, -0.089],
])
second = first.copy()
second[1] = [0.175, 0.0, 0.090]
mol.partial_charges = q * unit.elementary_charge
for pose in (first, second):
    mol.add_conformer(pose * unit.nanometer)

ff = ForceField("openff_unconstrained-2.3.0.offxml")
labels, = ff.label_molecules(mol.to_topology())
native = msm.convert(mol, to_form="molsysmt.MolSys")
values = msm.pyunitwizard.get_value(native.structures.coordinates, to_unit="nm")
np.testing.assert_allclose(values, [first, second], rtol=0, atol=1e-14)
np.testing.assert_array_equal(native.molecular_mechanics.partial_charge, q)
assert native.molecular_mechanics.n_particles is None
edges = {tuple(sorted(pair)) for pair in msm.get(native, bonded_atom_pairs=True)}
assert edges == set(labels["Bonds"]) == {(0, 2), (1, 4), (2, 3), (2, 4), (2, 5)}
```

The Toolkit matched five bonds, seven
angles, three proper torsions and six van der Waals sites. Conversion
to MolSys retained the five edges, all six charges and both poses
within 1e−14 nm. No particle table was created.

**Follow-up.** Interchange was unavailable on 17 December.
The [18 December comparison](#comparing-openff-interchange-potentials)
uses this molecule with `charge_from_molecules=[mol]`.

### Reopening ParmEd files

**Implemented at [`593b6773a`](https://git.uibcdf.org/MolI/molsysmt/src/commit/593b6773ae2b7a8d31add5c498170f70376da226) and checked locally on 17 December 2026.**
Follow the [direct file contract](forms_and_conversions.md#writing-parmed-files),
[Recorda fields](recorda_provenance.md#reading-pdb-and-mol2-projections)
and [caffeine exercise](../docs/content/user/cookbook/delivering_coordinates.md#reopening-three-parmed-exports).
The [comparison](../tests/form/parmed_Structure/test_file_projections.py)
reads the files independently of the writer and compares direct output
with a path through MolSys. For MOL2 the native path explicitly builds a
ParmEd Structure again. No direct MolSys to MOL2 route was added.

At `8307071fc`, PDB and PSF delivery could fail with a pathlib path.
A selected ParmEd copy omitted symmetry. Direct PSF could collapse chain
labels into SYS and the native adapter passed a native Topology to an
OpenMM converter. Mixed partial-charge coverage could write missing
values as zero. A PDB read through ParmEd could also manufacture a zero
particle charge for each atom and block automatic parameterization.

**Evidence.** Check the selected atom sequence, bond endpoints, charges,
group labels, insertion codes, structure order, cell, file precision and
the original objects. The [peptide exercise](../tests/form/parmed_Structure/test_parameterized_structure.py)
uses 62 atoms and 61 bonds, explicit AMBER type labels from the mapped
source and a picometer application policy. The checks compare positions
in angstroms with absolute tolerances 5.01e-4 for PDB and 5.01e-5 for
MOL2. The PSF and MOL2 charge tolerance is 5.01e-7 elementary charges.
The source retains all 310 pair adjustments. None of these exports
reproduces the effective potential.

**Replay.** Use the [same environment and resource limits](#checking-parmed-structural-projections)
and verify the imported checkout. The editable version stamp is stale.

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -p pytest_receptor.plugin \
    -p no:cacheprovider --receptor=llm --tb=short -rs -m 'not heavy and not network' \
    tests/form/parmed_Structure \
    tests/form/file_pdb \
    tests/form/file_mol2 \
    tests/form/file_psf \
    tests/third_party/parmed \
    tests/form/molsysmt_MolSys/test_to_parmed_Structure.py \
    tests/form/openmm_Topology/test_to_parmed_Structure.py \
    tests/form/molsysmt_MolSys/test_pdb_connectivity_export.py \
    tests/basic/convert/test_conversion_preflight.py \
    tests/basic/test_get_conversion_report.py \
    tests/basic/test_recorda_call_provenance.py \
    tests/conversion_truth/test_native_bond_seam_adapters.py \
    tests/conversion_truth/test_declared_native_edges.py \
    tests/_private/test_conversion_report_scopes.py \
    devtools/tests/test_audit_native_conversion_routes.py::test_chemical_bridges_check_charges_graph_and_parent_labels \
    tests/third_party/openmm/test_particle_transfer.py::test_parmed_structure_and_copy_retain_the_stored_potential \
    tests/third_party/openmm/test_particle_transfer.py::test_parmed_uses_modified_native_terms_including_a_bonded_pair \
    tests/molecular_mechanics/potential_energy_minimization/test_on_demand.py
```

**Observed locally.** 746 tests passed. Four PyTraj cases skipped
because the optional package was absent. One pre-existing pandas
deprecation came from `test_native_bond_seam_adapters.py`. All 31
docstring examples in the changed modules passed. The caffeine files
reopened, the Recorda operation was recovered and the targeted Sphinx
references resolved. Code and outputs in all six edited notebooks
remained unchanged. No installed-package or release qualification ran.

**Follow-up.** The [PSF checks](#checking-psf-assignments-and-metadata)
compare the two readers and their getters. Full parameter transfer and
the [consumer handoffs](#work-to-resume) remain separate tasks.

### Checking ParmEd structural projections

**Implemented at [`88b95e1cd`](https://git.uibcdf.org/MolI/molsysmt/src/commit/88b95e1cd246378d023e145049cc5ce269e91bc0) and checked locally on 17 December 2026.**
The [provider inspection](../molsysmt/form/parmed_Structure/_projection.py)
serves the preflight report, the executed [Recorda leg](recorda_provenance.md)
and the check before automatic model construction. Follow the [contract](forms_and_conversions.md#parmed-structural-projections)
and repeat the [return experiment](../docs/content/user/cookbook/delivering_coordinates.md#checking-what-comes-back).

**Result.** On the capped pentalanine control, ordinary conversion
through MolSys retained all 62 atoms, working charges and 61 chemical
bonds. None of the 61 returned bonds had a spring constant. The report
identified 62 masses, 62 Lennard-Jones assignments, 61 bond terms,
108 angles, 184 torsion objects and 310 explicit pair adjustments
omitted on import. The [test](../tests/form/parmed_Structure/test_parameterized_structure.py)
records 141 torsions marked to carry a 1–4 pair and the precedence
of the explicit adjustment table. Keep the original table with its map.
The [explicit transfer tests](../tests/third_party/openmm/test_particle_transfer.py)
compare energies and Cartesian forces at two poses for each of four
capped peptides. Absolute tolerances on OpenMM Reference are 1e-9 kJ/mol
and 1e-8 kJ/(mol nm). A separate control changes native bonded terms and
an exceptional pair.

**Automatic construction.** Without a charge assignment on the oxygen,
a water molecule with sigma 0.35 nm and epsilon 0.523 kJ/mol previously
received TIP3P values near 0.315075 nm and 0.635968 kJ/mol through
`convert` to `openmm.System`. The constructor had checked the generic
charge attribute and missed the provider's force parameters.
The [controls](../tests/form/parmed_Structure/test_projection.py)
now require refusal before assigning the new model. They also check
explicit zero, ordinary untyped water, capture policies on failed
operations, insertion codes and distinct occurrences of the same chain
label across a skipped chain. Keep the [on-demand minimization](../tests/molecular_mechanics/potential_energy_minimization/test_on_demand.py)
controls in the replay. Storing a model remains optional.

**Reproduction.** Follow the [local import checks](#first-check-from-an-independent-checkout)
in `MolI_dev@3.14` with the checkout on the import path. Use private
scratch and one CPU thread. Add `$HOME/repos@others/AmberClassic/bin`
to the front of `PATH` for the independent LEaP fixtures.

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -p pytest_receptor.plugin \
    -p no:cacheprovider --receptor=llm --tb=short -rs -m 'not heavy and not network' \
    tests/form/parmed_Structure \
    tests/third_party/parmed \
    tests/form/molsysmt_MolSys/test_to_parmed_Structure.py \
    tests/form/openmm_Topology/test_to_parmed_Structure.py \
    tests/third_party/openmm/test_particle_transfer.py::test_parmed_structure_and_copy_retain_the_stored_potential \
    tests/third_party/openmm/test_particle_transfer.py::test_parmed_uses_modified_native_terms_including_a_bonded_pair \
    devtools/tests/test_audit_native_conversion_routes.py::test_chemical_bridges_check_charges_graph_and_parent_labels \
    tests/basic/convert/test_conversion_preflight.py \
    tests/basic/test_get_conversion_report.py \
    tests/basic/test_recorda_call_provenance.py \
    tests/form/openff_Molecule \
    tests/form/openff_Topology \
    tests/form/rdkit_Mol \
    tests/form/file_h5msm/test_mechanics_interchange.py \
    tests/form/file_h5msm/test_mechanics_presence.py \
    tests/conversion_truth/test_native_bond_seam_adapters.py \
    tests/conversion_truth/test_declared_native_edges.py \
    tests/basic/convert/test_stored_mechanics_options.py \
    tests/molecular_mechanics/test_model_recipe.py \
    tests/molecular_mechanics/test_query_recorda.py \
    tests/molecular_mechanics/potential_energy_minimization/test_on_demand.py \
    tests/molecular_mechanics/potential_energy_minimization/test_recorda.py \
    tests/molecular_mechanics/get_potential_energy \
    tests/molecular_mechanics/get_forces
```

**Local result.** 765 passed and four PyTraj cases skipped because
the package was absent. A pre-existing pandas deprecation appeared in
`test_native_bond_seam_adapters.py`. All 53 collected docstring examples
passed. The cookbook reproduced the projected counts and its Recorda
operation reopened. The five edited notebooks retained their code and
outputs, and the targeted Sphinx links resolved. The editable version
stamp remains stale as [previously recorded](#checking-intermediate-conversion-losses).
No installed-build or release qualification ran.

**Scope and next check.** The evidence describes the selected terms.
It cannot certify arbitrary custom forces, virtual sites or changes
in mass. The [subsequent file comparison](#reopening-parmed-files)
checks direct PDB, MOL2 and PSF delivery. The [BindingMT replay](#bounded-solvent-relaxation)
and [getter review](#getter-and-attribute-review-by-form) have separate evidence.

### Checking intermediate conversion losses

**Implemented at [`16d29c011`](https://git.uibcdf.org/MolI/molsysmt/src/commit/16d29c01106e817aea358088d8445873763d80f8) and checked locally on 17 December 2026.**
At `1681dc90a`, an OpenFF
Topology with three conformers, atom map labels and assigned partial
charges could receive an equivalent report for MolSysBuilder. The
result contained one pose, no labels and no charges. Selecting source
atoms 2 and 3 by `atom_indices` on a four-atom molecule also applied
those positions to the two-atom intermediate. A filename could disappear
before the final PDB or SDF writer received it.

The [route selector](../molsysmt/_private/conversion_route.py) now
drives the [single-source dispatcher](../molsysmt/basic/convert.py)
and the OpenFF and RDKit [loss checks](../molsysmt/_private/conversion_report.py).
Read the [contract](forms_and_conversions.md#choosing-a-native-route).
The [registry test](../tests/form/rdkit_Mol/test_openff_bridge.py)
removes the direct edge and then each fallback edge in isolation.
The prediction changes with the route. Unloadable adapter names guard
against constructing an intermediate during those checks. The
[course exercise](../docs/content/user/cookbook/delivering_coordinates.md#comparing-openff-and-native-exports-to-rdkit)
compares the report with the actual [Recorda legs](recorda_provenance.md)
and the delivered RDKit atom map numbers.

The [OpenFF geometry tests](../tests/form/openff_Topology/test_geometry.py)
check atom and structure axes, retained charges, the missing periodic cell
on static projections and selected PDB coordinates in angstroms.
The [RDKit controls](../tests/form/rdkit_Mol/test_chemical_metadata.py)
check sparse native charges in the presence of another charge model.
Strict SDF rejection preserves the existing destination bytes. Permissive
V3000 writing retains coordinates on readback. The writer still requires
explicit radical counts. An OpenFF graph without them failed this check.
No assumption of zero radicals was added.

**Reproduction.** In `MolI_dev@3.14`, use the [local import checks](#first-check-from-an-independent-checkout)
and a disposable run directory. The editable build stamp still identifies
`0.23.0+1045.gbe9aadc06` on this machine. Use the Git revision and
verified module paths to identify the code. No environment was reinstalled.

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -p pytest_receptor.plugin \
    -p no:cacheprovider --receptor=llm --tb=short \
    devtools/tests/test_audit_native_conversion_routes.py::test_chemical_bridges_check_charges_graph_and_parent_labels \
    tests/form/openff_Topology/test_geometry.py tests/form/rdkit_Mol/test_openff_bridge.py \
    tests/form/rdkit_Mol/test_chemical_metadata.py tests/basic/convert/test_conversion_preflight.py
```

All 62 passed on the committed implementation. The twelve chemical routes
include a ParmEd Structure whose direct OpenMM export retains insertion
code A. The path through MolSys loses it despite matching atoms and bonds.
Check the supplied hierarchy and the effective potential independently.

The [previous OpenFF selection](#comparing-openff-export-routes) plus
`tests/basic/convert/test_stored_mechanics_options.py`,
`tests/basic/convert/mult_to_one/test_composed_openmm_settings.py`,
`tests/basic/convert/mult_to_one/test_native_mechanics_composition.py`,
`tests/conversion_truth/test_molsysdict_conversion_report.py`,
`tests/conversion_truth/test_native_projection_conversion_report.py`,
`tests/conversion_truth/test_conversion_report_native_scopes.py` and
`tests/form/test_piped_pdb_text_conversion_routes.py` passed 590 cases
on the final sources. The one skipped SMILES case passed separately
with RDKit imports blocked.

An overlapping development run expanded the previous OpenFF selection
to all of `tests/basic/convert`, `tests/conversion_truth` and
`tests/form/file_h5msm`, plus the piped PDB text routes. With heavy and
network cases excluded, 3,037 passed, five skipped (four PyTraj, one
RDKit absence) and eight were deselected. This run preceded the last
static geometry checks and dispatcher cleanup. Of 275 warnings, 222
concerned legacy H5MSM reads and 50 concerned observations outside the
selected axis. The others concerned PDB inference, a dummy cell and a
pandas deprecation. All 75 examples in the get, convert and report
docstrings passed. The selected cookbook examples ran and the new
Sphinx links resolved. No installed-package or release gate ran.

**Limits and next decision.** These audits remain partial. Keep the
source when checking older reports. For several molecules, opt into
shared placement on an explicit OpenFF Topology to MolSys conversion
only when the first conformers share a coordinate system. The standalone
report uses defaults for adapter-specific options. See the subsequent
[ParmEd comparison](#checking-parmed-structural-projections) for the
parameters retained at each step. Keep [BindingMT replay](#bounded-solvent-relaxation),
the [getter inventory](#getter-and-attribute-review-by-form) and the
other [open handoffs](#work-to-resume) separate.

### Comparing OpenFF export routes

**Implemented at [`12ad4a128`](https://git.uibcdf.org/MolI/molsysmt/src/commit/12ad4a128309d493b5539f65a09f3845ea9f8a91) and checked locally on 17 December 2026.**
With OpenFF Toolkit 0.19.1,
OpenFF Units 0.4.0, RDKit 2026.09.2 and OpenMM 8.6.1, keep both direct
adapters. Compare their effective inventories and the specific information
at risk before redirecting a conversion through MolSys.

**RDKit.** At `20d21c468`, a formal double bond with an independent
order of 1.82 lost the fractional value on native export. The RDKit
getter also ignored the double property set by OpenFF. The [paired
checks](../tests/form/rdkit_Mol/test_openff_bridge.py) match endpoints,
atom names, explicit hydrogen policy, graph stereo, charges and three
selected conformers after a nonmonotonic permutation. Both routes now
deliver RDKit atoms in request order. Native extraction still uses source
order. A second control uses 1.43 on one aromatic bond. The
[graph control](../tests/form/rdkit_Mol/test_chemical_metadata.py)
prevents plain aromatic 1.5 values from becoming invented calculations.

OpenFF formerly copied map labels as molecule text. The direct route
uses RDKit atom map numbers and reconstructs the dictionary on return.
Native import still reports map loss. See the
[cookbook comparison](../docs/content/user/cookbook/delivering_coordinates.md#comparing-openff-and-native-exports-to-rdkit).
The [mixed charge case](#reading-openff-atom-assignments) exposed a second
loss. RDKit held all four native values, but reimport returned none.
The [charge reader](../molsysmt/form/rdkit_Mol/get_mechanical_attributes.py)
now retains the five missing entries even beside a complete unrelated
model. One OpenFF Molecule requires all or none of the selected charges.

**OpenMM.** Previously, conversion through MolSys lacked groups even
when the source declared them. The [hierarchy reader](../molsysmt/form/openff_Molecule/_hierarchy.py)
retains declared parents without inventing labels. The
[paired exports](../tests/form/openff_Topology/test_chemical_contract.py)
agree on the selected names, group and chain labels, formal charges,
edges, bond orders and periodic vectors. The direct route keeps Toolkit
defaults, one-based global IDs and insertion codes. Native IDs remain
local and may repeat. Native groups retain insertion boundaries and report
the code loss. Missing groups still prevent native OpenMM export.
The [provider check](../tests/form/openmm_Topology/test_runtime_provider_contract.py)
now follows the 8.6.1 baseline set by `c576eb9d9` for live offsets.

**Checks on Python 3.14.** Run the selection under
[OpenFF atom assignments](#reading-openff-atom-assignments) with the
entire `tests/form/rdkit_Mol` directory in place of its single bridge
file. Add `tests/form/string_smiles`, `tests/form/file_smi`,
`tests/form/molsysmt_MolSys/test_to_rdkit_Mol.py`,
`tests/form/openmm_Topology/test_runtime_provider_contract.py` and
`tests/molecular_mechanics/get_non_bonded_potential_energy/test_get_non_bonded_potential_energy.py::test_live_offsets_follow_each_subset_without_mutating_the_context`.
The run passed 480 cases, including six live offset controls on Reference
and CPU. It skipped the SMILES test for an absent RDKit. That test passed
in a separate interpreter with RDKit imports blocked. No installed
dependencies changed. All 75 examples in the get, convert and conversion
report docstrings passed. Both OpenFF cookbook exercises ran locally.
The Sphinx check covered the new links in the selected pages and the
course. These checks concern local behavior only.

**Follow-up.** The [next comparison](#checking-intermediate-conversion-losses)
shares route selection with the [conversion report](../molsysmt/_private/conversion_report.py).
Preflight remains independent of destination creation. See the [conversion rules](forms_and_conversions.md#contractual-chemical-interoperability-forms)
and [Recorda fields](recorda_provenance.md).

### Reading OpenFF atom assignments

**Implemented at [`25dd71a6b`](https://git.uibcdf.org/MolI/molsysmt/src/commit/25dd71a6b7234b5fe6eee35d6ee57178dd5ac0ce) and checked locally on 17 December 2026.**
The [shared reader](../molsysmt/form/openff_Molecule/_atom_data.py)
uses the source molecule order for both Toolkit forms. See the
[conversion contract](forms_and_conversions.md#contractual-chemical-interoperability-forms)
and [Recorda evidence](recorda_provenance.md). The
[exercise](../docs/content/user/cookbook/delivering_coordinates.md#checking-partial-charge-coverage-in-openff)
uses synthetic markers in e. It checks transport only.

**Reproduction at `53ff25b5a`.** Combine ammonium without partial charges
and formaldehyde with four supplied values, including a zero. An OpenFF
Topology query returned None for all nine atoms and for positions
`[8, 5, 8]`. Conversion to MolSys or H5MSM discarded all four values
and reported equivalence. On a single Molecule, editing the returned array
could edit the source. A formal charge of 0.5 e entered the native state
as zero. The [chemical checks](../tests/form/openff_Molecule/test_chemical_metadata.py)
now refuse that value and nonfinite inputs.

**Receiving controls.** The [mixed topology](../tests/form/openff_Topology/test_chemical_contract.py)
moves the carbonyl oxygen to local position zero. Its double bond lands at
global positions 5 and 7 and retains its separate fractional order of 1.82.
Check five gaps and four assigned values through MolSys, MolecularMechanics,
the versioned dictionary and [H5MSM](../tests/form/file_h5msm/test_mechanics_interchange.py).
Check the reverse molecule order, repeated queries and a selection with
no known charge. The native inventory retains each position once.
The [Molecule checks](../tests/form/openff_Molecule/test_structures_and_subset.py)
also reverse conformers. A mapped SMILES control checks omission of
the two source labels and strict refusal before writing H5MSM. Keep the
original OpenFF molecules when atom map labels matter.

Use the [local test environment](#first-check-from-an-independent-checkout)
with OpenFF Toolkit 0.19.1, Units 0.4.0 and RDKit. The following selection
passed 359 tests on Python 3.14. The 75 doctests for get, convert and
the two report modules also passed. The cookbook example reproduced
the Recorda counts. A focused Sphinx check resolved the links in the
two form pages, Foundations and course module 20.

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -p pytest_receptor.plugin \
    -p no:cacheprovider --receptor=llm --tb=short \
    tests/form/openff_Molecule tests/form/openff_Topology \
    tests/form/file_h5msm/test_mechanics_interchange.py tests/form/rdkit_Mol/test_openff_bridge.py \
    tests/test_openff_dependency_contract.py tests/basic/test_get_conversion_report.py \
    tests/basic/convert/test_conversion_preflight.py tests/basic/test_recorda_call_provenance.py \
    tests/native/test_molecular_mechanics_parameters.py tests/basic/test_mechanics_read_write.py \
    tests/form/file_h5msm/test_mechanics_presence.py tests/basic/test_set_formal_charge.py \
    tests/basic/test_set_partial_charge.py -m 'not heavy and not network'
```

**Limits.** Toolkit charges provide neither parameter collections nor evidence
of how those charges were obtained. Interchange remains unavailable here.
The subsequent [export comparison](#comparing-openff-export-routes)
follows the same selected atoms through direct and native routes.

### Exporting a native potential to ParmEd

**Implemented at [`54b6be49b`](https://git.uibcdf.org/MolI/molsysmt/src/commit/54b6be49bae0ccac77531a3fe84486f27e00a1aa).**
The experimental [Structure builder](../molsysmt/third_party/parmed/build_structure_from_particle_parameters.py)
exposes the [tested subset](#testing-native-transfer-to-parmed) through
`third_party.parmed`. Ordinary conversion keeps its structural contract.
For capabilities and limits see the [transfer rules](forms_and_conversions.md#testing-a-native-potential-in-parmed)
and [journal fields](recorda_provenance.md#exporting-a-parmed-structure).

**Selection.** A table supplied directly allows on-demand use without
storage. The caller owns the choice of chemistry. For a saved set the
native resolver checks its original binding. Neither route uses working
parameters as a fallback. At `fd7a3e6eb` the internal builder rejected an
explicit state when two states had no reference. Pass the same index
through structural checks and construction. The [state controls](../tests/third_party/parmed/test_build_structure_from_particle_parameters.py)
compare two formal charge assignments on identical bond endpoints,
check a nonreference saved set with different working masses after
H5MSM transport and a coordinate translation, and reject a changed
formal charge on the bound state. Check both Recorda output policies.

**Numerical controls.** Run the [four LEaP peptides](../tests/third_party/openmm/test_particle_transfer.py)
on the two poses described below. Compare both a supplied table and a
saved set on the reopened system. Use ParmEd 4.3.1 and OpenMM 8.6.1
Reference, direct interactions without a cutoff and no constraints.
The two transfers gave identical maximum absolute differences from the
original assignment in each control.

| Capped sequence | Energy (kJ/mol) | Cartesian force component (kJ/(mol nm)) |
| --- | ---: | ---: |
| ALA | 3.77e−13 | 5.68e−12 |
| LYS | 7.39e−13 | 3.46e−11 |
| ALA GLY PRO | 4.97e−13 | 7.05e−12 |
| SER THR | 4.55e−13 | 2.91e−11 |

This comparison shares an evaluator. It does not establish independent
engine agreement, a general prmtop writer or the chemical validity of
a new assignment. The [pentalanine exercise](../docs/content/user/cookbook/delivering_coordinates.md#inspecting-the-exported-potential)
declares the six known carbonyls for this peptide only. The source still
reports partial connectivity. The exporter preserves this evidence and
makes no chemical inference from a force constant.

**Replay.** Repeat the [periodic AMBER selection](#keeping-the-same-prmtop-during-solvation)
with `molsysmt/third_party/parmed/build_structure_from_particle_parameters.py`
added to the same invocation. The ParmEd test directory already includes
the new tests. All 990 selected tests and doctests passed in 257.18 s.
The 217 warnings concerned OBC2 inputs (159), unused mechanical fields
(53), close contacts (4) and a dropped atom column (1). With OpenMM,
SimTK and OpenFF imports blocked, the cookbook produced 310 adjustments
and 141 active 1–4 pairs and both journals reopened. With ParmEd also
blocked, importing the namespace succeeded and both operations reported
the missing dependency on use.

The focused Sphinx check used the installed MyST parser from the local
`molsyssuite@uibcdf_3.14` environment. No environment changes were made.
The full documentation build, installed-package qualification and platform
matrix remain deferred. The next Toolkit comparison can use OpenFF Toolkit
0.19.1 and Units 0.4.0. Interchange was absent in `MolI_dev@3.14`.

### Testing native transfer to ParmEd

**Internal experiment at [`86a736127`](https://git.uibcdf.org/MolI/molsysmt/src/commit/86a73612754f8032fa2311e8dba0d82555385e38).** The [builder](../molsysmt/form/parmed_Structure/_parameterized_structure.py)
takes an explicit canonical particle block, a MolSys inventory and one
chemical state. It reuses the structural exporter and returns a detached
`parmed.Structure` in **atom order**. It leaves coordinates, cell,
execution settings, saved sets and any independent atom force-field
columns outside the transfer. It never assigns atom types from the
numerical parameters. No public converter, signature or Recorda boundary
changed. Keep the original parameter source for future AMBER output.

**Representable subset.** Require the structural export's canonical
labels, contiguous groups, numeric bond orders and explicitly covalent
bonds. An ordinary native peptide can have edges alone. The test fixture
declares the known carbonyls of specific capped peptides with saturated
side chains. The adapter makes no such inference. Require a bijection
to massive particles, one stretch per chemical bond, connected angles,
ordered proper and AMBER-style improper torsions and complete exception
data with Lorentz–Berthelot mixing. Preserve zero well depths, repeated
Fourier terms, signs and phases. Reject undeclared families, unknown
torsion kinds, periodic bonded terms, virtual sites and constraints.
The block alone cannot establish whether the parameters were intended
for the current state. A saved set has a separate graph check.

**ParmEd 4.3.1 observations.** The [pair controls](../tests/form/parmed_Structure/test_parameterized_structure.py)
and [force controls](../tests/third_party/openmm/test_particle_transfer.py)
exercise three distinct representation limits.

1. `Structure.omm_nonbonded_force` first excludes graph neighbors and
   then applies `adjusts`. In ACE–ALA–NME removing one such exception
   and setting `nrexcl=1` left 97 exceptions. `Structure.copy(Structure)`
   restored the default 3 and regenerated a 98th exception. Require an
   explicit entry for every 1–2 and 1–3 pair. Test nonzero overrides too.
2. Each adjustment uses a full pair Rmin and a multiplier on the two
   current charges. Check recovery of the effective product. If either
   charge is zero, a nonzero product is unrepresentable. A zero product
   can use a zero multiplier but cannot identify the original scale.
   Reassess this representation after changing charges.
3. `AmberParm.from_structure` consumes active torsion endpoints in
   `_add_missing_13_14` and clears the adjustments. In a diagnostic copy
   of the first control, setting every `ignore_end` to true before that
   conversion lost all 41 active pairs. On the first pose the energy
   rose by 66.35477 kJ/mol and the largest Cartesian force difference
   was 405.31718 kJ/(mol nm). Mark one matching proper row per active
   pair beyond the first two graph shells. The chosen row can have zero
   amplitude. Its original identity is absent from the native table.

**Numerical check.** Compare the original LEaP assignment to the native
transfer after H5MSM and typed dictionary storage, a ParmEd copy, and
an in-memory AmberParm reconstructed after supplying the original atom
type definitions from LEaP **in the test only**. Evaluate two poses per
peptide with OpenMM Reference NoCutoff, no constraints or center-of-mass
removal. The largest absolute differences across the three routes
were 9.10e−13 kJ/mol and 3.46e−11 kJ/(mol nm). This checks the same
evaluator on different representations. It does not establish a general
prmtop writer, independent force engine or preservation of arbitrary
overrides in AmberParm.

| ACE and NME around | Atoms | Explicit exceptions | Active 1–4 pairs |
| --- | ---: | ---: | ---: |
| ALA | 22 | 98 | 41 |
| LYS | 34 | 170 | 77 |
| ALA GLY PRO | 43 | 222 | 101 |
| SER THR | 37 | 179 | 81 |

The bundled dry pentalanine case retained 310 exceptions, 184 torsion
rows and 52 zero-amplitude 1–4 carriers. A separate process constructed
it with OpenMM, SimTK and OpenFF blocked. Compare a second edited model
with a direct native compilation after changing a stretch, an angle, a
signed torsion and a 1–2 pair override. Test unsupported cases separately.

**Replay.** Repeat the [AMBER pair selection](#checking-amber-pair-precision)
at this revision and include
`tests/form/molsysmt_MolSys/test_to_parmed_Structure.py` in the same
invocation. The existing directory selection includes the new tests.
At `86a736127` all 953 tests passed locally in 192 s. The 158 warnings
covered OBC2 settings (100), unused stored parameters (53), close
contacts (4) and dropped atom columns (1). The ParmEd cookbook,
focused Sphinx checks, course and API validators passed. The full
platform matrix is pending.

### Checking AMBER pair precision

**Implemented at [`e1d202d18`](https://git.uibcdf.org/MolI/molsysmt/src/commit/e1d202d1813fe944f7b20a7951c9d92f13471cb0).**

**Scope.** The [ParmEd reader](#importing-amber-particles-with-parmed)
and [mapped dry OpenMM OBC2/ACE import](#mapped-amber-operations-in-openmm)
now check the packed AMBER 12–6 coefficients. Repeat earlier imports
from original files if a force field may contain modified pairs.
The old particle table alone cannot recover a discarded coefficient.
Regenerate mapped reports from their sources before a verified replay.
This change covers ordinary pairs only. It does not validate scaled 1–4
terms, inverse-fourth-power coefficients, periodic compilation or arbitrary
calls to the external providers.

**Failure reproduced at `f9270d578`.** In an ff14SB ACE ALA NME
prmtop, change A or B for AMBER types 1 and 2 by a relative 5e−7
and write the value at E16.8 precision. ParmEd 4.3.1
`AmberParm.has_NBFIX` and OpenMM 8.6.1
`PrmtopLoader.getNonbondTerms` use a relative 1e−6 criterion.
The old transfer produced the same native particle digest and the
mapped import produced the same OpenMM XML as the unedited input.
A 5e−5 change instead produced a custom OpenMM table. The new reader
refuses a mixed representation that loses the smaller change. The
OpenMM importer accepts the larger override when its table retains it.

**Criterion.** The [file adapter](../molsysmt/form/file_prmtop/_lj.py)
validates symmetric one-based references, including inert 10–12 slots,
and checks the entire matrix, including unused types. Require exact
zero patterns and allow 64 binary64 machine epsilons for roundoff.
The [OpenMM adapter](../molsysmt/third_party/openmm/amber/_amber_lj.py)
uses the reader's internal prmtop loader. Fail explicitly if unavailable.
For explicit tables check the expression, type assignments, exclusion
set and zero standard well depths. Undo OpenMM's square root of A and
unit conversion before comparing each coefficient directly.

For ordinary mixing the [shared calculation](../molsysmt/molecular_mechanics/_pair_parameters.py)
uses sigma and epsilon from each provider. Check the decoded diagonal
against its stored coefficients within numerical roundoff. For each
positive off-diagonal coefficient propagate the writing precision of
the diagonal pairs and the pair itself. LEaP writes one leading digit
and eight decimals with `%16.8lE`. For E format with d ≥ 8 decimals use
`u(x) = 0.5 × 10^(floor(log10(x)) − d) / x`. Coarser or unidentified
formats receive no extra allowance. With m = 12 for A or 6 for B,
`p_i = (m/6) σ_i/(σ_i + σ_j)`. The absolute logarithmic derivatives
give a contribution of `|p_i − 1/2| u(A_ii) + |1 − p_i| u(B_ii)`.
Add the analogous j contribution, the pair's own u and the roundoff
margin. This first-order allowance cannot identify an intentional
change inside the rounding interval. Compare live ParmEd atom edits
separately from the packed table.

**Controls.** The [coefficient tests](../tests/form/parmed_Structure/test_amber_lj.py)
cover 600 synthetic matrices at 8, 12 and 16 decimals and a capped
20-residue ff14SB peptide with 336 particles, 14 populated types,
105 unordered pairs including self terms and 14 zero pairs. The maximum
relative differences were 4.74e−9 for A and 5.66e−9 for B. At 0.9, 1
and 1.25 times each active pair's minimum distance the largest absolute
energy and radial force differences across those samples were
1.13e−8 kJ/mol and 2.40e−7 kJ/(mol nm), respectively. These samples
cannot bound errors at arbitrary distances or for a complete system.
The [eight peptide controls](../tests/third_party/openmm/test_particle_transfer.py)
compare two poses each after native transport. Both routes share
OpenMM Reference as evaluator.

**Replay.** Repeat the [ParmEd selection](#importing-amber-particles-with-parmed)
at this revision with these additional arguments in the same invocation.

```text
tests/third_party/openmm/test_tabulated_lj.py
tests/molecular_mechanics/test_non_bonded_pair_parameters.py
tests/molecular_mechanics/test_non_bonded_partition_energies.py
tests/third_party/openmm/test_amber_namespace.py
molsysmt/third_party/openmm/amber/import_amber_model.py
```

At `e1d202d18` the local selection passed all 891 tests in 174 s.
The 158 warnings concerned OBC2 input parameters (100), unused stored
parameters (53), short contacts (4) and dropped atom columns (1).
Separate processes repeated the dry import without ParmEd and the
ParmEd transfer without OpenMM or OpenFF. The cookbook example and
focused Sphinx link checks passed. Full platform qualification is pending.

### Evaluating GROMACS as a second engine

**Feasibility only, 17 December 2026.** Use [GROMACS 2026.4](https://manual.gromacs.org/2026.4/release-notes/2026/2026.4.html)
as the proposed reference. It fixes GPU force output in some split
PP–PME configurations. [Conda-forge](https://anaconda.org/conda-forge/gromacs/files)
listed 2026.3 for Linux x86-64. Its [build recipe](https://github.com/conda-forge/gromacs-feedstock/blob/main/recipe/build.sh)
provides CPU double precision and mixed precision with OpenCL or CUDA,
each with thread-MPI or Open MPI. The CUDA builds require CUDA 12.9
below 13, incompatible with the installed OpenMM build's CUDA 13.4
minimum. These are distribution constraints for these specific builds.
No GROMACS installation or numerical comparison was performed.

The [GROMACS topology controls](forms_and_conversions.md#checking-gromacs-topology-routes)
exercise the existing ParmEd-based `.top` adapters. They establish
which routes preserve the complete parameter inventory and which
structural projections discard terms. They do not invoke `gmx` or
`gmxapi`.

**CPU control on 20 December.** The existing Ixtlilton
`gromacs/2023.3_cuda-12.2.2` module supplies GROMACS 2023.3 in mixed
precision. The [replay](../devtools/scripts/replay_gromacs_cpu_reference_20261220.py)
uses one MPI thread and one OpenMP thread and directs nonbonded, bonded
and update work to CPU. It compares an explicit eight-particle
potential against OpenMM 8.6.1 Reference. Both engines use the same
positions, verified through TRR readback. The GROMACS cutoff covers
all tested pairs, with no energy shift or periodic images relevant
at those positions. The control includes harmonic bonds and modified
1–4 Coulomb and Lennard-Jones interactions.

The potential energy differs by 0.0000101 kJ/mol and the maximum absolute
Cartesian force component differs by 0.00127 kJ/(mol·nm).
The positions match exactly. The [receipt](../devtools/data/gromacs_cpu_and_viewer_receiving_20261220.json)
records the inputs, executable digest, comparison tolerances and vectors.
This is a mixed-precision control on a single synthetic system.

```bash
module load gromacs/2023.3_cuda-12.2.2
python -B -m devtools.scripts.replay_gromacs_cpu_reference_20261220 \
    --gmx "$(command -v gmx)"
```

**Double-precision CPU control on 20 December.** Conda-forge's Linux
x86-64 `gromacs=2026.3=nompi_dblprec_h377b941_0` reported double
precision and selected `bin.AVX2_256/gmx_d`. The replay used the same
topology, coordinates and controls by digest. The potential energy
differs by 1.09 × 10⁻⁷ kJ/mol and the largest Cartesian force component
difference is 2.01 × 10⁻⁷ kJ/(mol·nm). TRR readback again matched the
coordinates exactly. The [double-precision receipt](../devtools/data/gromacs_double_precision_cpu_20261220.json)
records the precise package archives, their digests, the linked
libraries and the executable digest.

The Conda-forge packages were linked offline into a disposable prefix
from three explicit archives. The replay used the existing development
environment for Python, OpenMM and compiler runtime libraries. It
requires no change to `MolI_dev@3.14`. Review an optional GROMACS package
in the shared development recipe once a maintained workflow or test
requires it.

**Periodic cutoff CPU control on 20 December.** The same double-precision
GROMACS build and OpenMM 8.6.1 Reference agreed on a six-particle model
in a 4 nm cubic box. A pair separated by 3.4375 nm interacts across the
box face at its minimum-image distance of 0.5625 nm. A second pair at
1.125 nm lies inside the 1.2 nm neighbor list and outside the 1 nm
interaction cutoff. Both of its forces are zero. A third pair at
0.625 nm interacts without crossing the box. TRR readback recovered
the box and coordinates exactly.

The [periodic replay](../devtools/scripts/replay_gromacs_periodic_cutoff_20261220.py)
compares each term separately and both terms together using
[`mdrun -rerun`](https://manual.gromacs.org/2026.3/onlinehelp/gmx-mdrun.html).
Both engines use bare Coulomb and Lorentz–Berthelot Lennard-Jones
with identical cutoffs, no shifts, no switching, no long-range correction
and no bonded terms or exclusions. The Reference comparison uses
`CustomNonbondedForce` for the unshifted Coulomb term and
`NonbondedForce` with zero charges for Lennard-Jones. A separate
minimum-image pair calculation agrees with both OpenMM terms within
10⁻¹² in the reported units. See the [GROMACS cutoff settings](https://manual.gromacs.org/2026.3/user-guide/mdp-options.html)
and the [OpenMM nonbonded force convention](https://docs.openmm.org/latest/userguide/theory/02_standard_forces.html#nonbondedforce).

| Term | Absolute energy difference (kJ/mol) | Largest Cartesian force difference (kJ/(mol·nm)) |
| --- | ---: | ---: |
| Coulomb | 7.97 × 10⁻⁸ | 1.65 × 10⁻¹⁰ |
| Lennard-Jones | 4.88 × 10⁻⁷ | 3.59 × 10⁻¹⁴ |
| Total | 4.08 × 10⁻⁷ | 1.65 × 10⁻¹⁰ |

The [periodic receipt](../devtools/data/gromacs_periodic_cutoff_cpu_20261220.json)
preserves the inputs by digest, force vectors and numerical tolerances.
The original nonperiodic replay reproduced its archived inputs, energies
and forces after the runner was shared between the two controls.

```bash
python -B -m devtools.scripts.replay_gromacs_periodic_cutoff_20261220 \
    --gmx "$(command -v gmx_d)"
```

**Periodic PME CPU control on 20 December.** GROMACS 2026.3 in double
precision and OpenMM 8.6.1 Reference evaluated the same neutral system of six
point charges in a 4 nm box. They used fifth-order B-splines, a 1 nm real-space cutoff,
three-dimensional Ewald electrostatics and an inverse splitting width of
3.12341327434 nm⁻¹. The GROMACS replay reads the effective mesh and
settings from the TPR, checks the Gaussian width against the run log and
disables PME tuning. OpenMM reports its mesh and coefficient from the
Reference Context. The coordinates exercise different mesh phases and
round-trip exactly through TRR. This fixture has zero Lennard-Jones well
depth and no bonded terms, excluded pairs or surface correction.

Across 32³, 64³ and 128³, the largest difference between engines was
3.42 × 10⁻⁷ kJ/mol in total energy and 2.86 × 10⁻⁶ kJ/(mol·nm) per
Cartesian force component. The GROMACS `Coulomb (SR)` output includes
the self energy of −67.7694088 kJ/mol for this fixture. OpenMM reports
it with the reciprocal force group. Moving that term to the reciprocal
column in the comparison reconciles both energy partitions without changing
either total. The replay uses an unshifted real-space term. See the
[GROMACS Ewald conventions](https://manual.gromacs.org/2026.3/reference-manual/functions/long-range-electrostatics.html#ewald-summation)
and the [OpenMM PME description](https://docs.openmm.org/latest/userguide/theory/02_standard_forces.html#nonbondedforce).

An independent reciprocal lattice sum with the same real-space cutoff
converged between mode limits of 24 and 28 per axis. The table gives
the larger deviation of the two engines from that reference at each mesh.

| Mesh | Absolute energy deviation (kJ/mol) | Largest Cartesian force deviation (kJ/(mol·nm)) |
| --- | ---: | ---: |
| 32³ | 2.15 × 10⁻³ | 3.12 × 10⁻² |
| 64³ | 6.16 × 10⁻⁵ | 7.13 × 10⁻⁴ |
| 128³ | 9.39 × 10⁻⁷ | 3.22 × 10⁻⁵ |

The first two meshes exceeded the reference tolerances of 5 × 10⁻⁵ kJ/mol
and 5 × 10⁻⁴ kJ/(mol·nm), despite passing the engine comparison. The third
mesh passed both tolerances. The [PME receipt](../devtools/data/gromacs_pme_cpu_20261220.json)
keeps the effective settings, input digests, energy terms and force vectors.
The two earlier cutoff controls reproduced their archived results with the
current shared runner.

```bash
python -B -m devtools.scripts.replay_gromacs_pme_cpu_20261220 \
    --gmx "$(command -v gmx_d)"
```

**Mapped pentalanine control on 20 December.** Use the bundled AMBER
assignment, retain the 62 peptide atoms and place the original peptide
coordinates in a cubic cell. The direct ParmEd topology route preserves
169 exclusions, 141 active 1–4 pairs and 184 individual periodic torsion
terms, with the largest charge change of 2.20 × 10⁻⁹ e after text
serialization. The replay permutes atoms within each native group and
projects all returned GROMACS forces through the explicit correspondence.
Both public `.top` conversions have inspectable Recorda operations.

The split-term export gave a total energy difference of 1.02 × 10⁻⁵ kJ/mol
and a maximum Cartesian force difference of 7.47 × 10⁻⁴ kJ/(mol·nm)
against the original AMBER model evaluated by OpenMM Reference at the
same coordinates and PME settings. The [pentalanine receipt](../devtools/data/gromacs_pentalanine_20261220.json)
records the input hashes, parameter deviations, map, forces and observed
provider failures. These differences describe this topology and recipe.

Two provider paths require different fixes. With ParmEd 4.3.1,
`GromacsTopologyFile.from_structure(..., copy=True)` joins torsion terms
in memory. This case still has 184 effective terms before serialization,
but the written file reopens with 153 terms and changed coefficients.
The replay detaches the AMBER Structure with its individual torsion terms
preserved. The explicit native parameter path builds the 310 ParmEd
adjustments correctly. `GromacsTopologyFile.from_structure` then divides
by the charge scale of an explicit zero exception. An adapter must
translate the complete exclusion inventory into GROMACS semantics and
check it on readback, including zero exceptions that do not follow from
the bond graph. Keep torsion coefficients under the same readback check.

```bash
python -B -m devtools.scripts.replay_gromacs_pentalanine_20261220 \
    --gmx "$(command -v gmx_d)"
```

#### Executing a prepared GROMACS model

The [internal runner](../molsysmt/third_party/gromacs/_rerun.py) evaluates
one engine-ordered G96 structure against a compiled TPR using GROMACS
`mdrun -rerun` on one CPU thread. The TPR supplies the effective potential
and run settings. The supplied atom permutation sets the result order for
coordinates and forces. The runner checks the returned atom count, structure
count and time and reports hashes of the inputs, provider executable, map
and returned geometry. The replay verifies those facts by reopening the
Recorda operation. The map declares correspondence to the supplied inputs.

The [prepared-input receipt](../devtools/data/gromacs_prepared_tpr_20261220.json)
compares the mapped pentalanine result with the previous direct replay.
A separate installed-engine test executes a compiled cutoff model in a
fresh process with ParmEd, OpenMM and MDTraj imports blocked. This route
executes a single-point energy and Cartesian force calculation.

```bash
python -B -m devtools.scripts.replay_gromacs_pentalanine_20261220 \
    --gmx "$(command -v gmx_d)" --check-prepared
```

#### Choosing the topology conversion route

Keep verified ParmEd readers and interchange paths. Use GROMACS directly
for compiled models and preserve the TPR with the corresponding atom map.
Use the native domains as the conversion pivot when the intermediate
representation preserves the requested fields. Qualify any direct edge
by a specific fidelity, execution or measured performance requirement.

Keep the existing `file:top`, `file:gro` and `file:xtc` form identities when
adding native adapters. Treat `file:trr` and `file:tpr` as new forms. Register
each with decided attribute and selection contracts, verified conversion
routes and a declared dependency boundary. A structural TPR reader can
expose the inventory and coordinates it actually decodes. A route that
delivers a compiled run input keeps its complete GROMACS model and recipe
as separate evidence. Use `Structures` as the native domain for trajectory
data and `MolSys` with its explicit parameter set for joined mechanical
data. Preserve interchangeable backends behind the same form name.

The [internal native writer](../molsysmt/third_party/gromacs/_write_topology.py)
exports a self-contained `.top` for a native molecule inventory with an explicit
particle table or a bound saved set. It resolves one chemical state, uses
the Rust connectivity kernel to check each populated molecule, and emits an atom map
when grouping the output. Identical local parameter tables share one TOP
definition. The occurrence map retains each instance and its groups. The writer
emits harmonic bonds and angles and each
periodic proper or improper term separately. With `nrexcl = 0`, the writer
lists all overridden pairs in `[ exclusions ]`. It writes active pairs as
function 2 with an explicit charge product and Lennard-Jones parameters.
Zero exceptions therefore remain valid even outside graph-derived exclusions.
See the [GROMACS topology format](https://manual.gromacs.org/2026.3/reference-manual/topologies/topology-file-formats.html).
This profile uses Lorentz–Berthelot mixing, one massive particle per atom,
nonperiodic bonded terms and intramolecular distance constraints. Eligible
rigid three-atom waters use SETTLE, while other distances use explicit
constraints. Virtual sites and inter-molecule overrides remain outside this scope.
Coordinates and cell belong to the separate structure input.

In the [native pentalanine replay](../devtools/data/gromacs_native_topology_20261220.json),
`gmx grompp` compiles the written TOP and the mapped G96 coordinates.
The TOP contains all 184 torsions. The compiled inventory retains 310
excluded ordinary pairs, 141 active exceptions and all 132 nonzero torsions.
GROMACS omits the 52 zero-amplitude torsions during compilation. The check
compares the affected atom endpoints, 1–4 charge products and Lennard-Jones
coefficients, and the effective torsion parameters against the input table.
`gmx mdrun -rerun` matches the source AMBER model in OpenMM
Reference within 1.22 × 10⁻⁶ kJ/mol and 7.55 × 10⁻⁴ kJ/(mol·nm) per
Cartesian force component. The input atom groups were interleaved before
export, so the comparison exercises a nonidentity output map. The replay
verifies the export's recorded outcome through Recorda.

```bash
python -B -m devtools.scripts.replay_gromacs_pentalanine_20261220 \
    --gmx "$(command -v gmx_d)" --check-native-topology
```

`molsysmt.third_party.gromacs.prepare_tpr` composes that exporter with
`gmx grompp`. It maps the selected coordinates and available velocities to
the TOP order, verifies the compiled particle labels, vectors and box through
the native TPR reader, and publishes a new TPR atomically. The result includes
the map in both directions, the MDP processed by `grompp -po`, and the settings
read from the actual TPR by `gmx dump -om`. The latter reports settings derived
during compilation, including the automatically selected PME grid. It is an
inspection output. Recompile from the original MDP. The
[GROMACS command reference](https://manual.gromacs.org/documentation/current/onlinehelp/gmx-grompp.html)
describes the preprocessor inputs and warnings.

The optional executable is declared as `gromacs.cli` in DepDigest, with
`gmx` as the default command and `gromacs` from conda-forge as an installation
route. An explicit alternative is checked and run directly. Availability of
the command is independent of native TRR, XTC and TPR reading. The public
preparation tests use `MOLSYSMT_TEST_GMX` and cover a nonidentity atom map,
two structures, a triclinic cell, a saved parameter set, strict warnings,
compiled PME settings and an actual zero-step CPU run. Supported compiled
versions follow the native TPR reader. Linux double precision is the
qualified preparation control. The focused Linux/Python 3.14 regression
passed 93 cases with pytest-receptor. The public pentalanine control
(`tests/third_party/gromacs/test_prepare_tpr.py`, 62 particles in nonidentity
order) produced TPX 138 with 8-byte precision. At the same positions and
declared PME settings, its CPU rerun differed from OpenMM Reference by
1.21 × 10⁻⁶ kJ/mol in potential energy and at most 7.54 × 10⁻⁴ kJ/(mol·nm)
per Cartesian force component.

Future operations can reuse the preparation step for an existing `.top`.
Keep reaction field as a separate reference case. Evaluate the separately
built [Python bindings](https://manual.gromacs.org/current/gmxapi/userguide/install.html)
when the execution workflow requires them. The
[H5MSM writer feasibility study](https://git.uibcdf.org/MolI/molsysmt/issues/766)
tracks direct trajectory output from GROMACS separately.

#### Source and codec options

The upstream source reference is GROMACS 2026.4 at
[`6c69f720`](https://gitlab.com/gromacs/gromacs/-/tree/v2026.4).
For XTC and TRR, inspect `xtcio.cpp`, `trrio.cpp` and `libxdrf.cpp`. For TPR,
`grompp.cpp` calls `write_tpx_state` after preparing the run input, system
topology and state. `tpxio.cpp` owns the binary format and the version
checks. The numerical controls above retain their qualified 2026.3 binary.

| Candidate | Observed scope | Role for MolSysMT |
| --- | --- | --- |
| [libxdrfile](https://github.com/chemfiles/xdrfile), [xdrfort](https://github.com/kmtu/xdrfort/blob/master/example/read-and-write-xtc/read-and-write-xtc.f90) and [xdrf](https://github.com/holehouse-lab/xdrf) | C trajectory codecs and historical Fortran interfaces. The `xdrfort` example reads and writes XTC. | Format reference and interoperability fixtures. |
| [MDTraj's XTC and TRR bindings](https://github.com/mdtraj/mdtraj/tree/432af8f5d89d6cfb4c98226e947f364f7e51ff42/mdtraj/formats/xtc) and [MDAnalysis `libmdaxdr`](https://github.com/MDAnalysis/mdanalysis/blob/f44c1e09001791b302840f90390275d11ef69497/package/MDAnalysis/lib/formats/libmdaxdr.pyx) | Cython bindings around vendored XDR code. The comparison used the original MDTraj-backed `file:xtc` adapter. | Baseline for native XTC and TRR performance and fidelity. |
| [Rust `xdrfile`](https://docs.rs/xdrfile/latest/xdrfile/) and [Molly](https://docs.rs/molly/latest/molly/) | `xdrfile` wraps C for XTC and TRR. The Molly 0.7 API exposes XTC readers and writers. | Evaluate Molly for XTC and qualify TRR separately, including optional fields and precision. |
| [MDAnalysis `TPRParser`](https://docs.mdanalysis.org/stable/_modules/MDAnalysis/topology/TPRParser.html), [its coordinate reader](https://docs.mdanalysis.org/2.11.0/documentation_pages/coordinates/TPR.html) and [minitpr](https://github.com/Ladme/minitpr) | Topology and structure import. `minitpr` reads a subset of TPR in pure Rust. | Candidates for TPR inspection or structural import. Use `grompp` to produce the complete run input. |

For an XTC backend comparison, use long trajectories and perform sequential,
sparse and repeated structure selections. Check coordinates at the reported
compression precision, triclinic cells, time, step, truncation handling and
the cost of seeking. Compare peak memory as well as decoded structures per
second. Use fixtures for the classic XTC identifier 1995 and the extended
identifier 2023. The current GROMACS source documents 64-bit compressed
buffer sizes for the extended variant. For TRR, cover single and double
precision and verify the presence of coordinates, velocities and forces
independently. The native `.top` exporter is independent of the trajectory
codec. See the current [XTC definitions](https://raw.githubusercontent.com/gromacs/gromacs/v2026.4/src/gromacs/fileio/xdrf.h)
and [TRR implementation](https://raw.githubusercontent.com/gromacs/gromacs/v2026.4/src/gromacs/fileio/trrio.cpp).

#### Comparing XTC codecs

The [20 December replay](../devtools/scripts/replay_xtc_codecs_20261220.py)
compares the MDTraj 1.11.2 low-level XTC reader with a [standalone Rust probe](../devtools/prototypes/xtc_codecs/Cargo.toml)
pinned to Molly 0.7.0 and `xdrfile` 0.3.0. The binary is a development
tool with its own Cargo lock. The public `file:xtc` control reads the
bundled rhodopsin at structure indices `[2, 0, 2]` and compares positions,
time and cell to the existing low-level route.

Both Rust probes exactly reproduced classic XTC coordinates, box, time and
step for the sampled rhodopsin structures, the triclinic control and a
three-atom uncompressed control. Molly also decoded a small fixture with the
2023 header and 64-bit compressed length. The current MDTraj and Rust
`xdrfile` readers rejected that fixture. All three readers rejected a
truncated compressed payload when asked for the affected structure.

For writing, the replay changes the quantization scale of one compressed
structure to 2500 nm⁻¹. Molly preserves the scale, the coordinates and the
bytes in this control. The Rust `xdrfile` wrapper writes the same structure
at 1000 nm⁻¹. The maximum coordinate change is 4.01 × 10⁻⁴ nm and the
box, time and step remain exact. The [receipt](../devtools/data/xtc_codec_comparison_20261220.json)
records the controls and comparators.

On one Intel Xeon E5-2630 v4 CPU at Ixtlilton, a warm 25.8 MB replay of
1,224 rhodopsin structures gives Molly approximately 2.4 times the read
rate of MDTraj. The 128-position sparse and repeated selection gives about
2.6 times the rate with a ready index. The replay measures medians over
three trials after a warm-up per reader and access pattern. Rust decodes
one structure at a time. MDTraj uses batches of 16 for consecutive reads
and one structure per explicit seek. The rates exclude process startup,
index construction and MolSysMT object creation. The process RSS in the
receipt includes different language runtimes and is useful only as
workload context.

The maintainer selected a MolSysMT Rust codec after the comparison. Molly
and libxdrfile remain independent format references. The native XTC handler
reads identifiers 1995 and 2023 and preserves stored steps, times, boxes and
quantization scales. The writer now emits differential runs when they reduce
the payload and uses absolute quantized coordinates for other compressed
structures. For the 51 bundled rhodopsin structures it writes 1,022,448
bytes, compared with 1,383,936 for the initial absolute writer and 1,074,400
for MDTraj at the same scale. The reductions are 26.1% and 4.8% respectively.
MDTraj readback matches the source coordinates, steps, times and boxes
exactly. GROMACS 2026.3 in double precision reads all 51 structures with
`gmx check`. Its complete `gmx dump` of the native file and source agrees
after removing filenames (SHA-256
`1ef579e6b3e320903cfc129456391686d1b1b72b9db18731204f94c01583b7f6`).
The independent trajectory oracle in
`tests/third_party/gromacs/test_native_trajectory_io.py` also checks
coordinates, times, steps and cells from `gmx dump` for raw, absolute and
differential XTC, a small 2023-header control, and TRR with single,
double and mixed record precision, velocities and lambda. Run it with
`MOLSYSMT_TEST_GMX` pointing to
the GROMACS executable. The MDAnalysis fixtures `xyz_random_walk.xtc`,
`cobrotoxin.xtc`, `YiiP_lipids.xtc`, and `adk_oplsaa.xtc` also read back
exactly through MDTraj. Their rewritten sizes decreased by 2.08%, 0.19%,
3.91%, and 0.23% relative to the original files. In the normal Linux/Python
3.14 editable checkout, 295 selected pytest-receptor cases passed, along
with the seven GROMACS interoperability cases in the final focused replay.

TRR has a separate native handler and experimental form with single- and
double-precision records. Native Structures can preserve dense coordinate,
velocity and box series, with scalar precision and lambda metadata. The
file handler also exposes force vectors and coverage for optional fields.
Pair either trajectory with a topology in the same atom order.

Direct TRR selection is available through `convert` and `extract`. Rust
copies complete records for structure-only selections. For atom selections it
copies only the selected encoded components of each available atom vector,
preserving the requested order and repetitions, original precision, step,
time, lambda and box. Virial and pressure survive full permutations. Subsets
and selections that repeat atoms omit these blocks, with a preflight loss that
strict conversion can reject. The destination is replaced only after a
successful write, and Recorda captures the actual selection and coverage.
The independent byte fixture checks a mixed single/double-precision trajectory
with optional fields. GROMACS 2026.3 double precision reopened requested
structures `[1, 0, 1]`, with complete and reordered two-atom axes, and verified
counts, steps, time, coordinates, boxes, velocities and forces. The focused
Linux/Python 3.14 regression passed 194 pytest-receptor cases, including nine
GROMACS readbacks, and three trajectory doctests passed separately.

The experimental TPR handler and form cover versioned header inspection,
atom counts and byte copies. The Rust structural projection supports
release-tagged TPX 133–140, generations 28 and 29. It retains particle order,
compiled molecule occurrences, group numbers and insertion codes, chemical
edges, coordinates, velocities and the initial box. Topology projection
skips the Cartesian arrays. Geometry projection validates the topology
extent and skips expanding the molecule occurrences. Keep `grompp` for
runnable TPR generation and preserve the original compiled run input.

The explicit `third_party.gromacs.import_tpr_parameters` route recovers
portable mechanics in the order of the compiled molecule blocks and occurrences,
with equal A/B assignments and one massive atom per particle. Rust verifies the used Lennard-Jones matrix
against 12-6 Lorentz–Berthelot coefficients, reads harmonic bonds and angles,
keeps ordered periodic proper and improper torsions, and verifies exclusions
and listed pair overrides. Explicit constraints preserve their targets. SETTLE
becomes two O–H targets and an H–H target. It reports unavailable interaction profiles
without obstructing structural conversion. The public pentalanine control
preserved 310 ordinary exclusions, 141 active pair overrides and 132 compiled
torsions through H5MSM. Recompilation with the original MDP preserved the
energy and matched the force components within 10⁻⁸ kJ/(mol·nm).

`get_potential_energy` and `get_forces` now accept `engine='GROMACS'` for the
single initial structure of a runnable static, nonalchemical TPR. This CPU route submits the
geometry through native TRR and reads force vectors through the same codec.
It preserves the force selection order, repeated source indices and explicit
structure axis. The standalone `third_party.gromacs.evaluate_tpr` returns
the total and forces in one call and accepts an explicit executable. Energy
alone can be retrieved from a TPR with force output disabled. The retained
geometry and report refer to the compiled input at time zero. The portable
route qualifies the multi-molecule water/solute/ion profile separately from
additional interaction families.

The focused Linux/Python 3.14 campaign passed 202 pytest-receptor checks,
including the installed GROMACS 2026.3 double-precision controls, affected
OpenMM energy and force regressions, and four API doctests. The three altered
documentation notebooks executed and their output copies passed schema checks.

#### Multi-molecule acceptance on BindingMT 181L

The [replay](../devtools/scripts/replay_gromacs_solvated_181l_20261221.py)
rebuilds the initial 181L model from the pinned BindingMT input manifest and
verifies the OpenMM System digest before reading its particle terms. A detached
OpenMM copy normalizes force groups and uses NoCutoff for the table reader.
The GROMACS recipe independently declares the full periodic calculation. Its
GROMACS control uses the same PME input and initial positions for both TPRs.
The result tests parameter transport and single-point energy and forces.

The prepared TPR has 38,364 particles across 11,913 molecule occurrences,
including 11,902 rigid TIP3P waters and 9 chloride ions. GROMACS compiles four
molecule types. The 11,902 SETTLE terms and 1,337 solute constraints yield
37,043 distance targets. All target endpoints and lengths match the source.
The replay compares all 50,116 ordinary exclusion endpoints and the 6,927
active pair overrides. The ordered 8,952 nonzero torsions retain their
parameters and proper/improper classification. GROMACS prunes 2,788
zero-amplitude terms during compilation.
Saving and reopening as H5MSM retained the canonical particle table digest
`6090e7de903c3e5f304524b30711967e02ebfb49ed436b52db9ac39e13c467c7`.
Both TPRs use PME with an 80³ grid and a 1 nm cutoff. The recompiled TPR
returned the same total energy and a maximum force component difference of
2.91 × 10⁻¹¹ kJ/(mol·nm).

On Ixtlilton with Linux/Python 3.14 and GROMACS 2026.3 double precision,
the CPU replay took 37.25 s and peaked at 440,208 KiB RSS, including input
reconstruction. Stages measured 24.40 s for rebuilding the OpenMM input,
3.91 s for first TPR preparation, 1.11 s for parameter import and comparison,
1.25 s for H5MSM write and reopen, 2.90 s for recompilation, and 2.60 s for
both single-point evaluations. The TPR and H5MSM were 2,581,140 and 8,599,759
bytes, respectively. The focused campaign passed 215 pytest-receptor cases
including the existing OpenMM solvation, GROMACS trajectory and query controls.

```bash
run=$(mktemp -d)
trap 'rm -r -- "$run"' EXIT
export OMP_NUM_THREADS=1 OPENMM_CPU_THREADS=1 OPENBLAS_NUM_THREADS=1
python -B -m devtools.scripts.replay_gromacs_solvated_181l_20261221 \
    --bindingmt-data /fast_data_2/MolI/bindingmt/local_data \
    --gmx "$(command -v gmx_d)" --workdir "$run/181L"
```

The follow-up replay used a clean checkout of Forgejo `main` at
`f1c1b4c20f18d858922d87234830a5119007f897`. The native module was imported
from that checkout and matched the existing build
(`5141e6d6b88df2648605261147ab5f52701000b26ecf4b91fa6ca2d8528279b4`).
The parameter table digest stayed identical. Both compiled inputs returned
15,526,573.068890847 kJ/mol and matched force components within
1.46 × 10⁻¹¹ kJ/(mol·nm).

In the MDAnalysis 2.11 fixture set, the four `2lyz_gmx_2024`,
`2lyz_gmx_2024_4`, `2lyz_gmx_2025_0` and `2lyz_gmx_2026_0` TPRs
matched all 2,263 coordinate and velocity rows, atom names and 2,186
chemical edges. The `ala_nnpot_gmx_2026_0.tpr` control also matched all
23 rows and 22 edges, including connectivity-only entries with a
parameter index of −1. The public `[TPR, XTC]` control retains the
original topology when projecting the trajectory structures `[2, 0, 2]`.

The Linux/Python 3.14 source checks passed 282 targeted cases with
pytest-receptor, plus two writer doctests and the two standalone Rust XTC
tests. MDTraj independently decoded files written by both trajectory codecs.
A separate process blocked MDTraj and MDAnalysis for native read, write,
reopen and iteration. MDAnalysis independently checked the headers of four
TPRs from GROMACS 4.5.5, 2021 double precision and 2026 development fixtures.
These checks used an isolated compiled extension from the working source.

#### Evaluating ordered GROMACS trajectory selections

`third_party.gromacs.evaluate_tpr()` accepts a trajectory and a structure
selection. It evaluates the selected coordinates with one CPU
`gmx mdrun -rerun` process. A complete preparation map sends atoms to TPR
particle order and brings Cartesian forces back to source order. The
original geometry call keeps its scalar energy and two-dimensional forces.
Trajectory results carry an explicit structure axis. The runner uses
unique temporary observations aligned with the compiled force-output
interval. It verifies the count, time and order of both output streams,
the steps of the force records and the returned periodic boxes. Source
indices, times, boxes and coordinate digests remain available for audit.
The selected series and force output are resident and the batch is checked
against the numerical memory budget before reading the coordinates.

The [187L replay](../devtools/scripts/replay_gromacs_trajectory_187l_20261221.py)
uses the pinned BindingMT manifest and verifies the solvated OpenMM System
before preparing a GROMACS TPR with 38,280 particles. It compares three
controlled geometries and boxes in input order, then requests `[2, 0, 2]`.
The independent single-structure calls use a TRR in compiled particle order.
The replay checks that both occurrences of structure 2 return identical
forces in source order and that the same comparison holds for the
structure omitted by that selection.

```bash
run=$(mktemp -d)
trap 'rm -r -- "$run"' EXIT
export OMP_NUM_THREADS=1 OPENMM_CPU_THREADS=1 OPENBLAS_NUM_THREADS=1
python -B -m devtools.scripts.replay_gromacs_trajectory_187l_20261221 \
    --bindingmt-data /fast_data_2/MolI/bindingmt/local_data \
    --gmx "$(command -v gmx_d)" --workdir "$run/187L"
```

The timing phases distinguish the `mdrun` subprocess, which includes
GROMACS I/O, from selected-coordinate projection and file staging and
readback. One Linux/Python 3.14 run with GROMACS 2026.3 double precision
gave identical energies and a maximum force component difference of
2.91 × 10⁻¹¹ kJ/(mol·nm). Each timed route decoded the same requested
observations from a full-precision TRR of 2,756,652 bytes. The count for
each single-structure column sums all three independent calls.

| Measured work | One batch (s) | Three separate calls (s) |
| --- | ---: | ---: |
| End-to-end evaluation | 2.034 | 3.988 |
| `gmx mdrun`, including engine I/O | 1.363 | 2.688 |
| Coordinate projection and preparation | 0.161 | 0.331 |
| TPR and TRR staging and output parsing | 0.321 | 0.478 |
| GROMACS version, TPR settings and energy commands | 0.142 | 0.422 |

The ordered observation receipt binds these inputs and outputs by SHA-256.

| Field | Digest |
| --- | --- |
| Source-to-TPR atom map | `c603a716d59bcc42eaa4d24ce85bfef4a087ddf678fc0b66cd5a1f2bcc89baea` |
| Source coordinates in nm | `9bafbb505353ede6680f0d0c05a4ab57529e6e56d277ba781e1d167219e8d7ae` |
| Source boxes in nm | `8fb3e3d968980ff02b0beec690515d9667180ed820f8a50bd232801e2b3be6a4` |
| Returned energy in kJ/mol | `14de76932120b1a2bffe9935e34a7c446f0601b834706381607ac11887f2267b` |
| Returned forces in kJ/(mol·nm) | `8067a55cbe495d2e5d1ff0781e2694d3fcdbbb906d16fe9f1bba0434c429bb25` |

These phases exclude the reconstruction and compilation of the solvated
model from the timed comparison. The complete replay, which also checks
the three distinct structures, took 37.33 s and peaked at 414,432 KiB RSS.
The focused campaign passed 125 pytest-receptor checks. It covered repeated
structures and mapped forces with a non-default unit policy, native TRR and
TPR controls, the generic force query, and the Recorda receipts. The
corresponding course notebook executed and its output passed schema validation.

The measured transport phases give a reference for [native GROMACS H5MSM
trajectory output (#766)](https://git.uibcdf.org/MolI/molsysmt/issues/766).
An output comparison needs to isolate trajectory writing and reading at the
same output precision on longer trajectories.

#### Bundled 187L dynamics example and H5MSM transfer

`msm.systems["187L GROMACS"]` ships a standalone TOP, compiled TPR,
double-precision TRR and compressed XTC for the same 38,280-particle model.
The 20-step CPU run with GROMACS 2026.3 double precision produced structures
at steps 0, 10 and 20 with times 0, 0.01 and 0.02 ps. The coordinates and
cells have a common particle order. The largest XTC coordinate difference
from TRR was 0.00050088 nm. The prepared model uses PME, explicit SETTLE
water constraints and a finite steepest-descent relaxation. Its relaxation
ended at the step budget with a maximum force of 7,632 kJ/(mol·nm).
These samples demonstrate file interoperability.

The shipped TOP compiled to the same TPR bytes from the relaxed geometry
and recorded MDP. Replaying `[2, 0, 2]` against the shipped TRR recovered
the original MD potential energies exactly. Force components agreed
within 7.68 × 10⁻¹³ kJ/(mol·nm) against the pre-distribution GROMACS TRR
that also retained forces. Recorda preserved the ordered source indices.
The bundled TRR contains the coordinate series, steps, times and cells.
The [generation recipe](../molsysmt/data/_make/gromacs_187l.py) and
[artifact receipt](../molsysmt/data/gromacs/187l.json) record the inputs,
effective settings and committed hashes. The four files total 7,407,043 bytes.
An independent regeneration reproduced the TOP, TPR and XTC byte for byte.
The regenerated TRR retained identical steps, times and cells, with a
maximum coordinate difference of 4.45 × 10⁻¹⁵ nm. The catalog notebook
was executed and 77 targeted checks passed with pytest-receptor.

For the [H5MSM feasibility study](https://git.uibcdf.org/MolI/molsysmt/issues/766),
extend the same TPR to 200 steps with `gmx mdrun -nsteps 200` and keep its
21 coordinate samples in a double-precision TRR. The [benchmark script](../devtools/scripts/benchmark_gromacs_trajectory_h5msm.py)
reads blocks of four structures, stages the fixed TPR topology and chemical
state in each H5MSM and appends the coordinates, cells, steps and times.
Reopening each block recovered those fields exactly. The coordinate TRR
occupied 19.30 MB and the H5MSM outputs include the fixed molecular inventory.
The values below come from one CPU run. The write time covers appends and
flushes after initialization. The read time sums the public H5MSM
conversions over the same six blocks.

| H5MSM compression | Size (MB) | TRR decode (s) | H5MSM append (s) | H5MSM public read (s) |
| --- | ---: | ---: | ---: | ---: |
| LZF | 26.95 | 0.396 | 0.175 | 1.838 |
| gzip | 25.92 | 0.403 | 0.970 | 2.340 |
| None | 29.66 | 0.359 | 0.047 | 1.801 |

Fixed-inventory initialization took 0.217–0.240 s. The benchmark and
verification peaked at 253,052 KiB RSS. The next comparison should
separately measure engine-side output at the same geometry, precision,
topology coverage and flush policy to establish the cost and benefit of
a direct GROMACS writer.

#### Reading H5MD written by GROMACS

The conda-forge 2026.3 double-precision executable recognized H5MD but
rejected `mdrun -o 187l.h5md` because the binary was compiled without HDF5.
The Debian 2026.4-1 double-precision shared library also contains that
diagnostic and has no linked HDF5 dependency. On 21 December, the shared
Ixtlilton build pinned GitLab main at
`05a553da8ab70cec2657bb669adbc3927ba42d64` with double precision, CPU
AVX2 and HDF5 1.14.6. See
[MolI-Infraestructura #17](https://git.uibcdf.org/MolI/MolI-Infraestructura/issues/17)
for the installed prefix, evidence and build recipe.

The experimental [H5MD reader](../docs/content/user/tools/form/file/file_h5md.md)
was checked against the upstream `spc2-traj.h5md` and its companion TRR
from `src/testutils/simulationdatabase` in that source revision. It recovered
the six-particle trajectory's two positions, boxes, velocities, steps and
times exactly, including a repeated and reordered selection on each axis.
The selected series survived an H5MSM round trip in the same order, with
MDTraj, MDAnalysis, ParmEd and OpenMM blocked during the replay.
The reference SHA-256 values are
`5242aeb7c668776a0040625901f31d117fb6711f06749ab0e653c20053b1bae0` for H5MD
and `c026acf4e1792ed44f563ce7204ab047127c20241b7fc280fd0a5cf10c8cd25d`
for TRR. A separate adapter test composes the bundled 187L TPR with an
H5MD file constructed from its TRR, independently of the producer benchmark.
The test checks the original particle order and the Recorda trajectory leg.
The focused H5MD, H5MSM iterator, TRR, XTC and GROMACS replay campaign passed
182 checks with pytest-receptor. The form audit classified all 99 adapters
and found no unreachable attribute declarations.

**187L producer parity, 21 December 2026.** The shared binary ran the
bundled TPR twice on one CPU thread with `-reprod`. Both formats recorded
38,280 atoms at steps 0, 10 and 20. Positions, box, times, forces and
potential energy agreed exactly in this control. The files had no
velocity series. On Python 3.14.10, MolSysMT `847f5b107` composed the
original TPR with the GROMACS H5MD and reopened `[2, 0, 2]` from H5MSM
in that order. Force values were compared in the producer files.
Recorda recorded that the Structures projection omitted those samples.
The shared build keeps the input and output digests, trajectories and
journals in `qualification/187l/`.

**Paired 200-step benchmark, 21 December 2026.** The 187L benchmark used
the published reader in
[`35842b74e`](https://git.uibcdf.org/MolI/molsysmt/src/commit/35842b74efcce0f2bf06016541404d91137b7e3d).
The four single-thread
GROMACS runs used the same bundled TPR, with the format order reversed
between the two pairs. Each pair agreed exactly in positions, box, step,
time, forces and potential energy at all 21 observations. Both transfers
wrote uncompressed H5MSM in blocks of four with the fixed TPR inventory
and chemical state. Public conversions checked every retained row.
The combined TPR/trajectory replay also selected `[20, 0, 20]` through
Recorda and recovered those step labels in that order.

| Median per format across the two pairs | TRR | H5MD |
| --- | ---: | ---: |
| Full `mdrun` (s) | 50.58 | 51.86 |
| GROMACS trajectory-write activity (s) | 0.556 | 0.268 |
| Trajectory size (bytes) | 38,589,684 | 38,662,152 |
| Warm-cache decode of H5MSM fields (s) | 0.426 | 0.063 |
| H5MSM append and flush (s) | 0.045 | 0.048 |
| Public H5MSM readback (s) | 2.076 | 1.837 |

The trajectory-write timer includes common XTC output. GROMACS explicitly
flushes the TRR stream after each output and H5MD at checkpoint and close.
The benchmark measured a final file sync separately for both formats.
The H5MSM outputs contain 29,661,036 bytes each, with the common structural
series and fixed inventory. The producer files also contain forces.
The benchmark service peaked at 515.7 MiB with no swap. The focused
regression passed 26 tests with pytest-receptor. The
[recipe and shared receipt location](https://git.uibcdf.org/MolI/gromacs-integration/src/commit/2a2c3b8a8c7143dac3008783a4ce6bb7619606cf/README.md#reproducing-the-187l-trajectory-comparison)
retain the individual timings, file digests, logs, Recorda journals and
one pair of exact source trajectories. This control used the previously
bundled TPR. Qualification of TPRs produced by GitLab main remains separate.

**Direct H5MSM prototype, 21 December 2026.** The feasibility study in
[Forgejo #766](https://git.uibcdf.org/MolI/molsysmt/issues/766) added
`mdrun -o trajectory.h5msm` to the pinned experimental GROMACS build in
[gromacs-integration `1d117e0`](https://git.uibcdf.org/MolI/gromacs-integration/src/commit/1d117e0e963bd26d8cf8c2378226419346311097/README.md#direct-h5msm-output-experiment).
The writer uses the
[incremental H5MSM 1.0 Structures contract](h5msm_format.md#incremental-openmm-trajectories)
and emits positions, cell, time and signed 64-bit steps in the GROMACS
particle order. The first profile requires one simulation rank, HDF5 and
coordinate-only output.

The 187L control matched the uninterrupted TRR exactly at steps
`[0, 10, 20, 30, 40]`. MolSysMT `93532a1bf` reopened the H5MSM directly,
iterated a repeated structural selection, and recorded the composition
with the matching original TPR. Checkpoint restart with `-noappend`
wrote a new part and preserved the first one byte for byte. Both parts
matched the uninterrupted TRR exactly, with step 20 present in both.
The implementation rejected an existing target, a request for forces and
same-file checkpoint append. MolSysMT rejected the control with a
truncated cell series. The focused regression passed 233 tests through
pytest-receptor. Larger output benchmarks and same-file checkpoint
recovery remain separate acceptance work.

**Self-contained GROMACS output, 21 December 2026.** The optional
`-h5msm-template` route in
[gromacs-integration `dcec57d`](https://git.uibcdf.org/MolI/gromacs-integration/src/commit/dcec57d78d913525aad97e79826c5253a56778b4/README.md#self-contained-trajectories-with-a-compiled-inventory)
uses a template produced by MolSysMT from a supported TPR. Before creating
the output, GROMACS verifies the template's embedded TPR bytes against the
run input. It copies the stable inventory and single chemical state once,
then appends each structure together with its state association. The
resulting H5MSM 1.0 reopens as a MolSys from its path alone.

The 187L receiving check used a release TPR prepared by GROMACS 2026.3 and
the pinned patched 2028.0-dev build for dynamics. MolSysMT recovered all
38,280 atoms, 26,419 TPR-projected bonds and state index 0 at all five
steps. Positions, boxes, step labels and times matched TRR exactly.
Each new checkpoint part carried its own inventory and state map. The
same-inventory TPR with different bytes was rejected, as were a template
on the TRR route and same-file restart. Recorda captured template
preparation and independent reopening of the result. The focused
regression passed 288 tests with pytest-receptor.

#### GROMACS trajectory qualification checkpoint

**Measured on 21 December 2026.** Three single-threaded rotations on the
same 187L TPR compared TRR plus transfer, H5MD plus transfer and direct
H5MSM. All three routes reopened with the same 38,280 atoms, 26,419 bonds
and chemical state. For all 21 structures, positions, cells, step labels
and times agreed exactly. The common XTC and potential-energy output
matched byte for byte within each rotation. The coordinate-only profile
covered the fields shared by all three routes. Recorda retained the
template preparation and public reopening of each final result.

| Route | Median to a complete H5MSM (s) | Median with an existing template (s) |
| --- | ---: | ---: |
| TRR and transfer | 52.45 | 52.45 |
| H5MD and transfer | 53.64 | 53.64 |
| Direct H5MSM | 53.46 | 51.50 |

The total includes GROMACS execution, the producer file sync and any
transfer process. The first direct run also includes template preparation.
The three first-use ranges overlap. Direct output removes the intermediate
trajectory and transfer. See the [recipe and shared evidence](https://git.uibcdf.org/MolI/gromacs-integration/src/commit/01f2f25a80575101b2bca4ad139d293927cf5dac/README.md#three-routes-to-the-same-self-contained-h5msm)
for per-run timings, file digests, resource measurements and Recorda journals.

**MolSysViewer receiving.** Public `msm.view` on MolSysMT `a04424bae`
and MolSysViewer `5d9eab2d8` reopened the self-contained five-structure
GROMACS output. Python recovered the exact stable inventory, bonds,
positions, steps and state associations. A standalone export in Chromium
159 preserved the full atom count through the navigation sequence
`[0, 4, 0, 2, 0]`. The maximum coordinate error on 16 witness atoms
was 3.80 × 10⁻⁶ Å, and the browser reported zero page errors.
All 17 directed checks passed with pytest-receptor.

**Status of this GROMACS work package.** Ten milestones have functional
evidence. The preceding eight cover native XTC/TRR, TOP and supported TPR,
mechanics engine, demo and shared tooling, H5MD reading, direct
self-contained H5MSM with split restart, the three-route benchmark and
MolSysViewer receiving. The two following checks complete the planned
functional controls. The full patched build has been independently received
and installed in the shared Ixtlilton area.

1. **Same-file restart qualified on the complete shared build.**
   The [restart patch and control](https://git.uibcdf.org/MolI/gromacs-integration/src/commit/1b27f259020f76d056647090def19cbdfc7c9715/README.md#restarting-the-same-h5msm-from-a-checkpoint)
   under [#766](https://git.uibcdf.org/MolI/molsysmt/issues/766) store the
   committed structure count and boundary in the GROMACS checkpoint.
   GROMACS checks the original TPR and trajectory before changing the
   outputs, then rolls back uncommitted rows across the aligned datasets.
   The H5MSM 1.0 root remains compatible with the existing reader.
   In 187L, checkpoint steps 20 and 15 covered a complete trajectory tail,
   a partially written tail, and coordinate-only output. Each recovery
   retained the original file and reproduced `[0, 10, 20, 30, 40]`
   with exact positions, times and cells. The two self-contained
   recoveries preserved the topology, bonds and state for all five
   structures. A missing prefix, a changed retained row, a substituted
   trajectory, a different TPR and a changed output format all failed
   before modifying an existing file. The first run used four rebuilt
   translation units linked against the library for the same upstream
   revision. The complete executable subsequently repeated all eight
   controls using GitLab `05a553da8`, three verified patch layers and
   MolSysMT `e49630505`. The Linux/Python 3.14 receiving run recorded
   1571 passed with pytest-receptor. The
   [integration receipt and shared prefix](https://git.uibcdf.org/MolI/gromacs-integration/src/commit/e2d4c4cf6a11fff9cd293d398178d0335553827d/README.md#full-restart-build-on-ixtlilton)
   pin the archived TRR, H5MSM, Recorda operations and binary digests.
2. **TPX 140 qualified.** GROMACS GitLab `main` at `05a553da8` ran
   `grompp` to generate a double-precision, release-tagged 187L TPR,
   generation 29. The native reader now accepts the TPX 139 and 140
   layouts. TPX 139 moves output settings within the input record, and
   TPX 140 gives the existing second CMAP index a meaning. The structural
   layout and the already supported portable parameter subset remain valid.
   In 187L the 38,280 particle labels, 11,883 molecule occurrences and
   26,419 bonds agreed. All positions and the box matched GROMACS's dump
   within its printed rounding, and all velocities matched exactly. The
   native portable parameters and particle map had the same fingerprints
   as the bundled release TPR. All 39 directed tests passed with
   pytest-receptor. The fixture, independent dump and Recorda journal are
   retained with the [reproduction and receipt](https://git.uibcdf.org/MolI/gromacs-integration/src/commit/9151c4bc6aacfe0efac348325d256cd2cfbc3473/README.md#native-tpx-140-receiving).

#### Competitive scope for native trajectory and run-input I/O

| Reference | What it already provides | Target for MolSysMT |
| --- | --- | --- |
| [Molly 0.7](https://docs.rs/crate/molly/0.7.0) | Native Rust XTC reads and writes, classic and extended headers, and atom selection that can stop decompression early. | Compare against the pure Rust path with identical selection workloads. Measure the full native conversion separately. |
| [libxdrfile](https://github.com/chemfiles/xdrfile) and [MDTraj](https://mdtraj.readthedocs.io/en/latest/api/generated/mdtraj.formats.XTCTrajectoryFile.html) | Established C trajectory codecs and batch/selected array reads in MDTraj. | Retain these interoperability oracles. Qualify differential writing at the original precision and chunked reads through the public API. |
| [MDAnalysis 2.11 XDR](https://docs.mdanalysis.org/2.11.0/documentation_pages/lib/formats/libmdaxdr.html) and [TPR](https://docs.mdanalysis.org/2.11.0/documentation_pages/coordinates/TPR.html) | Indexed XTC/TRR, preallocated array reads, TRR force/velocity access, and TPR inventory and initial geometry. | Preserve file precision, field presence and atom correspondence through native H5MSM and Recorda. Qualify compiled mechanical parameters separately. |
| [Chemfiles 0.11](https://github.com/chemfiles/chemfiles/blob/master/CHANGELOG.md) | Native XTC/TRR, extended XTC and TPR read support. | Include it in the full interoperability matrix. Treat extended XTC and TPR import as baseline functionality. |

An isolated warm-cache probe on one Xeon E5-2630 v4 core used the same 51-structure
rhodopsin trajectory and fully decoded all 5,547 atoms of every requested
structure. Five measured runs followed one warm-up. The sequential case
read 408 structures over eight passes and the sparse case made 192
ordered requests with repeats. The Rust codec was compiled with
`rustc 1.100.0 -O` and reused one output buffer. MDTraj 1.11.2 and
MDAnalysis 2.11.0 returned arrays through their Python boundaries (MDTraj batches of 16 for
sequential reads, MDAnalysis one structure per call). Index creation was
outside timed intervals. The medians in structures/s were 4,494/4,246 for
native Rust, 2,026/1,995 for MDTraj and 2,686/2,718 for MDAnalysis. Checksums
of the decoded sample matched. The two stages to measure next are
same-boundary codec throughput against Molly and complete public conversion
including allocation, index setup, ordering and unit-bearing output.

Treat these rates as workload-specific. For XTC, measure early stop by
last selected atom, index reuse and differential write size across additional
trajectory families. Check that
unchanged records can be copied byte for byte when only the structure
order changes. For TRR, benchmark selective block reads and retention of
optional fields and double precision. The production comparison should
include sequential scans, sparse structure and atom selections,
first-query and warm-index latency, peak memory, write size and
independent readback at the original file precision.

**Performance boundary.** GROMACS evaluates the potential and forces in
its compiled engine. Python coordinates validation, file transport, process
execution and Recorda. Use MolSysMT's Rust backend for heavy local work on
atom and parameter inventories and result buffers. Reuse existing kernels
for compatible operations. For multiple structures, follow the
[chunked-execution contract](SCALABILITY.md) and preserve structure order
and memory bounds. Measure process startup, serialization, engine time and
reprojection separately on a large model and an ensemble. The single-point
replay qualifies numerical behavior and atom order.

**MolSysSuite ownership.** MolSysMT owns GROMACS formats and engine
integration. Its contract covers file readers, atom and structure
correspondence, units, boxes, time, model parameters and execution evidence.
MolSysViewer uses MolSysMT to load `.gro` and `.xtc` and owns presentation,
playback and interaction. A future live viewer follows the same boundary.
MolSysMT supplies the coordinates and their scientific context.

The existing MolSysViewer loader was exercised on the bundled rhodopsin
`.gro` and `.xtc` through its public Python API. It loaded 5,547 atoms and
source structures `[2, 0, 2]`, with times `[40, 0, 40]` ps. Coordinates
and cells agree exactly with the MDTraj reads. The receipt records both
repository revisions and the input digests. The control covers Python
loading and readback. Live streaming remains a direction for MolSysViewer
after 1.0, outside the scope of this check.

```python
import molsysmt as msm
import molsysviewer as msv

files = msm.systems["rhodopsin"]
view = msv.new_view(
    [files["md_1u19.gro"], files["md_1u19.xtc"]],
    structure_indices=[2, 0, 2],
)
assert view.get_coordinates().shape == (3, 5547, 3)
view.close()
```

The 134 focused trajectory, GROMACS topology and composition controls
passed with pytest-receptor on Linux/Python 3.14.10.

### Importing AMBER particles with ParmEd

**Implemented at [`0e8f9ace7`](https://git.uibcdf.org/MolI/molsysmt/src/commit/0e8f9ace7c0ebeb54e82aa669a46dc28d0cbbfa7).**
Use [the ParmEd operation](../docs/content/user/tools/third_party/parmed/index.md)
on the native inventory and one chemical state. Keep the provider reader
with the [form adapter](../molsysmt/form/parmed_Structure/_amber_parameters.py).
This replaces the private experiment below. Ordinary conversion, energy
queries and explicit storage remain separate. This operation transfers
a supplied potential. It cannot parameterize a new sequence.

**Observed on 16 December 2026.** ParmEd 4.3.1 supplies 1.2 and 2.0
in `AmberParm._load_dihedral_info` when the SCEE and SCNB columns are
absent. These values affect 1–4 electrostatics and Lennard-Jones terms
even when the corresponding torsion amplitude is zero. Require both
columns when any term supplies a 1–4 pair. Refuse unreviewed flags,
repeated sections and unsupported potential terms. The
[source controls](../tests/third_party/parmed/test_get_particle_parameters.py)
remove each column separately from a real LEaP file.

In dry pentalanine the [worked example](../docs/content/user/cookbook/delivering_coordinates.md#checking-amber-assignments-before-saving)
retained all 62 atoms in reverse native order with seven explicit cap
translations. The operation left the working particle table empty.
Changing line endings changed only the file digest. Moving coordinates
preserved the graph and table digests. Editing a live charge changed
the table digest. See [Recorda evidence](recorda_provenance.md#reading-amber-parameters).
A separate process blocking OpenMM, SimTK and OpenFF obtained matching
file and live particle digests for all 32 atoms of ACE–ALA–ALA–NME.
Blocking ParmEd left the public namespace importable. Requesting the
operation then raised `LibraryNotFoundError`.

The [force comparison](../tests/third_party/openmm/test_particle_transfer.py)
now reads seven LEaP files through the public API before native transport.
Compare two poses per peptide on OpenMM Reference, with absolute tolerances
of 1e−9 kJ/mol for energies and 1e−8 kJ/(mol nm) for Cartesian force
components. These are acceptance thresholds. Agreement with ParmEd
through the same evaluator cannot qualify a second energy engine.

**Reproduce at `0e8f9ace7`.** Use the [local resource controls](#repeating-the-mechanics-regression)
and the [LEaP setup](#comparing-ff14sb-with-parmed). Verify the local
Python and Rust module origins. Check for skipped optional providers.

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 OPENMM_CPU_THREADS=1 OPENMM_DEFAULT_PLATFORM=CPU \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
    NUMEXPR_NUM_THREADS=1 RAYON_NUM_THREADS=1 CUDA_VISIBLE_DEVICES="" \
    python -B -m pytest -p pytest_receptor.plugin -p no:cacheprovider \
    --receptor=llm --tb=short --doctest-modules -m "not heavy and not network" \
    tests/form/parmed_Structure tests/third_party/openmm/test_particle_transfer.py \
    tests/native/test_bonded_terms.py tests/native/test_particle_parameters.py \
    tests/native/test_particle_geometry.py tests/native/test_mechanical_parameter_sets.py \
    tests/form/file_h5msm/test_saved_parameter_sets.py \
    tests/form/file_h5msm/test_mechanics_interchange.py \
    tests/molecular_mechanics/test_import_amber_model.py tests/scientific_truth/external/ambertools \
    tests/topology/test_get_atom_name_correspondence.py \
    tests/build/test_get_residue_chemical_coverage.py tests/build/test_naming_preparation.py \
    tests/build/add_missing_terminal_cappings/test_cap_geometry.py \
    tests/build/build_peptide/test_naming_schemes.py tests/physchem/test_chemical_template_receptor.py \
    tests/molecular_mechanics/test_native_non_bonded_pairs.py \
    tests/molecular_mechanics/test_check_particle_charge.py tests/basic/test_mechanics_read_write.py \
    molsysmt/topology/get_atom_name_correspondence.py tests/third_party/parmed \
    molsysmt/third_party/parmed/get_particle_parameters.py tests/form/file_prmtop \
    devtools/tests/test_validate_docstrings.py devtools/tests/test_validate_api_stability.py \
    devtools/tests/test_validate_public_api_stability.py
```

The local run passed 799 tests without skips in 148 s. Its 102 warnings
covered OBC2 input parameters (90), unused stored parameters (7), short
contacts (4) and loss of atom columns during expansion (1). The cookbook
ran separately. A focused Sphinx check verified the new API and guide
links using the local suite sources. The full documentation build,
installed-package checks and platform matrix remain outstanding.

### Mapping AMBER particles to a chemical state

**Observed on 16 December 2026.** The earlier comparison reordered
the carrier before saving. A table with an identity map would then pass
without exercising a different native atom order. The [reader](../molsysmt/form/parmed_Structure/_amber_parameters.py)
now also accepts a native reference and a chemical state. Use the
[matching contract](forms_and_conversions.md#matching-a-nonperiodic-amberparm).
This was a private adapter experiment. A detached table alone cannot
identify its chemical state. Bind it explicitly through native storage.

The [axis check](../molsysmt/form/parmed_Structure/_amber_axis.py)
uses the same exact name and element matcher as
[get_atom_name_correspondence](../molsysmt/topology/get_atom_name_correspondence.py)
within aligned group occurrences. Atom IDs may repeat. Group index is
a supplied correspondence and group names must agree in order.
No chemical equivalence of reordered groups is inferred. Compare the
mapped endpoints with the selected state's bonds. An untyped edge
can establish a pair, while formal charges, bond order and stereochemistry
may remain unknown. The provider must supply stored atomic numbers.
ParmEd can otherwise assign elements from masses.

Compare packed AMBER Cartesian offsets, type references, multiplicities
and torsion signs with the live term lists. A changed angle or internal
torsion atom can evade both term counts and the exclusion check.
Preserve the order of live rows and effective coefficient values.
Reject stale assignments even if counts still agree.

**Two readers of the same file.** In solvent-free bundled pentalanine,
ParmEd preserved HH31 through HH33 on ACE and NME and CH3 on NME.
OpenMM 8.6.1 replaced them with H1 through H3 and C respectively
using its `pdbNames.xml` rules. The exact comparison rejects all
seven differences. With `match_terminal_caps=True`, check the complete
catalogued layouts before using the methyl labels. The [test](../tests/form/parmed_Structure/test_amber_parameters.py)
permutes the 62 atoms including two H atoms on one methyl, recovers
a 1–4 charge product without coordinates and rejects a mixed layout.
The native cap builder exercises the reverse spelling on ACE.
An independent process with OpenMM and OpenFF imports blocked also
mapped all 32 atoms of ACE–ALA–ALA–NME with ParmEd present.

**Energy and forces.** The [transport check](../tests/third_party/openmm/test_particle_transfer.py)
uses ACE and NME around A, AA, PP, AVP, K, E and AGA. Interleave the atom
axis, save a set, clear the working table, reopen H5MSM and pass the set
through the typed dictionary. Charge vectors matched ParmEd exactly.
The largest absolute residual against integer charge was 7.14e−9 e
rounded up. Use 1e−8 e only for the total in this comparison.

For the initial and a displaced pose of each peptide, put coordinates
in particle order and gather Cartesian forces in atom order. Compare
with ParmEd's own System using the independently known permutation.
Across 14 poses on OpenMM Reference the maximum absolute differences
were below 9.10e−13 kJ/mol and 2.19e−11 kJ/(mol nm). Both routes use
the same energy engine. The [state test](../tests/form/parmed_Structure/test_amber_parameters.py)
rejects a different bond graph, preserves the saved set after changing
coordinates and withholds it after editing a formal charge on its state.
See the [Recorda limits](recorda_provenance.md).

**Reproduce at `00b7b3ddd`.** Use the [16 December environment](#comparing-ff14sb-with-parmed)
with `tleap` on PATH, Recorda installed and the [local resource controls](#repeating-the-mechanics-regression).
Check the optional provider tests for skips.

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 OPENMM_CPU_THREADS=1 OPENMM_DEFAULT_PLATFORM=CPU \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
    NUMEXPR_NUM_THREADS=1 RAYON_NUM_THREADS=1 CUDA_VISIBLE_DEVICES="" \
    python -B -m pytest -p pytest_receptor.plugin -p no:cacheprovider \
    --receptor=llm --tb=short --doctest-modules -m "not network and not heavy" \
    tests/form/parmed_Structure/test_amber_parameters.py \
    tests/topology/test_get_atom_name_correspondence.py \
    tests/third_party/openmm/test_particle_transfer.py \
    molsysmt/topology/get_atom_name_correspondence.py tests/form/file_prmtop \
    tests/molecular_mechanics/test_import_amber_model.py \
    tests/native/test_mechanical_parameter_sets.py \
    tests/build/test_get_residue_chemical_coverage.py
```

The local selection passed 219 tests with 90 OBC2 and six unused
parameter warnings. An overlapping selection passed 719 tests with
102 warnings, including short contacts and attribute loss during
reconstruction. At that revision the [public reader](#importing-amber-particles-with-parmed),
installed-package validation and the platform matrix were outstanding.

### Reading AmberParm parameters directly

**Observed on 16 December 2026.** The private [ParmEd reader](../molsysmt/form/parmed_Structure/_amber_parameters.py)
reads a populated, nonperiodic AmberParm in provider order. It returns
a detached particle table for an unconstrained additive potential with
one massive particle per atom. It does not assign a force field, create
an OpenMM System or bind parameters to a MolSys. The existing public
conversion and charge import retain their own contracts.

The [term checks](../tests/form/parmed_Structure/test_amber_parameters.py)
compare inventory counts, inspect assigned values and check one-based
exclusions against the bond graph and individual 1–4 carriers. Missing
assignments, pair overrides, additional exclusions, 12–6–4 coefficients
and unsupported terms are rejected. Keep the AMBER harmonic factor of
two and all 67 ordered torsions for the [ff14SB control](#comparing-ff14sb-with-parmed).
The stored charge sum is about −5.49e−10 e. The 1e−9 e tolerance in
this example applies only to its total. Each transported charge must
equal the corresponding ParmEd value exactly.

The [transport comparison](../tests/third_party/openmm/test_particle_transfer.py)
explicitly reorders a carrier, saves a set on it, reopens H5MSM and
passes through the typed dictionary before measuring the potential on
three poses. Direct evaluation of the table before storage against
ParmEd's own System gave maximum absolute differences of 1.99e−13 kJ/mol
and 1.03e−12 kJ/(mol nm). Both evaluations used OpenMM Reference.

A separate local check compared these constructions on seven ff14SB
sequences with ACE and NME around A, V, P, AG, AP, PP and AVP. For each
sequence use coordinates from LEaP, native construction and native
attachment to the uncapped peptide. Match group index and atom name,
mapping ACE HH31 through HH33 to H1 through H3 for this comparison only.
Across the 21 poses, energy differences were below 6.26e−13 kJ/mol and
Cartesian force differences below 2.19e−11 kJ/(mol nm). Even the LEaP
AVP pose had a VAL HG23 to PRO HD2 distance of 0.0576 nm. Check
geometry independently of agreement between potentials.

Use the [same local environment](#comparing-ff14sb-with-parmed) with
`tleap` on PATH. This subset includes the transport comparison.

```bash
python -m pytest --receptor=llm --tb=short \
    tests/form/parmed_Structure/test_amber_parameters.py \
    tests/third_party/openmm/test_particle_transfer.py
```

The wider selection at `05d119d6e` passed 414 tests including ParmEd,
native particle tables, H5MSM, AMBER model import and transfer.
There were 90 OBC2 warnings and seven unused-parameter warnings.
These local selections overlap. Full documentation builds, installed
qualification and remote CI remain pending.

### Comparing ff14SB with ParmEd

The [independent reference](../tests/conftest.py) runs a literal
`sequence { ACE ALA NME }` under `leaprc.protein.ff14SB`. The
[comparison](../tests/third_party/openmm/test_particle_transfer.py)
reads the resulting prmtop with ParmEd and uses a separate AMBER14
XML assignment on the heavy-atoms-first MolSys. Derive both maps by
group index and atom name, unique for this fixture. Save the XML
parameters against the native state, clear the working values, recover
through H5MSM and the typed dictionary, and build a fresh System.
Compare on the same three poses in each order. Both evaluations use
OpenMM Reference, NoCutoff, no constraints and no center-of-mass
remover. This isolates the assignments and transport. It does not
compare two independent energy kernels.

**Term checks.** Compare all 22 masses, charges and Lennard-Jones
parameters, 21 bonds and 36 angles. The AMBER harmonic constants
multiply a full squared displacement. Multiply by two when converting
to the native half-spring convention, with 4.184 kJ per kcal and ten
angstroms per nm. Use full tuple reversal only when matching ordered
torsions. Keep the multiplicity of repeated rows and the four ordered
impropers. The XML force leaves their chemical roles unknown.

ParmEd has 67 dihedral rows, of which 42 contribute nonzero amplitudes.
The others still matter. Of the 41 rows with `ignore_end=False`, 17
have zero amplitude. Recover the endpoint pairs before considering
any removal of zero-energy terms. The raw one-based exclusion list
contains 98 real pairs and one zero placeholder. Check the 57 fully
excluded pairs and 41 modified pairs, with the charge product divided
by SCEE = 1.2 and the 1–4 well depth divided by SCNB = 2.

**Measured on Linux with Python 3.14.10, ParmEd 4.3.1, OpenMM 8.6.1
and AmberClassic `656e5c6f`.** The first two numeric columns use kJ/mol.
Force errors are maximum absolute Cartesian differences in kJ/(mol nm).

| Backbone angles in degrees | XML after transport | LEaP through ParmEd | Raw force error | Force error after matching angular precision |
| --- | ---: | ---: | ---: | ---: |
| Input | −38.2267941331 | −38.2267688385 | 0.003776 | 1.43e-6 |
| −67, −41 | −45.4397386426 | −45.4397004968 | 0.003174 | 1.74e-6 |
| −110, 130 | −58.0698695530 | −58.0698387673 | 0.003174 | 7.77e-7 |

The largest absolute energy difference was 3.82e-5 kJ/mol. AmberClassic
[defines DEGTORAD](https://github.com/Amber-MD/AmberClassic/blob/656e5c6fcb05149e6aa936e1d69d1426b37ea3c7/src/leap/basics.h#L305)
as 0.0174533 and [applies it](https://github.com/Amber-MD/AmberClassic/blob/656e5c6fcb05149e6aa936e1d69d1426b37ea3c7/src/leap/amber.c#L281)
to angular inputs. Thus a 180° phase becomes 3.141594 radians.
The test also accounts for E16.8 storage of torsion amplitudes in
kcal/mol. Repeating the measurement on a diagnostic copy with only
angle targets and phases at LEaP precision reduced the maximum energy
difference to 6.77e-7 kJ/mol. The [direct reader](#reading-amberparm-parameters-directly)
keeps actual values. Never apply the diagnostic rounding to production data.

Comparing XML with its own native round trip gave maximum differences
of 7.11e-15 kJ/mol and 3.42e-13 kJ/(mol nm), both unconstrained and with
HBonds. The first serialized torsion now has zero energy and derivative
at trans. The amplitude edit test uses a named phi quartet at −67° and
−110° and checks the analytic change and unaffected force rows.

Use the development interpreter with ParmEd, Recorda, OpenMM and a
working `tleap` on PATH. On Ixtlilton the local AmberClassic checkout
supplied the executable via `export PATH="$HOME/repos@others/AmberClassic/bin:$PATH"`.
Check the pass count because missing optional providers can skip tests.

```bash
python -m pytest --receptor=llm --tb=short --doctest-modules \
    tests/third_party/openmm/test_particle_transfer.py \
    tests/build/build_peptide/test_amide_geometry.py \
    tests/scientific_truth/external/ambertools molsysmt/build/build_peptide.py
```

**Local regression at `f27ea27cb`.** The command above passed all 68
tests with six warnings about unused stored parameters. Separate
overlapping selections passed 370 peptide and terminal construction
checks, 1,907 mechanics and integration checks, and 437 documentation
and workflow checks. The last two excluded heavy and network cases.
The construction selection included peptide parity. The nine updated
[scenes](notebook_compilation_and_visualization.md) rendered in headless
Chrome with the shared runtime. This leaves the full Sphinx build,
interactive review, remote CI and platform matrix outstanding.

### Transferring the AceAlaNme potential

**Historical pose.** The measurements below precede the [amide placement
correction](#placing-the-amide-nitrogen). Use the [ParmEd comparison](#comparing-ff14sb-with-parmed)
for current values and the updated edit control.

The first [explicit OpenMM transfer](forms_and_conversions.md#transferring-an-openmm-potential)
starts with the AMBER14 XML model of AceAlaNme. Use a nonperiodic
NoCutoff potential, no constraints and no center-of-mass motion remover.
The [integrated control](../tests/third_party/openmm/test_particle_transfer.py)
places heavy atoms first, checks the actual map against the fixture's unique
labels, stores the table on a copy and saves it against the chemical state.
Clear the working table before H5MSM 1.0 transport. Retrieve the saved set
and use the versioned mechanics dictionary to build a fresh System.
The [worked example](../docs/content/user/cookbook/delivering_coordinates.md#reusing-a-potential-after-saving-the-peptide)
shows how to follow the content digest across both operations.

On OpenMM 8.6.1 Reference the masses and serialized individual forces agreed
with direct OpenMM AMBER14 construction on the same exported topology.
There were 22 particles, 21 bonds, 36 angles, 42 unlabeled torsions and
98 explicit exceptions. All 231 pair queries agreed, including 57 excluded
and 41 modified pairs. Compare the neutral particle total with an explicit
zero reference. The original model stays independent of edits to the table.

| Backbone torsions in degrees | Energy in kJ/mol | Absolute energy difference in kJ/mol | Largest absolute Cartesian force difference in kJ/(mol nm) |
| --- | ---: | ---: | ---: |
| Input pose | 938.6888434641 | 1.14e-13 | 3.64e-12 |
| −67, −41 | 938.3877146682 | 0 | 1.82e-12 |
| −110, 130 | 940.0363948782 | 0 | 9.10e-13 |

These measurements use float64 inputs and the same Reference platform.
The tests allow 1e-10 kJ/mol and 1e-9 kJ/(mol nm) absolute differences
for summation order. Central differences of the direct reference energy
with displacements of ±1e-6 nm give a separate check on sign, units and
correspondence for all 198 Cartesian components. The largest deviation
was 2.64e-6 kJ/(mol nm) against a 1e-5 absolute tolerance. A changed
torsional amplitude changed both energy and forces. This establishes
transport for the tested potential. It cannot validate AMBER14 itself,
trajectory equivalence, other platforms or untested force families.

```bash
python -m pytest --receptor=llm --tb=short --doctest-modules \
    tests/third_party/openmm/test_particle_transfer.py \
    molsysmt/third_party/openmm/get_particle_parameters.py \
    molsysmt/third_party/openmm/build_system_from_particle_parameters.py
```

The focused command passed 38 tests for `0be94fb1a`. A wider local
selection passed 1,566 tests on Linux, Python 3.14.10 and OpenMM 8.6.1
before the reporter changes below. It covered the OpenMM bridge and
reporters, native mechanics, H5MSM, argument validation, pair queries,
energy, forces, on-demand minimization and four builder and verifier
docstrings. Of 94 warnings, 87 identified unused assignments and seven
reported H5MSM 0.4 input. These selections overlap. Installed packages
and the deferred platform matrix remain unqualified.

### Transferring distance constraints

The [full potential control](../tests/third_party/openmm/test_particle_transfer.py)
now runs both AMBER14 NoCutoff variants on the same heavy-atoms-first
source. The constrained variant keeps 9 of the 21 harmonic stretches and
adds 12 distance constraints. Each pair involves hydrogen and has the
equilibrium distance from the corresponding unconstrained stretch.
The number of mechanical degrees of freedom drops from 66 to 54 without
center-of-mass removal. Both variants have 36 angles, 42 torsions and
98 nonbonded exceptions. Readback after H5MSM 1.0 and typed dictionary
transport preserves each ordered pair and distance. The direct OpenMM
reference and reconstructed models agree on every particle mass and
individual force XML.

For the three historical poses before the amide correction, the constrained Reference
energies were 938.6888434620, 938.3877146661 and 940.0363948760 kJ/mol.
Maximum transfer differences were 1.14e-13 kJ/mol and 3.64e-12 kJ/(mol nm).
Central differences of the potential on the 198 Cartesian components
agreed within 2.19e-6 kJ/(mol nm). Positions in this comparison were
identical and unprojected. These derivatives exclude constraint impulses.

The prepared positions already nearly satisfy the distances. Stretch
the first constrained pair by 5% before applying constraints at 1e-10
relative tolerance. The reconstructed positions agreed exactly with
OpenMM Reference and the largest absolute distance residual was
7.69e-13 nm. Increasing the first target by 0.1 angstrom changed its
projected distance from 0.109 to 0.119 nm. At identical unprojected
positions it left the potential energy and Cartesian forces unchanged.
An independent control keeps a harmonic stretch on a constrained pair.

The [rigid TIP3P control](../tests/third_party/openmm/test_rigid_water.py)
uses `constraints="none"` with `rigid_water=True`. The mapped System has
two O–H distances of 0.09572 nm and one H–H distance of approximately
0.15139006545 nm, reproduced from the 104.52 degree angle. There are two
chemical bonds, zero harmonic stretches and six degrees of freedom.
The [transfer contract](forms_and_conversions.md#transferring-an-openmm-potential)
keeps these inventories independent.

```bash
python -m pytest --receptor=llm --tb=short --doctest-modules \
    tests/third_party/openmm/test_particle_transfer.py \
    tests/third_party/openmm/test_rigid_water.py \
    molsysmt/third_party/openmm/get_particle_parameters.py \
    molsysmt/third_party/openmm/build_system_from_particle_parameters.py
```

The focused command passed 47 tests for `cf17797e3`. A wider selection
passed 1,598 tests on Linux with Python 3.14.10 and OpenMM 8.6.1.
It covered the OpenMM adapters, native mechanics, H5MSM and dictionary
transport, argument checks, energy, forces, minimization, degree counting
and Recorda. Of 89 warnings, 88 identified unused working parameters and
one came from a legacy H5MSM 0.4 input. Both the
[tool example](../docs/content/user/tools/third_party/openmm/index.md#transferring-a-complete-potential)
and the [cookbook example](../docs/content/user/cookbook/delivering_coordinates.md#reusing-a-potential-after-saving-the-peptide)
ran successfully. The test selections overlap. Installed packages and the
deferred platform matrix remain unqualified.

### Transferring mapped virtual sites

The [transfer controls](../tests/third_party/openmm/test_particle_transfer.py)
prepare two waters per model with `build.add_missing_virtual_sites`.
Both start from the first six atoms of the 1 nm water box. Interleave
the two groups on the prepared axis, then build with `rigid_water=True`,
`constraints="none"`, `remove_cm_motion=False` and NoCutoff. The complete
atom map includes the elementless entries. Keep the original System as
the reference. Save the native table against the chemical state, clear
the working table and recover the saved one through H5MSM 1.0 and
`MolecularMechanicsDict` 1.0. Build a fresh System from those values.

Each dimer has four chemical bonds, six distance constraints and twelve
degrees of freedom. AMBER14/TIP4P-Ew has eight particles, two weighted
sites at −1.04844 e and twelve exceptions. CHARMM36/TIP5P has ten particles,
four local frame sites at −0.241 e and twenty exceptions. The
[XML coefficients](forms_and_conversions.md#tabulated-lennard-jones-interactions)
recover the TIP5P oxygen σ of 0.3119570951440212 nm and ε of 0.66944 kJ/mol.
Retain the standard force's inactive σ for H and the sites. The original
System carries its Lennard-Jones contribution separately. Rebuilding
changes the force layout and the scope of standard-force-only queries.

**Observed on OpenMM 8.6.1 Reference.** Set the site rows to zero, project
the rigid triangles at relative tolerance 1e-10 and compare positions.
Both reconstructions reproduced the projected positions exactly. Translate
the second water by (0.12, 0.05, −0.14) nm to make a second pose. Reset
site rows before each measurement. Recompute them after every parent
displacement, without projecting the perturbed distances. The two O–O
distances were approximately 0.51090834 and 0.32079618 nm.

| Model | Reference energies in kJ/mol | Largest energy error in kJ/mol | Largest force error in kJ/(mol nm) | Largest parent force error against central differences in kJ/(mol nm) |
| --- | --- | ---: | ---: | ---: |
| TIP4P-Ew | −1.7243121385, −6.3467282175 | 0 | 0 | 7.04e-8 |
| TIP5P | −1.7087629059, −6.5207415481 | 8.88e-15 | 5.68e-14 | 5.73e-8 |

Central differences use ±1e-6 nm on each of the 18 parent components
per pose. Every site carried a nonzero force. The six parent forces
alone summed to zero within 5.69e-14 kJ/(mol nm) per component.
The [single water probe](../tests/third_party/openmm/test_rigid_water.py)
also isolates the force on the sites with a known external potential.
These checks exercise geometry and parameter transfer. They do not
qualify water thermodynamics, dynamics or other platforms.

**Position edits.** Before `a1b6e00a5`, private energy and force evaluations
could reuse stale site positions. The [analytic control](../tests/molecular_mechanics/test_virtual_site_evaluation.py)
uses weights 0.25 and 0.75 on parents at x = 0.1 and 0.5 nm. The site
belongs at 0.4 nm. With a supplied value of 0.9 nm and U = 50 x² in
kJ/mol for x in nm, the previous calculation returned 40.5 kJ/mol.
Recomputing the site gives 8 kJ/mol and parent forces of −10 and −30
kJ/(mol nm). The original coordinates and the off-target parent distance
stay unchanged. A live Context retains the original 40.5 kJ/mol until
its owner refreshes the site. See the [policy and digests](recorda_provenance.md)
and the [worked example](../docs/content/user/cookbook/delivering_coordinates.md#evaluating-a-water-pair-with-virtual-sites).

```bash
python -m pytest --receptor=llm --tb=short --doctest-modules \
    tests/third_party/openmm/test_particle_transfer.py \
    molsysmt/third_party/openmm/get_particle_parameters.py \
    molsysmt/third_party/openmm/build_system_from_particle_parameters.py \
    tests/third_party/openmm/test_rigid_water.py \
    tests/molecular_mechanics/test_import_amber_model.py \
    tests/third_party/openmm/test_tabulated_lj.py \
    tests/molecular_mechanics/test_virtual_site_evaluation.py
```

The focused command passed 105 tests at `4095345b1`. An overlapping wider
selection passed 1,717 tests on Linux with Python 3.14.10 and OpenMM 8.6.1. It
included OpenMM adapters, native mechanics, H5MSM, typed dictionaries,
argument validation, energy, force, minimization, site preparation and
Recorda checks. Of 179 warnings, 90 concerned OBC2 parameters in AMBER
tests, 88 disclosed unused assignments and one reported H5MSM 0.4 input.
The two peptide examples and the water example ran locally. Installed
packages and the deferred platform matrix remain unqualified.

### Keeping the original water atoms

**Observed on 16 December 2026.** The [transfer tests](../tests/third_party/openmm/test_particle_transfer.py)
now interleave the two waters before preparation and again after adding
sites. Pass both maps to the builder. Read once on the prepared inventory
and once with `reference_molecular_system` set to the original six atoms.
The [adapter contract](forms_and_conversions.md#transferring-an-openmm-potential)
requires one state in each system. Preparation preserves the declaration
of chemical connectivity because the additional sites have no bonds.
The original inventory has four bonds. Its table retains six constraints
and two or four additional particles. No schema change is required.

For the original axis, check the ordered maps against the known layout,
including `-1` for each new site. Save against the chemical state, clear
the working values and recover through H5MSM and the typed dictionary.
Compare the
[particle digest](recorda_provenance.md) on the read and rebuild records. Charge is neutral over all
particles. Summing only the six mapped rows gives +2.09688 e for TIP4P-Ew
and +0.964 e for TIP5P. A later change in formal charge makes the saved
set stale. The controls reject an altered map, a missing or replaced
hydrogen, changed chemistry and unassigned independent particles.

**Local numerical control.** Use the initial box positions and the
same translation as in the [prepared pair](#transferring-mapped-virtual-sites).
Here the parent distances are left as supplied. Use the forward map
to set the six positions in a live Reference Context and call
`computeVirtualSites()`. Gather those six forces in reference atom order.
Use independent fixture indices when displacing parent coordinates
by ±1e-6 nm in the original System. Repeat for both poses.

| Model | Energies in kJ/mol | Largest energy error in kJ/mol | Largest force error in kJ/(mol nm) | Largest force error against central differences in kJ/(mol nm) |
| --- | --- | ---: | ---: | ---: |
| TIP4P-Ew | −1.7380287230, −6.7965855773 | 0 | 0 | 1.043e-7 |
| TIP5P | −1.7014290705, −6.6928457032 | 3.553e-15 | 5.684e-14 | 6.676e-8 |

The [worked example](../docs/content/user/cookbook/delivering_coordinates.md#evaluating-a-water-pair-with-virtual-sites)
uses the ordered input and the temporary prepared copy. It also
checks the Recorda correspondence and compares a private evaluation
with the rebuilt Context. The explicit map and the call to refresh
dependent positions remain the caller's responsibility on a live Context.

```bash
python -m pytest --receptor=llm --tb=short --doctest-modules \
    tests/third_party/openmm/test_particle_transfer.py \
    molsysmt/third_party/openmm/get_particle_parameters.py \
    molsysmt/third_party/openmm/build_system_from_particle_parameters.py \
    tests/third_party/openmm/test_rigid_water.py \
    tests/molecular_mechanics/test_import_amber_model.py \
    tests/third_party/openmm/test_tabulated_lj.py \
    tests/molecular_mechanics/test_virtual_site_evaluation.py \
    tests/build/test_add_missing_virtual_sites.py \
    molsysmt/build/add_missing_virtual_sites.py \
    molsysmt/third_party/openmm/build_parameterized_system.py \
    molsysmt/third_party/openmm/verify_parameterized_system.py \
    tests/third_party/openmm/test_parameterized_particle_order.py
```

The focused command passed 138 tests at `894060178` on Linux with
Python 3.14.10 and OpenMM 8.6.1. The overlapping wider selection covered
the same areas as the [prepared pair regression](#transferring-mapped-virtual-sites)
and the site preparation doctest. It passed 1,731 tests with the same
179 warnings before the final two charge assertions were added to the
focused test. Both peptide examples and the six-atom cookbook example
ran locally. The installed distribution and remote matrix remain untested
at this revision. Forgejo still lists #762 and the [historical charge
audit](https://git.uibcdf.org/MolI/molsysmt/issues/764) as open.

### Writing OpenMM trajectories

The [reporter](../molsysmt/third_party/openmm/reporters/h5msm.py)
now uses the [incremental H5MSM 1.0 contract](h5msm_format.md#incremental-openmm-trajectories).
The older 0.4 code marked full-system temperature as derivable while
native conversion returned no series. With selected atoms all eleven
Trp-Cage values were unwritten zeros. Closing after four of six planned
steps could also leave extra coordinate rows. The intermediate fix at
`832aaf0a3` addressed these failures before migrating the file layout.
Use the simulation log for suspect older data.

The [new controls](../tests/third_party/openmm/reporters/test_H5MSMReporter.py)
compare temperatures and both energies with OpenMM StateDataReporter for
a constrained 304-atom system and a three-atom selection. A separate Drude
control distinguishes the integrator temperature from the naive kinetic
estimate. A simulation starting at step 1 changes its time step and box
between calls. Read back steps 1, 2 and 4 at 0.500, 0.501 and 0.505 ps.
A simulated error between extending the series and assigning the state
checks the surviving prefix after close. Also test open-ended runs,
automatic closing and the optional [Recorda summary](recorda_provenance.md#recording-an-openmm-trajectory).

```bash
python -m pytest --receptor=llm --tb=short -m "not network and not heavy" \
    tests/third_party/openmm/reporters tests/molecular_mechanics/get_degrees_of_freedom \
    tests/form/file_h5msm tests/documentation/test_openmm_form_references.py \
    --doctest-modules molsysmt/third_party/openmm/reporters/h5msm.py \
    tests/third_party/openmm/test_particle_transfer.py \
    molsysmt/third_party/openmm/get_particle_parameters.py \
    molsysmt/third_party/openmm/build_system_from_particle_parameters.py
```

With the reporter implementation in `067700319`, the command passed
1,633 tests on Linux with Python 3.14.10 and OpenMM 8.6.1. The final
reporter and API validation selection passed 45 tests after adding
explicit checks on the return value of repeated closes. Of 199 warnings
in the larger selection, 192 came from old 0.3 and 0.4 input
fixtures and seven identified unused mechanical assignments. Two initial
failures in 0.6 precision tests expected the dtype of the assignment
input after the native setter had already normalized it. The
[revised controls](../tests/form/file_h5msm/test_modular_precision_options.py)
check both a directly declared float32 table and a normalized nullable
Float64 column before and after 0.6 and 1.0 storage. The charge setter
and its storage codec were unchanged.

A separate OpenMM Reference observation used three argon particles in
a 3 nm cubic box, a 1 nm periodic cutoff, LangevinMiddle at 300 K with
1/ps friction and a 1 fs step, and a Monte Carlo barostat at 1 bar
attempting a move every step. Over steps 0 to 100 sampled every five
steps, all 21 boxes were distinct. On reopening, all positions,
velocities, times, boxes and both energy series agreed exactly with
corresponding Context snapshots using periodic imaging. This checks
recording fidelity only. The editable build reported
`creator_version=0.23.0+1045.gbe9aadc06` despite later source changes.
Use the Git revision to identify the source and the root `version`
attribute to identify H5MSM 1.0.

### Checking the total particle charge

The experimental [native operation](../molsysmt/molecular_mechanics/check_particle_charge.py)
follows the [evidence contract](CORE_SPECIFICATION.md#mechanical-evidence-and-edits).
The [analytic control](../tests/scientific_truth/molecular_mechanics/test_particle_charge.py)
uses mapped charges of +0.75 and +0.5 e against a chemical total of +1 e.
Changing only the extra particle from −0.25 to −0.375 e changes the
residual from zero to −0.125 e. The [regression tests](../tests/molecular_mechanics/test_check_particle_charge.py)
also cover permutation, H5MSM, saved alternatives, missing assignments,
broken maps, effective charge and Recorda readback. Reproduce them with
Recorda installed in the development environment.

```bash
python -m pytest --receptor=llm --tb=short \
    tests/molecular_mechanics/test_check_particle_charge.py \
    tests/scientific_truth/molecular_mechanics/test_particle_charge.py \
    molsysmt/molecular_mechanics/check_particle_charge.py
```

The [tutorial](../docs/content/user/tools/molecular_mechanics/check_particle_charge.md)
shows how to choose an independent reference and an absolute tolerance.
The default of 10⁻⁶ e assumes high-precision values. Rounded force-field
tables may need a different bound justified by their precision.

**Remaining design under [#762](https://git.uibcdf.org/MolI/molsysmt/issues/762).**

1. Verify the fate of complete inventories across remaining engine-specific
   edits. A charge comparison on a projected subset cannot certify the parent.
2. Qualify each adapter with round trips, map checks and comparisons of
   effective parameters, energies and forces on the same coordinates.
   OpenMM System inspection alone cannot reconstruct model provenance.
   For ParmEd, verify parameter tables and exclusions beyond stored labels.
   For OpenFF, distinguish Toolkit chemistry from Interchange parameter
   collections. See the [nonperiodic comparison](#comparing-openff-interchange-potentials).
   Require explicit rejection or a documented loss report for unsupported
   forces. Keep engine instances out of the portable payload.

### Ownership of the sixteen exports

The table covers the original sixteen exports at the handoff.
`check_particle_charge` is the seventeenth. Its result has a physical
meaning independent of a provider. Keep it in `molecular_mechanics`.

Choose the public location by what callers must supply and what the result
promises. A single implemented engine can deliver a general measurement.
A required OpenMM type, force class or serialization format makes an
operation specific to that bridge. AMBER names alone do not decide ownership.

| Original export in `molecular_mechanics` | Public home | Reason and work required |
| --- | --- | --- |
| `get_potential_energy` | Keep | The result is energy. Isolate provider-specific force groups and platform checks. |
| `get_non_bonded_potential_energy` | Keep | The [live calculation](#live-nonbonded-energy) uses the current box and global parameters. [Native atom sets](#assigning-virtual-sites-to-nonbonded-selections) resolve extra sites before the same adapter applies subset masks. |
| `get_forces` | Keep | Preserve selection order, structure axes, vector or magnitude and units. |
| `get_degrees_of_freedom` | Keep | The definition is physical. Isolate OpenMM mass, constraint, virtual-site and centre-of-mass inspection. |
| `get_engine_forcefield` | Keep | A resource-name lookup across OpenMM and LEaP. Neither engine needs to be loaded to look up names. |
| `get_model_recipe` | Keep | Distinguish requested settings from inspected ones. Retain unknown construction provenance for supplied engine objects. |
| `potential_energy_minimization` | Keep | The input selection, physical result and stopping evidence belong here. Let the adapter verify the execution model and prepare a working copy. |
| `get_non_bonded_pair_parameters` | Keep with an adapter | The [native route](../molsysmt/molecular_mechanics/get_non_bonded_pair_parameters.py) reads stored parameters. The OpenMM route requires the XML builder's tagged topology and immediate map. |
| `get_non_bonded_partition_energies` | Keep with an adapter | Share the blocked sum between [native partitions](#counting-particle-pairs-in-native-partitions) and [mapped forces](#nonbonded-queries). Retain only crossed exceptions. A verified PME model alone does not establish that pair decomposition is supported. |
| `import_amber_model` | `third_party.openmm.amber` | Produces an OpenMM System with a specific OBC2/ACE profile, force groups and XML digest. |
| `get_amber_polar_model` | `third_party.openmm.amber` | Alters the surface term of an OpenMM GBSAOBCForce in a copy. |
| `build_solvated_amber_model` | `third_party.openmm.amber` | Constructs a separate constrained PME System. Keep geometry and ion placement in `build.solvate`. |
| `verify_solvated_amber_model` | `third_party.openmm.amber` | Recompiles and compares OpenMM terms and serialization against the dry inputs. Keep it with its producer. |
| `derive_amber_partner_models` | `third_party.openmm.amber` for the current contract | Uses ParmEd to derive topologies, then imports and verifies OpenMM models. A standalone file projection would have a narrower contract. |
| `compare_amber_parameter_inheritance` | `third_party.openmm.amber` for the current contract | The comparison combines original ParmEd terms with effective OpenMM parameters. Preserve ordered impropers, pair exceptions and the reported axes. |
| `export_amber_coordinates` | `third_party.openmm.amber` for the current contract | Verifies the imported System and gathers a mapped pose before file publication and readback. Independent coordinate encoding belongs with [file adapters](../molsysmt/form/file_inpcrd/). |

### A concrete failure with fixed solute atoms

[Forgejo #759](https://git.uibcdf.org/MolI/molsysmt/issues/759) records the
consumer calls. Before the adapter, repeating them with the [permuted test fixture](../tests/molecular_mechanics/test_solvated_amber_model.py)
at charge +1 e and structure 1 gave 62 solute and 3334 added particles.
Verification passed. Passing the returned dictionary directly to local
minimization raised `ArgumentError` with cause `KeyError("atom_map")`.
The [fixed-particle builder](../molsysmt/third_party/openmm/build_system_with_fixed_particles.py)
separately rejected the 3365 constraints. Neither call ran minimization.

To inspect the two original initial boxes, call the following function
on each `periodic` result in the [reproduction loop](#verifying-the-periodic-amber-model)
before any projection. These initial molecules are whole. Use ordinary
Cartesian distances here. Each entry gives a count and a maximum absolute
deviation in nm. An empty category has no measured maximum.

```python
import numpy as np

def initial_constraints(periodic):
    from openmm import unit

    system = periodic["system"]
    reverse = periodic["atom_map"]["output_to_source_atom_indices"]
    xyz = msm.pyunitwizard.get_value(periodic["coordinates"], to_unit="nm")[0]
    deviations = {"fixed": [], "mobile": [], "mixed": []}
    for i in range(system.getNumConstraints()):
        a, b, length = system.getConstraintParameters(i)
        added = int(reverse[a] == -1) + int(reverse[b] == -1)
        name = ("fixed", "mixed", "mobile")[added]
        distance = np.linalg.norm(xyz[a] - xyz[b])
        deviations[name].append(abs(distance - length.value_in_unit(unit.nanometer)))
    return {k: (len(v), float(max(v)) if v else None) for k, v in deviations.items()}
```

| Input | Fixed constraints | Maximum (nm) | Mobile constraints | Maximum (nm) | Mixed |
| --- | ---: | ---: | ---: | ---: | ---: |
| 181L | 1337 | 0.0031126611 | 35706 | 0.0001337949 | 0 |
| 187L | 1341 | 0.0033974116 | 35616 | 0.0001337949 | 0 |

Projecting fixed solute distances would change the initial coordinates.
The [local profile](../docs/content/user/tools/molecular_mechanics/local_energy_minimization.md#relaxing-only-the-added-solvent)
omits those constraints only on a working copy. The general fixed-particle
builder still rejects constrained inputs.

### Bounded solvent relaxation

**Independent reception on 26 December 2026.** BindingMT reproduced
[MolSysMT #759](https://git.uibcdf.org/MolI/molsysmt/issues/759#issuecomment-16572)
on `3685b7072`. The [consumer record](https://git.uibcdf.org/MolI/bindingmt/src/commit/dca11bff9a6b4452d77019822ef36ea26c731f27/devguide/validation/data/free_energy_solvent_2026-12-26/README.md)
checks both directions of the two maps, original Systems, unchanged
protein, ligand and box, and both Recorda journals. All 35,715 mobile
particles in 181L and 35,625 in 187L moved. Both runs stopped at
`iteration_budget` with `converged=False`. BindingMT #67 owns the
convergence study. The [provider handoff is closed](https://git.uibcdf.org/MolI/molsysmt/issues/759#issuecomment-16607).

**Provider check on 16 December 2026.** Continue inside the
[periodic reproduction loop](#verifying-the-periodic-amber-model) with
the original `periodic`, dry `molsys` and dry import `dry`. The 49 input
checksums and both original System digests agreed with that receipt.
Use OpenMM 8.6.1 on Linux with one CPU thread. The one-iteration budget
counts reported L-BFGS iterations across penalty cycles.

```python
import numpy as np

mapping = periodic["atom_map"]
fixed = mapping["source_to_output_atom_indices"]
mobile = mapping["generated_output_atom_indices"]
before = msm.pyunitwizard.get_value(periodic["coordinates"], to_unit="nm").copy()
result, view = mm.potential_energy_minimization(
    periodic["molecular_system"], prepared_model=periodic,
    model_inputs={"molecular_system": molsys, "prepared_model": dry},
    mobile_selection=mobile, method="L-BFGS", platform="CPU",
    platform_properties={"Threads": "1"}, max_iterations=1,
    return_report=True, return_recorda=True,
)
report = result["report"]
details = report["solvent_relaxation"]
wet = result["molecular_system"]
after = msm.pyunitwizard.get_value(wet.structures.coordinates, to_unit="nm")
np.testing.assert_array_equal(before[:, fixed], after[:, fixed])
np.testing.assert_array_equal(
    msm.pyunitwizard.get_value(wet.structures.box, to_unit="nm")[0], check["box_nm"],
)
assert np.any(before[:, mobile] != after[:, mobile])
assert report["iterations"] == 1 and report["stop_reason"] == "iteration_budget"
assert report["converged"] is False
assert report["final_constraint_error"] <= details["relative_constraint_tolerance"]
assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
assert view.operations[0]["outputs"]["solvent_relaxation"] == details
assert mm.verify_solvated_amber_model(molsys, dry, periodic)["status"] == "verified"
print(code, report["initial_energy"], report["final_energy"], report["final_constraint_error"])
```

| Input | Mobile particles | Fixed displacement (nm) | Initial energy (kJ/mol) | Final energy (kJ/mol) | Maximum final relative water error |
| --- | ---: | ---: | ---: | ---: | ---: |
| 181L | 35,715 | 0 | 15,526,616.60 | 694,613.13 | 3.085 × 10⁻⁸ |
| 187L | 35,625 | 0 | 16,055,280.60 | 671,644.69 | 3.085 × 10⁻⁸ |

Both inputs retained the entire solute including the ligand. The initial
energies precede water projection. These CPU results are observations,
with no requirement for identical rounded energies across platforms.
Physical force RMS on the mobile coordinates after projection was about
35,403 and 36,450 kJ/(mol nm), respectively. The constrained optimizer
measures a different quantity, the objective gradient including penalties.
Neither control converged. BindingMT owns ligand checks, protocol choices
and the downstream comparison.

The [permuted control](../tests/molecular_mechanics/potential_energy_minimization/test_solvated_amber.py)
compares all force XML, water constraints, masses and the box on the working
copy. It evaluates the returned pose with the original System and checks
[Recorda](recorda_provenance.md) readback. It also exercises missing
callbacks, mixed constraints and stale sources. In `MolI_dev@3.14` the
following selection passed 153 tests. All 129 warnings came from the
AMBER reader about non-optimal GB parameters for dry OBC2 imports.
Keep those warnings with the reference model when assessing its use.

```bash
python -m pytest --receptor=llm --tb=short \
    tests/molecular_mechanics/potential_energy_minimization \
    tests/molecular_mechanics/test_solvated_amber_model.py \
    tests/molecular_mechanics/test_import_amber_model.py \
    tests/third_party/openmm/test_build_system_with_fixed_particles.py \
    tests/third_party/openmm/test_verify_parameterized_system.py \
    tests/third_party/openmm/test_parameterized_particle_order.py \
    tests/third_party/openmm/test_build_parameterized_system.py
```

### Identity compatibility

On 16 December the [encoding controls](../tests/_private/test_mechanical_identity.py)
and the [v1 map example](../tests/molecular_mechanics/test_import_amber_model.py)
retained the values from `3685b7072`. Loading the OpenMM bridge in a
fresh interpreter no longer imports the AMBER implementation. The tests
also block OpenMM, ParmEd and OpenFF imports in that interpreter.

An isolated comparison against an export of `3685b7072` used the same
local Rust extension and version stamp in both Python 3.14 processes.
All 43 SHA-256 fields matched, including repeated references to the
same inputs. For the permuted bundled alanine dipeptide, compare the
nine XML identity fields, four local minimization digests from Recorda,
two pair and three partition digests. For the [permuted AMBER control](../tests/molecular_mechanics/test_solvated_amber_model.py),
use structure 1, charge +1 e and one chloride. Compare four dry import,
five polar companion, seven coordinate export and nine periodic digests.
Reuse the exact same dry topology file. ParmEd 4.3.1 writes a timestamp
in its first line. Two fresh writes produced four differences, all
references to the changed topology file. Keep the entire file in the
hash, including that line.

This comparison predates [mapped XML identity version 2](#parameterizing-on-demand).
Rebuild those models from trusted inputs. Unused working parameters now have
a separate comparison. The periodic AMBER carrier retains its original encoding.

### Local model evidence

On `3685b7072`, changing one particle mass by 1 Da in a prepared System
gave `changed_fields=["system_sha256"]` in the public verifier. Local
L-BFGS accepted the same model and reached the iteration budget. A
mass change alone need not alter the potential. It demonstrates that
the former path compared the coordinates and correspondence without
checking continuity of the compiled System.

The [mapped adapter](../molsysmt/third_party/openmm/_local_model.py)
now calls the [same private comparison](../molsysmt/third_party/openmm/_parameterized_identity.py)
as the public verifier before making the working System. The
[regression tests](../tests/molecular_mechanics/potential_energy_minimization/test_local_minimization.py)
exercise both local optimizers. They fail if a modified mass, bond,
recipe, topology label or invalid identity reaches the working copy.
The two input roles differ in what a calculation can verify.

| Selected correspondence | Available comparison | Remaining limit |
| --- | --- | --- |
| `atom_map` from the prepared carrier | All nine digests | Trust the original construction record independently. |
| `source_atom_map` from a precursor | Six export digests including the immediate map, full particle positions and System | Native chemistry, source coordinates and scope require the prepared carrier. Validate the upstream map with its own producer. |

Moving only a generated H changes the particle digest even when the
precursor coordinates still match. This case must stop before optimization.
[Recorda](recorda_provenance.md) records the comparison in the minimization
operation. The standalone verifier still requires the prepared carrier.

The [0.24.0 builder](https://git.uibcdf.org/MolI/molsysmt/src/tag/0.24.0/molsysmt/third_party/openmm/build_parameterized_system.py)
already produced `openmm_parameterization@1` without `identity`.
Preserve its explicit mapping route with status `unevaluated`. An absent
entry cannot establish whether the model is old or someone removed its
record. Require `verified` and a separately trusted identity before
treating the result as a replay of the complete preparation. An invalid
entry that is present stops the calculation.

On 16 December, the comparison against `3685b7072` reproduced the
original acceptance of the changed mass and the new refusal with
`StructuralInconsistencyError`. With the original mass, all 43 fields
still agreed after the local checks. The following selection passed
285 tests on Linux in `MolI_dev@3.14`. All 129 warnings came from
the dry OBC2 parameter warning in the AMBER reader. The selection
overlaps the [solvent controls](#bounded-solvent-relaxation).

```bash
python -m pytest --receptor=llm --tb=short \
    tests/_private/test_mechanical_identity.py \
    tests/molecular_mechanics/test_import_amber_model.py \
    tests/molecular_mechanics/test_solvated_amber_model.py \
    tests/molecular_mechanics/test_non_bonded_pair_parameters.py \
    tests/molecular_mechanics/test_non_bonded_partition_energies.py \
    tests/molecular_mechanics/test_native_non_bonded_pairs.py \
    tests/third_party/openmm/test_verify_parameterized_system.py \
    tests/third_party/openmm/test_parameterized_particle_order.py \
    tests/form/file_prmtop/test_openmm_reader_selection.py \
    tests/molecular_mechanics/potential_energy_minimization \
    tests/third_party/openmm/test_build_system_with_fixed_particles.py \
    tests/third_party/openmm/test_build_parameterized_system.py \
    tests/_private/argdigest/test_mechanics_digesters.py \
    tests/molecular_mechanics/test_platform_contract.py \
    tests/third_party/openmm/test_rigid_water.py
```

### Local minimization responsibilities

Keep each scientific decision in one place. A new producer should explain
its source, atom correspondence, applicable checks and unsupported cases.
It should be possible to add that evidence without teaching each
optimizer to interpret a new dictionary.

| Decision | Owner |
| --- | --- |
| Which public options can be combined, what to return and what to capture | [Public operation](../molsysmt/molecular_mechanics/potential_energy_minimization.py) |
| Which atoms may move, which recipe to use and when to write coordinates | [Local minimization](../molsysmt/molecular_mechanics/_local_minimization.py) |
| Which model was supplied and how to prepare its working System, particle order and evidence | [OpenMM adapter](../molsysmt/third_party/openmm/_local_model.py) |
| How to account for L-BFGS iterations and constraint penalties | [L-BFGS implementation](../molsysmt/molecular_mechanics/_openmm_minimization.py) |
| Which solvent constraints to retain and how to verify the returned box and solute | [Periodic checks](../molsysmt/third_party/openmm/_solvated_minimization.py) |

The private working model lasts for one calculation. Preserve the native
storage contract and the public producer reports. L-BFGS and FIRE share
the checks for finite energies, finite coordinates, mobile force RMS and
exactly fixed particles before updating the native selection.

The [four-particle tests](../tests/molecular_mechanics/potential_energy_minimization/test_local_minimization.py)
move one fixed coordinate by one representable step after each optimizer
runs. Both must reject the endpoint and leave the input unchanged.
For the same unconstrained L-BFGS endpoint, the local RMS divides the
squared mobile force norm by three before taking the square root. The
complete Context zeros the three fixed rows and divides by twelve.
With constraints, keep the objective gradient and the physical mobile
forces separate, including [when no callback ran](../tests/molecular_mechanics/potential_energy_minimization/test_solvated_amber.py).

On 16 December, the [selection above](#local-model-evidence) with the
three additional cases and eleven public doctests passed 299 tests on
Linux in `MolI_dev@3.14`. The AMBER reader emitted 129 OBC2 parameter
warnings. The four-particle control gave 3.11884 and 1.55942 kJ/(mol nm)
for the mobile and complete axes respectively. Counting Python requests
for forces through `Context.getState` showed one call for local
unconstrained L-BFGS, down from two at `4be8b7fc3`. This count excludes
the optimizer's internal evaluations.

A separate comparison against that revision used the same topology
bytes and one CPU thread for the periodic run. The final coordinates,
report and reopened Recorda outputs agreed in seven short runs covering
mapped XML, FIRE, a recipe, dry AMBER, periodic solvent, an explicit
custom model and a live Context. These checks cover bounded executions.
They do not establish physical convergence or qualify new force fields.

### Nonbonded queries

The [OpenMM adapter](../molsysmt/third_party/openmm/_non_bonded.py)
reads the supplied System, immediate atom map and standard nonbonded force.
Use the [construction verifier](../molsysmt/third_party/openmm/verify_parameterized_system.py)
separately when the original preparation matters. A caller can change
coordinates or force settings for a new measurement. The query reports
identify the current inputs.

The [pair rules](../molsysmt/molecular_mechanics/_pair_parameters.py)
apply to scalar pairs and blocks. Only an explicit exception with zero
charge product and zero epsilon excludes a pair. The
[pair query](../molsysmt/molecular_mechanics/get_non_bonded_pair_parameters.py)
returns the complete inventory. The
[partition query](../molsysmt/molecular_mechanics/get_non_bonded_partition_energies.py)
checks every exception once and keeps the crossed terms in force order for
summation. It reports oriented sorted pairs. Each query owns its
[Recorda output](recorda_provenance.md).

On 16 December the [permuted peptide control](../tests/molecular_mechanics/test_non_bonded_partition_energies.py)
read 98 exceptions through OpenMM's Python API, down from 196 at
`142cfa1d7`. Its 35 crossed pairs included 15 exclusions and 8 modified
interactions. The total was −114.3659588252637 kJ/mol. The control also
checks the Reference energy. An invalid exception outside the selections
still rejects the model. PME, disabled direct space and virtual sites
can allow parameter inspection while leaving partition energies unevaluated.

The Linux Python 3.14 selection passed 289 tests including both public
doctests. In a separate comparison with `142cfa1d7`, all 19 JSON reports
and the outputs of their owning Recorda operations agreed after reopening.
The partition operation no longer calls the public pair query. Check
the nested operation count separately from the scientific results.

### Live nonbonded energy

On 16 December the maintainer selected the [current stable OpenMM
release](https://github.com/openmm/openmm/releases/tag/8.6.1) as the
development reference. The optional dependency starts at 8.6.1. Use
the [dependency audit](dependency_contract_audit.md) when revising that
reference. This choice records the tested release. It makes no claim
about the earliest version implementing individual methods.

**Reproduced on `8352c972c`.** On OpenMM Reference, place charges +1 and
−1 e at 0.5 nm with no Lennard-Jones interaction. Give the first particle
a +1 e offset controlled by a global parameter. Set its default to zero
and its live value to one. The engine gave −555.74183058 kJ/mol. The
internal, crossed and partitioned selections returned −277.87091529
kJ/mol. A charge-product offset on an exception gave the same discrepancy.
The working Context inherited the default. Masking only the base terms
also leaves the offsets of omitted particles or exceptions active.

The [public query](../molsysmt/molecular_mechanics/get_non_bonded_potential_energy.py)
owns selection rules, result shape and units. The [OpenMM calculation](../molsysmt/third_party/openmm/_masked_non_bonded.py)
uses a private System and copies positions, box and global parameters
from one State. For each subset it updates changed particles and incident
exceptions together with their offsets. A zero base charge product and
epsilon can still describe an active exception when it has offsets.
The [engine update contract](https://github.com/openmm/openmm/blob/8.6.1/openmmapi/include/openmm/NonbondedForce.h)
preserves particle identities, exception endpoints and offset targets.

The [live controls](../tests/molecular_mechanics/get_non_bonded_potential_energy/test_get_non_bonded_potential_energy.py)
compare an isolated pair against the original Context at two parameter
values on Reference and CPU. They cover a particle offset, an exception
activated solely by its offset and a pure Lennard-Jones exception.
Repeated rows and an inert third particle test both restoration and
removal. The original System XML, coordinates, global value and energy
must remain unchanged. The mapped partition report still declines
offsets.

The live query and its MolSysViewer method now accept `return_recorda=True`.
The [Recorda contract](recorda_provenance.md#inspecting-openmm-conversions)
separates the unmasked System and current State from the selected particle
axes and energy. The controls reopen the journal and verify that capture
uses the same State read. The [Cookbook check](../tests/documentation/test_chemical_workflow_recipes.py)
compares the live model and position digests with the mapped report before
comparing energies on a reordered peptide.

### Inspecting models and measuring live states

The four remaining model queries and their viewer methods now share the
[Recorda contract](recorda_provenance.md#inspecting-openmm-conversions).
The [OpenMM inspection code](../molsysmt/third_party/openmm/_system_inspection.py)
reads a supplied System, including one attached to a live Context. It
provides the compiled settings for conversion, model recipes, minimization
and nonbonded inspection. Degree counting uses its particle mobility and
constraint counts. The public query applies the requested physical definition.

Total energy, nonbonded energy and potential forces share
[Context construction](../molsysmt/_private/mechanical_model.py).
Total energy can parameterize a selected subsystem. Nonbonded energy
masks subsets on a complete copy. Atomic force selection filters the
complete result. On a supplied Context or Simulation, restricting the
total energy to a subset previously forwarded `selection` to an extract
adapter that accepts only indices and has no subset implementation.
The [live check](../tests/molecular_mechanics/get_potential_energy/test_get_potential_energy.py)
now requires an explicit unsupported-operation diagnostic.

Changing a custom bond expression from `scale*r` to `scale*r+100` after
initialization reproduces a limitation of the XML evidence. At scale 8
and 0.25 nm the live Context still returns 2 kJ/mol. The
[journal check](../tests/molecular_mechanics/test_query_recorda.py)
requires that observation and flags synchronization as unverified.
For [H5MSM force calculations](../tests/molecular_mechanics/get_forces/test_native_contract.py),
one- and three-structure blocks give the same ordered input digests,
including repeated structures and changing periodic boxes.

On 16 December the first Linux run below passed 796 cases in
`MolI_dev@3.14` with OpenMM 8.6.1 and Recorda 0.3.3. These include
the earlier 540 checks of the nonbonded queries and viewer consumers.
The second command passed its 61 cases, including the expanded
[Cookbook comparison](../docs/content/user/cookbook/permuting_export_order.md).
The chemical template recipe emitted one `StructuralAttributeDropWarning`
for `atoms_ff` during terminal reconstruction under the intersection policy.
The three query notebooks and the first three recipe examples also ran on
the bundled systems. These runs cover CPU and Reference. GPU platforms
and the full project suite remain outside this result.

```bash
python -m pytest --receptor=llm --tb=short --doctest-modules \
    tests/molecular_mechanics/test_{non_bonded_pair_parameters,non_bonded_partition_energies,native_non_bonded_pairs,platform_contract}.py \
    tests/molecular_mechanics/{get_non_bonded_potential_energy,get_potential_energy} \
    tests/_private/{test_mechanical_identity,argdigest/test_mechanics_digesters}.py \
    tests/native/test_{particle_parameters,bonded_terms,particle_geometry}.py \
    tests/third_party/openmm/test_{build_parameterized_system,verify_parameterized_system,parameterized_particle_order}.py \
    tests/molsysviewer_molsysmt/test_{molecular_mechanics_tools,nonbonded_energy_tools}.py \
    molsysmt/molecular_mechanics/get_non_bonded_{pair_parameters,partition_energies,potential_energy}.py \
    tests/molecular_mechanics/test_{query_recorda,model_recipe}.py \
    tests/molecular_mechanics/{get_degrees_of_freedom,get_forces} \
    molsysmt/molecular_mechanics/get_{model_recipe,degrees_of_freedom,forces,potential_energy}.py \
    tests/form/openmm_Topology/test_{nonbonded_options,implicit_solvent}.py \
    tests/form/file_pdb/test_openmm_exports.py \
    tests/molecular_mechanics/potential_energy_minimization/test_local_minimization.py \
    tests/third_party/openmm/test_reaction_field_dielectric.py
python -m pytest --receptor=llm --tb=short \
    tests/documentation/test_chemical_workflow_recipes.py \
    tests/basic/test_recorda_call_provenance.py \
    devtools/tests/test_{smoke_addon_test_command,molsysviewer_tools_api_inventory,native_viewer_integration}.py
```

### Migration order and acceptance

Keeping all current paths minimizes immediate consumer work but leaves
each calculation to interpret several producers. Moving the seven names
alone would have left the incompatibility reported in #759.
Expanding the native domain to hold a complete engine graph would require
portable definitions for every force, exclusion and constraint as well
as migration of stored data. The least disruptive option is to verify each
producer at the OpenMM boundary first, then expose its operations there.

1. **Native entry points repaired.** [#760](https://git.uibcdf.org/MolI/molsysmt/issues/760)
   now validates all recognized fields before updating any of them.
   A 10 Å cutoff becomes 1 nm. If a later field fails, the stored settings,
   atom table and assignment reports stay intact. For
   [#761](https://git.uibcdf.org/MolI/molsysmt/issues/761),
   `get_leap_parameters` and `get_openmm_forcefield_names` use the public
   registry. Only `to_openmm_ForceField` needs OpenMM to load templates.
   The [native controls](../tests/native/test_molecular_mechanics_parameters.py)
   exercise a missing engine, real TIP3P construction and Recorda readback.
2. **Extend private verification to each engine producer.** The
   [periodic adapter](../molsysmt/third_party/openmm/_solvated_minimization.py)
   and [mapped XML checks](#local-model-evidence) now share the local
   preparation route with dry AMBER. The [nonbonded queries](#nonbonded-queries)
   and [live energy](#live-nonbonded-energy) share parameter readers.
   Keep the live selection rules separate from the stricter prepared axes.
   Preserve explicitly mapped local inputs and
   earlier maps separately. Avoid another public model container until
   two providers demonstrate a common representation.
3. **Shared encodings in use.** The [OpenMM bridge](../molsysmt/third_party/openmm/_system_identity.py)
   hashes exact System XML. [Atom maps](../molsysmt/_private/atom_maps.py)
   use the v1 source size and ordered reverse indices with the original
   JSON spaces. [Prepared chemistry](../molsysmt/_private/mechanical_identity.py)
   uses compact sorted JSON. The AMBER carrier includes stored force-field
   columns. Mapped XML identity version 2 excludes those columns and
   compares working parameters separately.
   Both producers hash validated nm coordinates in Cartesian order as
   little-endian float64. Keep the dry carrier graph, file bytes, XML
   topology, complete immediate mapping and recipe specific to their
   schemas. See [the compatibility checks](#identity-compatibility).
4. **Use one implementation per mapped AMBER operation.** The
   [OpenMM AMBER package](#mapped-amber-operations-in-openmm) now owns
   all seven. Keep the existing exports while consumers replay their
   workflows. Require unchanged argument checks, reports and Recorda
   identities across the two namespaces.
5. **Check evidence and documentation.** Sixteen of the seventeen exports have
   an explicit `return_recorda` argument, including all seven AMBER
   operations. The remaining export, `get_engine_forcefield`, looks up
   resource names. A signature alone cannot show which facts a journal captures.
   Verify one bounded record per requested operation. Update the registry,
   API reference, tutorials, course and MolSysViewer inventory together.

#### Mapped AMBER operations in OpenMM

For a model bound to an OpenMM System, force groups and a particle map,
use [`msm.third_party.openmm.amber`](../molsysmt/third_party/openmm/amber/__init__.py).
Import the model before verification or export. Keep general energy,
force and minimization calls in `msm.molecular_mechanics`. All seven
[Experimental names](api_surface.md) have exact inventory coverage.
The previous namespace and its individual modules bind the same function
objects. The signature checker sees removal of the old definitions. The migration
waivers cover only the forwarding files. The
[namespace controls](../tests/third_party/openmm/test_amber_namespace.py)
check each signature against `a32e26879` and reopen a failed Recorda call
through each route. Keep the original [journal identities](recorda_provenance.md).

The [0.24.0 exports](https://git.uibcdf.org/MolI/molsysmt/src/tag/0.24.0/molsysmt/molecular_mechanics/__init__.py)
include the recipe, dry import and inheritance check. Derivation and
polar control arrived in `f4aec301e`, export in `26aa3071d` and the
periodic operations in `e2fbd869b`. Those five functions and the new
namespace are unreleased. The registry uses `pre-1.0` for them.

**Reproduce the migration checks.** In the development environment,
use Bash from the repository root. For the baseline at `a32e26879`,
run the first four test files and the BindingMT selection. Run all
three commands after the move.

```bash
python -m pytest --receptor=llm \
    tests/molecular_mechanics/test_{import_amber_model,solvated_amber_model}.py \
    tests/molecular_mechanics/potential_energy_minimization/test_solvated_amber.py \
    tests/_private/test_mechanical_identity.py \
    tests/third_party/openmm/test_amber_namespace.py \
    tests/molecular_mechanics/potential_energy_minimization/test_local_minimization.py \
    tests/third_party/openmm/test_{build,verify}_parameterized_system.py \
    tests/molecular_mechanics/test_{model_recipe,non_bonded_partition_energies,query_recorda}.py \
    --doctest-modules molsysmt/third_party/openmm/amber/[a-z]*.py \
    molsysmt/molecular_mechanics/get_model_recipe.py
python -m pytest --receptor=llm ../bindingmt/tests/test_mm_gbsa.py \
    -k 'evaluated_amber or estimator_requires_public_inheritance_check or live_molsysmt_components'
python -m pytest --receptor=llm \
    devtools/tests/test_{smoke_addon_test_command,molsysviewer_tools_api_inventory,native_viewer_integration}.py \
    devtools/tests/test_validate_{public_api,api}_stability.py
```

On 16 December, Linux and Python 3.14 with OpenMM 8.6.1 passed 55
baseline cases, then 189 cases in the expanded selection at
[`209044557`](https://git.uibcdf.org/MolI/molsysmt/src/commit/2090445572bfb8278be8c5e3a0441213cdbc4e5a). The 129
warnings in the latter came from OpenMM's dry OBC2 parameter check.
The independent developer checks passed 64 cases. In isolated Python
processes with OpenMM, ParmEd and OpenFF absent from the search path,
both source trees resolved the XML builder, all seven operations and
the AMBER14/TIP3P resource names. This used the [checkpoint extension](#first-check-from-an-independent-checkout)
with the same Rust tree. A new wheel still requires installed validation.

**Energy and inheritance controls.** Run the [control verifier](../devtools/scripts/verify_amber_obc2_ace_control.py)
with the two archives in the [mapped model tutorial](../docs/content/user/tools/molecular_mechanics/get_model_recipe.md#importing-a-mapped-obc2ace-model).
With both public paths the largest absolute error against OpenMM Reference
across the three roles and four structures was zero for the original import
and 1.78 × 10⁻¹⁵ kJ/mol for the derived and polar controls. Each negative
partner exposed two reordered impropers. The largest signed-energy
difference against archived CUDA double was 0.000181 kJ/mol at a
0.01 kJ/mol tolerance. The replay used Reference only.

**Consumer evidence.** [BindingMT at `5d3dcfb9`](https://git.uibcdf.org/MolI/bindingmt/src/commit/5d3dcfb946a296bf442a23c47557de44314820c8/bindingmt/free_energy/_preparation.py)
still resolves the existing dry import and inheritance names. Six selected
tests passed before and after the move. [Praxis at `34f6c23`](https://git.uibcdf.org/MolI/praxis/src/commit/34f6c23ef485d294a06fc2aaba0aa5e8609cad85/src/praxis/_protein_relaxation.py)
uses general minimization. Pass its `relax` helper the first structure of
the bundled alanine dipeptide and a hydrogen-only mobile mask. Both CPU
runs converged in eight iterations with 12 mobile and 10 fixed atoms.
Fixed positions agreed with the input within 10⁻⁷ nm. This checks the
helper only. Before retiring any import, confirm consumer adoption and
repeat [the periodic receipt](https://git.uibcdf.org/MolI/molsysmt/issues/758#issuecomment-15660)
and the mapped partner and polar controls.

#### Earlier provider evidence

**Provider checks.** On Linux with Python 3.14 and OpenMM 8.6.1,
pytest-receptor reported 520 distinct passing cases in two runs at
`e2fbd869b`. The first run reported 116 OpenMM warnings about the dry
OBC2 parameters. A fresh interpreter resolved the AMBER14 resource names
and the XML builder without loading OpenMM or ParmEd. The native method
failures and #759 were separate probes outside these passing tests.
Reproduce the two blocks from the repository root in Bash.

```bash
python -m pytest --receptor=llm \
    tests/native/test_{molecular_mechanics_engine_constraints,molsys_mechanics_setters}.py \
    tests/form/file_h5msm/test_modular_mechanics.py \
    tests/molecular_mechanics/test_{model_recipe,get_engine_forcefield,non_bonded_pair_parameters,non_bonded_partition_energies,import_amber_model,solvated_amber_model}.py \
    tests/molecular_mechanics/potential_energy_minimization/test_local_minimization.py \
    tests/third_party/openmm/test_{build_parameterized_system,build_system_with_fixed_particles,verify_parameterized_system}.py
python -m pytest --receptor=llm \
    tests/form/file_h5msm/test_public_migration_v10.py \
    tests/molecular_mechanics/{get_degrees_of_freedom,get_forces,get_potential_energy,get_non_bonded_potential_energy}
```

## BindingMT follow-ups to the mapped AMBER profile

The [public calls and verifier](../docs/content/user/tools/molecular_mechanics/get_model_recipe.md#importing-a-mapped-obc2ace-model)
use the two archived controls named in
[Forgejo #751](https://git.uibcdf.org/MolI/molsysmt/issues/751).
The parent, partner files and polar models have independent digests.
Recorda keeps the input identities and bounded outcomes. Save the full
maps and parameter reports separately.

- [Matched partners](https://git.uibcdf.org/MolI/molsysmt/issues/752).
  `derive_amber_partner_models` reimports each ParmEd projection and runs
  [#711](https://git.uibcdf.org/MolI/molsysmt/issues/711) before delivering
  either file. The 2,603-atom receptor and 18-atom ligand match the two
  archived maps and retain 516 and 6 impropers. Both negative files fail
  with two reordered impropers each. Tests cover a reversed carrier axis,
  non-exhaustive, overlapping and covalent partitions, changed carrier IDs,
  existing destinations and failure while deriving the second partner.
- [Polar OBC2](https://git.uibcdf.org/MolI/molsysmt/issues/751).
  `get_amber_polar_model` leaves the combined profile intact. Reinstating
  ACE in a copy must recover the source System digest. In OpenMM Reference,
  the complex and both derived partners at structures `[3, 0, 2, 1]`
  reproduced all 60 archived MM, GBSA, total, polar and ACE values
  within 1.8 × 10⁻¹⁵ kJ/mol. Inheritance rejects altered GB charges or
  radii even if both the new digest and effective particle arrays agree
  with the edit. BindingMT owns the endpoint arithmetic.

### Preparing a mapped parent for 181L and 187L

The supplied 181L/BNZ and 187L/PXY crystals have zero hydrogen atoms.
Ligand group index 165 has ID 400 in both structures and contains 6
and 8 carbon atoms respectively. The deposited sequence has ASN and
LEU after the observed chain. The mapped dry parent control above
starts after the following preparation steps.

1. Archive the source digest and atom IDs. Require explicit choices for the
   tail, terminal chemistry, retained groups, alternate sites, protonation
   and each ligand template. Record the selection axes before extraction.
   Keep the observed carbon-to-template assignment, bond orders, neutral
   formal charge and hydrogen provenance. Check symmetric assignments
   against the declared mapping.
2. Use the reports from `build.add_missing_hydrogens` and, for a native
   projection, `build.apply_hydrogen_addition` where applicable. Retain
   the per-occurrence indices from `merge(return_report=True)`. Compose
   the direct maps with `element.atom.compose_atom_maps` for supported
   stages. Record removals and additions with missing direct indices
   (`-1`). Explicitly supply a validated ligand MOL2 with GAFF2 types,
   AM1-BCC charges and a compatible frcmod. Archive the charge producer,
   versions, input and output hashes, net charge and atom correspondence.
3. For a caller choosing ff14SB, GAFF2 and mbondi2, this script uses
   already prepared protein and ligand inputs in the same coordinates.

```python
leap = msm.third_party.tleap.TLeap()
leap.load_parameters("leaprc.protein.ff14SB", "leaprc.gaff2", "ligand.frcmod")
leap.set_global_parameter(PBRadii="mbondi2")
leap.load_unit("prot", "protein.pdb")
leap.load_unit("lig", "ligand.mol2")
leap.combine("assembly", "prot", "lig")
leap.check_unit("assembly")
leap.get_total_charge("assembly")
leap.save_unit("assembly", "complex.prmtop")
leap.export_script("parent.leap")
diagnostics = leap.run(strict=True, return_diagnostics=True)
```

4. Require an explicit bijection between the prepared carrier and the
   exported particles. Check every atom, the covalent graph, total and
   per-atom charges, radii and mapped inpcrd coordinates. Stop for
   unexpected additions or ambiguous correspondences. TLeap.save_unit
   supplies no atom map. Never assume that LEaP retained the input order.
   Store the single assigned state and structures with `h5msm.write`,
   reopen with `h5msm.read`, verify the axes and import the parent with
   `import_amber_model`. Keep the source maps, AMBER files and preparation
   evidence alongside the H5MSM.

MolSysMT checked script generation. The active development environment
lacked tleap, antechamber and parmchk2. [BindingMT's receipt](https://git.uibcdf.org/MolI/bindingmt/src/commit/f6904017e48c275e47f6bac83d7242408fbd8dfd/devguide/validation/data/free_energy_execution_2026-12-14/README.md#receiving-mapped-partners-and-polar-obc2)
covers the mapped control, including permuted axes and the polar companion.

[BindingMT's two observed-chain controls](https://git.uibcdf.org/MolI/bindingmt/src/commit/e9253240f11e463d0b5b3cdff908a1fb77803237/devguide/validation/data/free_energy_parents_2026-12-14/README.md)
used SDF V2000 with Antechamber's MDL input in an isolated AmberTools 24.8
environment. The 1–162 charged-terminus trial with HIP31 yielded 2,616
and 2,622 particles. After checking the 49 hashes, we replayed the linked
verifier against both shared H5MSM files. All six model reports, four
inheritance checks and both crossed receptors agreed. Exchanging C1
and C2 failed in both controls as intended. The terminal choices, HIP31
and relaxation protocol remain scientific decisions for the study.

Prefer the explicit SDF ligand chemistry. The previous native PDB export
lost edges when the external reader replaced earlier lists for the same
serial. For each shared carrier, compose the complex and ligand maps,
select the ligand on the carrier and export PDB. AmberClassic `656e5c6f`
function `rpdb` now recovers every neighbor in the corresponding MOL2
bond table (12 and 18 edges). The MOL2 export and the PDBFixer round
trip reproduce the same neighbor lists. This checks parsing only. It cannot establish
atom types, bond orders or assigned charges. Readers replacing previous
rows still cannot handle continuation records for more than four neighbors.

### Using the imported model for a new pose

[MolI/molsysmt#756](https://git.uibcdf.org/MolI/molsysmt/issues/756)
and [#757](https://git.uibcdf.org/MolI/molsysmt/issues/757) share the
[AMBER import verification](../molsysmt/third_party/openmm/amber/_amber_parameter_identity.py).
The OBC2/ACE import report stays at version 1. Reimport the original prmtop
and check the supplied System digest, mapping, labels, assigned graph,
state and effective settings before creating a Context or writing a file.
Positions come from the specified native carrier at the time of the call.
They can change without changing the parameters. This adds an import per
call. The model has no independent guarantee about the original geometry.

A complete bijection supports [local L-BFGS](../docs/content/user/tools/molecular_mechanics/local_energy_minimization.md)
on one structure. A partial partner map can supply an [ASCII coordinate file](../docs/content/user/tools/molecular_mechanics/get_model_recipe.md#exporting-one-pose-in-particle-order).
The [tests](../tests/molecular_mechanics/test_import_amber_model.py)
exercise permuted axes, inherited partners, detached outputs, Recorda,
unit conversion, tampered inputs and atomic publication after independent
decoding. The dry pentalanine fixture triggers the OpenMM warning about
non-optimal GB parameters for OBC2.

On 15 December 2026 we verified the [BindingMT terminal controls](https://git.uibcdf.org/MolI/bindingmt/src/commit/9d2a37c6bd6e5738270fff9d0bbb89feedfdb847/devguide/validation/data/free_energy_tail_2026-12-14/README.md)
against their archived checksums. Use the `parents` and `hydrogen/full`
files for each crystal. Import `complex.prmtop` with the manifest complex
map and structure 0. For each partner compose that map with its own
manifest map. On the hydrogen-relaxed H5MSM, all six decoded exports
agreed with ParmEd within 1e-15 nm. Both partners matched the appropriate
rows of their decoded complex exactly. The largest absolute component
error relative to the unrounded input was 4.999e-9 nm. These checks
establish coordinate correspondence for independent engine comparisons.

For each unrelaxed parent, pass the imported complex directly to L-BFGS
with OpenMM 8.6.1 CPU, one thread, a 120-iteration limit and a mobile
force tolerance of 10 kJ/(mol nm). Moving only hydrogens reproduced all
archived coordinates exactly. The final mobile RMS forces were 4.88013
and 4.92804 kJ/(mol nm) in 181L and 187L respectively. All 1,312 and
1,314 heavy atoms remained fixed. A one-iteration all-atom run on
each hydrogen-relaxed pose reported `iteration_budget`.

### Keeping the same prmtop during solvation

**Implemented at [`e243e2f83`](https://git.uibcdf.org/MolI/molsysmt/src/commit/e243e2f83c3a6b8de5b0aca4b133753b51970a13).**

**Failure at `2a562bab3`.** The periodic builder verified its parent
before water placement and then reopened the file to compile HBonds.
In the [pentalanine control](../tests/molecular_mechanics/test_solvated_amber_model.py),
change A for AMBER types 1 and 2 by a relative 5e−7 after placing water.
The actual change after formatting was 5.0015e−7. OpenMM compiled the
same mixed terms, so the builder returned success with the old digest.
The verifier immediately rejected that model. The solute comparison
correctly established equality of compiled terms. Only the identity of
the second input was unverified. This finding concerns changes to the
parameter file during an operation. Users can still move the carrier
coordinates before choosing a pose for a new build.

**Correction.** Reuse the [dry import check](#checking-amber-pair-precision)
and the existing [standard-force check](../molsysmt/third_party/openmm/amber/_amber_explicit.py)
before water placement. A lost coefficient fails dry reimport.
A retained table can pass reimport but is unsupported for this periodic
profile. Compare the prmtop SHA-256 to the freshly verified dry digest
before and after constrained compilation. Then compare the solute
parameters and exceptions as before. The checks detect a changed or
missing file at the read boundaries. They do not lock the file or
guarantee detection of a transient edit restored between comparisons.

[Recorda](recorda_provenance.md#recording-openmm-models-and-queries)
now exposes the reason on the owning build when outputs are enabled.
The verifier reports the corresponding mismatch without attempting to
repair the original model. Preserve the original file and journal if
an older run might have read different inputs. Rebuild from one known
source when the original parameters cannot be established.

**Independent replay of the inputs.** Verify all 49 files against the
[pinned BindingMT manifest](#verifying-the-periodic-amber-model).
Run the periodic build, verification and [dry coordinate recovery](../docs/content/user/cookbook/delivering_coordinates.md#recovering-the-dry-solute)
with each full complex. The 181L and 187L System XML hashes matched
the two published control values below. The 38,364 and 38,280 particle
systems retained 14,410 and 14,440 solute exceptions respectively.
The largest absolute solute coordinate error after undoing translation
was 8.88e−16 nm. All four operation views reopened identically.
This checks initial model construction with OpenMM 8.6.1. It does not
qualify new force expressions, GPU trajectories or another engine.

**Local selection.** Repeat the [ParmEd export selection](#testing-native-transfer-to-parmed)
at this revision and append these arguments to the same invocation.

```text
tests/molecular_mechanics/test_solvated_amber_model.py
tests/molecular_mechanics/potential_energy_minimization/test_solvated_amber.py
tests/_private/test_mechanical_identity.py
molsysmt/third_party/openmm/amber/build_solvated_amber_model.py
molsysmt/third_party/openmm/amber/verify_solvated_amber_model.py
```

All 979 selected tests and doctests passed in 240.69 s with 217
warnings. The selection excludes heavy and network tests. The full
platform matrix remains deferred.

**Editing coordinates.** In the pentalanine control, use `msm.set` to
increase the y coordinate of atom index 3 in structure index 1 by
0.00025 nm. Verification of the original periodic model against the
edited structure returned `mismatch`. Rebuilding from the same dry
parent preserved the prmtop digest and changed the coordinate digest.
The new model verified with a maximum solute error of 4.44e−16 nm.

### Verifying the periodic AMBER model

[BindingMT received the dry profile](https://git.uibcdf.org/MolI/molsysmt/issues/757#issuecomment-15397)
on `26aa3071d`. [Forgejo #758](https://git.uibcdf.org/MolI/molsysmt/issues/758)
adds [two experimental operations](../docs/content/user/tools/molecular_mechanics/get_model_recipe.md#building-a-periodic-model)
for the initial periodic configuration. The importer retains its dry contract.
Use the complete dry complex, its original file and the hydrogen-relaxed
carrier. The new System keeps the AMBER solute in particle order.

On 15 December, all 49 files in the BindingMT shared receipt
`mmgbsa-terminal-controls-20261214` matched the pinned manifest for
[the two full complexes](https://git.uibcdf.org/MolI/bindingmt/src/commit/9d2a37c6bd6e5738270fff9d0bbb89feedfdb847/devguide/validation/data/free_energy_tail_2026-12-14/README.md).
The installed OpenMM 8.6.1 `amber14/tip3p.xml` matched the digest in #758.
The SHA-256 of `SHA256SUMS` was
`7d1d25ece7eb0af2983eb5e086cfc001e545ded97b8716803a83bfabf87bf31a`.
Set `root` to the shared receipt directory and run this check on Linux
with Python 3.14 and OpenMM 8.6.1.

```python
from pathlib import Path
import json
import molsysmt as msm
import recorda

mm = msm.molecular_mechanics
for code in ("181L", "187L"):
    parent = Path(root) / "parents" / code
    molsys = msm.h5msm.read(str(Path(root) / "hydrogen/full" / code / "hydrogens.h5msm"))
    maps = json.loads((parent / "preparation.json").read_text())["atom_maps"]
    dry = mm.import_amber_model(
        molsys, parent / "complex.prmtop", maps["complex"], structure_indices=[0],
    )
    periodic, build = mm.build_solvated_amber_model(
        molsys, dry, random_seed=732, n_anions=9, return_recorda=True,
    )
    check, review = mm.verify_solvated_amber_model(molsys, dry, periodic, return_recorda=True)
    assert check["status"] == "verified", check
    for view in (build, review):
        assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    print(code, check["effective"], check["inheritance"], check["system_sha256"])
```

Both controls passed, including [recovery in carrier order](../docs/content/user/cookbook/delivering_coordinates.md#recovering-the-dry-solute).
The largest absolute Cartesian error after removing the translation was
8.88 × 10⁻¹⁶ nm. The source coordinates, dry report and dry System digest
were unchanged. All original charge, Lennard-Jones and exception parameters
matched exactly. Both models kept the input charge rounding within 3 × 10⁻⁶ e.

| Input | Solute particles | Waters | Total particles | Solute H constraints | Ordered torsions | Solute exceptions | Cubic edge (nm) | Net charge (e) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 181L | 2649 | 11902 | 38364 | 1337 | 11740 | 14410 | 7.34973176 | −6.421 × 10⁻⁸ |
| 187L | 2655 | 11872 | 38280 | 1341 | 11752 | 14440 | 7.34649488 | −2.064 × 10⁻⁶ |

| Input | SHA-256 of the OpenMM System XML |
| --- | --- |
| 181L | `9d8b70edb05453bb6937527f0048965d87f3af36df786574bbb5b135a95dac50` |
| 187L | `fb51805617c95bed73134bd977c77ba74aa7b255dd7e3030d8b5503394388287` |

The [small controls](../tests/molecular_mechanics/test_solvated_amber_model.py)
use a permuted carrier and exercise the Reference platform. They reject
changed terms even after recomputing the submitted System digest. The
verifier rebuilds the expected mechanics and checks the saved initial
coordinates against the construction record. Preserve that record separately.
[BindingMT reproduced both models](https://git.uibcdf.org/MolI/molsysmt/issues/758#issuecomment-15660)
with identical System hashes, verified all solute exceptions, rejected
both incomplete generated axes and reopened four Recorda operations.
The [fixed-solute follow-up](#a-concrete-failure-with-fixed-solute-atoms)
has a separate scope.

## Mutation correspondence

[Forgejo #754](https://git.uibcdf.org/MolI/molsysmt/issues/754) extends
`build.mutate` for native single-state inputs without H. The
[original-axis controls](../tests/build/mutate/test_mutation_report.py)
compose removal and heavy-atom placement, including the interleaved
output order. In AceValNme to AceProNme the 12 to 12 map retains nine
atoms. Both observed fields keep their existing NaN plus three missing
values on the new side chain. H5MSM retains the original report and
the 9 to 12 reconstruction stage. Reversed inputs are ordered by
group when extracting the complement would otherwise change group
occurrences. The same correction protects ordinary native substitutions.

Preservation remains opt-in. The hydrogenated and PDBFixer paths cannot
yet supply the requested end-to-end map and reject mapped requests.
TIMs verified all 17 substitutions on `14d152b4e`. Compare identities
by value and missingness across nullable and ordinary integer storage.
The external 1,965 to 1,960 map retained 1,898 atoms, removed 67 and added
62. After H5MSM reopening, measured values were exact and the 62 new atoms
had missing occupancy and B factors. Praxis owns the model assessment.

## Full-chain structure prediction proposal

The [scientific model census](scientific_models/README.md) compares providers
and separates monomer prediction, complex modelling, ensemble sampling and
sequence design across the suite.

**Offline reader implemented on 15 December 2026.** [MolI/molsysmt#755](https://git.uibcdf.org/MolI/molsysmt/issues/755)
serves [Praxis #25](https://git.uibcdf.org/MolI/praxis/issues/25).
The inference call remains proposed. No prediction has been run for this work.
The [expanded ownership proposal](scientific_models/architecture_review.md#structural-prediction-and-assessment)
would place full-chain inference and provider-specific APIs in ModelMT.
The [ModelMT design](https://git.uibcdf.org/MolI/modelmt/src/commit/015ea4a9242e400b73d633b535f29cb1e19b6dde/devguide/native_objects.md)
now separates prediction records and assessments from molecular projections.
[MolSysSuite #146](https://git.uibcdf.org/MolI/MolSysSuite/issues/146) tracks
admission. ModelMT has no installable implementation yet. Keep the existing
archive reader usable. Test the [molecular projection](#a-molecular-system-as-the-result)
before introducing a live engine or changing any public return value.
The goal is to retain every candidate for a supplied monomer when no
suitable structure or template is available. Sabueso owns reference identity
and published model discovery. Praxis chooses when to predict and reviews
the results. A monomer alone cannot establish an assembly or independent
support for a template.

### Reopening archived predictions

Use the [staging tool](../devtools/scripts/archive_structure_prediction.py)
for existing local provider files. The
[reader tutorial](../docs/content/user/tools/build/load_structure_prediction.md)
specifies the files, axes and optional declarations. The manifest identifies
the requested sequence. The reader checks each valid candidate independently
against its mmCIF, native H5MSM and supplied confidence artifacts.

```python
restored, reading = msm.build.load_structure_prediction(
    manifest, manifest_sha256=expected_sha256,
    return_report=True, return_recorda=True,
)
facts = reading.operations[0]["outputs"]["structure_prediction"]
```

The internal evidence digest covers JSON without `evidence_sha256`, using
requested-rank order for candidate rows, sorted keys, ASCII escapes and
compact separators. An independent pin covers exact file bytes. The staging
tool assigns a fresh run UUID, then derives each candidate UUID with UUIDv5
using that namespace and the decimal slot. Provenance supplied with prior
files remains declared. Byte consistency cannot establish the invocation,
prove which PAE file originally belonged to a model or authenticate its source.

The [transport controls](../tests/build/test_load_structure_prediction.py)
use synthetic AAG, repeated positions with different scores, distinct author
labels, asymmetric PAE and a missing first slot. They include a clean process
with blocked runtime imports and monitored network attempts, resealed
inconsistent maps, substituted H5MSM coordinates and Recorda journal readback.
These checks qualify neither a provider version nor model accuracy.
The experimental reader currently returns parallel `candidates` and
`confidence` lists. Its report uses `output_index` to address both lists.
When every slot fails, the report mode preserves the rows and both lists are
empty. Keep this archive contract readable during the design review.

### A molecular system as the result

**Molecular projection, 15 December 2026.** A known sequence is already a
molecular system. Both `amino_acids_1:AAG` and a single FASTA record with
those letters convert to three groups, zero atoms and zero structures.
Projecting a prediction would construct a new system with coordinates
and leave the source intact. One or several compatible candidates would
give **one MolSys**. The user could inspect, select, extract, compare and save it
through existing operations. The full prediction record has a wider scope.

**Contract-tested building blocks.** The [two-candidate control](../tests/build/test_load_structure_prediction.py)
manually attaches candidate IDs and pTM using existing scalar columns,
then calls `msm.append_structures` with strict retention. The first slot is
missing. The two valid rows carry scores 0.83 and 0.51. After H5MSM readback
in order `[1, 0, 1]`, scores are `[0.51, 0.83, 0.51]` and IDs and coordinates
follow the same order. Changing just the last copy makes only its score
historical. Extracting two groups makes the whole-chain scores historical.
Permuting the atom inventory of just one input prevents a direct append.
The reader itself still returns the individual candidates. The control
chooses `depends_on_geometry=True` explicitly. This tests one conservative
policy for edits. It leaves the definition of metric validity open.

**What belongs to the molecular system?** An attribute can describe a
particular observation or model. Identify the subject and scope of each
value before deciding how to expose it. In a local check at `f69589ef8`,
extracting `group_index in [0, 2]` from the bundled TcTIM `1tcd.pdb`
retained all 18 [atomic B factors](https://mmcif.wwpdb.org/dictionaries/mmcif_pdbx_v50.dic/Items/_atom_site.B_iso_or_equiv.html)
exactly from the 3,983 source sites. Each value still describes a retained
site in the source model. Whole-model pTM has no equivalent subset operation.
The question "what score did the original model receive?" remains answerable
even when "what score applies to this fragment?" has no answer.

[ModelCIF global](https://mmcif.wwpdb.org/dictionaries/mmcif_ma.dic/Categories/ma_qa_metric_global.html),
[local](https://mmcif.wwpdb.org/dictionaries/mmcif_ma.dic/Categories/ma_qa_metric_local.html)
and [pairwise](https://mmcif.wwpdb.org/dictionaries/mmcif_ma.dic/Categories/ma_qa_metric_local_pairwise.html)
quality metrics offer a useful precedent. Preserve the source axes.
[AlphaFold 3](https://github.com/google-deepmind/alphafold3/blob/main/docs/output.md)
can supply atom pLDDT and separate chain and whole-model pTM. The
[Boltz profile](https://github.com/jwohlwend/boltz/blob/v2.2.1/docs/prediction.md)
uses token pLDDT. Never infer an axis or aggregation solely from the metric name.

**Archive boundary.** A failed attempt can have files and diagnostics
without producing a structure. A result archive must keep all slots,
provider-specific outputs, attempts and mappings independently of any one
molecular projection. Recorda can reference these records. Compare the same
offline operation across two scientific owners before moving a reader
or requiring a shared dependency. Test whether one implementation can
verify artifacts, relocate an archive and resolve candidates without
interpreting the science. Include
two independent predictions with identical coordinates, one missing slot
and a later reassessment. They must retain separate origins. See the
[ownership comparison and TcTIM evidence](scientific_models/architecture_review.md#does-prediction-output-need-its-own-component).

**Alternative under review for the single-chain profile.**
Evaluate a named model-quality query alongside direct keywords. Both would
need to resolve the source, scope and applicability unambiguously, including
when two assessments apply to the same structure. Reuse the
[attribute catalogue](../molsysmt/_private/attribute_catalog.py)
and instance-aware availability checks. A named column alone does not
register a query keyword. An arbitrary column called `ptm` cannot certify
the meaning or scale of a stored score. Require a recognized declaration
and a real delivery path before advertising any of the following attributes.

| Information | Axes for a single standard chain | Scope after extraction |
| --- | --- | --- |
| Candidate ID and provider rank | structure | Preserve source identity even when a structure occurs twice. |
| pTM | structure | Preserve the original score and scope. Never present it as a score for a fragment or a merged complex. |
| pLDDT | structure, group | Project by the actual group map. Keep a partial group's source score distinguishable from a new assessment. |
| PAE | structure, alignment group, evaluated group | Project each axis independently. Keep direction, units and missing values. |

Use the [scalar column contract](h5msm_format.md#named-structure-columns--2026-11-28)
for the first prototype. Today it only accepts one-dimensional values.
For group data, `Topology` owns the group axis and `MolSys` can pass the
actual [source indices](../molsysmt/native/topology.py) to the structural
data during projection. Standalone `Structures` can lack a topology. Require
declared axes and check alignment when composing forms. Deriving groups
from repeated names, file IDs or atom counts would break correspondence.
Keep the extension small and test it with a second, non-prediction observable
before generalizing storage.

**Acceptance checks if native attributes are pursued**

1. Prototype a typed scalar through `msm.get` and `msm.has_attribute` on
   MolSys and H5MSM. Compare it with explicit retrieval of the source
   assessment before fixing public names. Distinguish absent, uncovered,
   current and historical observations. Preserve a real zero. Exercise
   copy, strict append, edits, incompatible source declarations and
   conversion loss reporting. Keep original evidence separate from new values.
2. Add a group observation. With a verified one-token-per-group map, test
   projecting Boltz pLDDT from [0, 1] to the [template convention](../molsysmt/build/_residue_template_transfer.py)
   of [0, 100]. Record the conversion and retain the source scale.
   Test `msm.get` and threshold selection on one explicit structure before
   deciding how multi-structure selections combine. Never silently average.
3. Add ordered pair data. For a source PAE of `[[0,1,2],[3,4,5],[6,7,8]]`
   in Å, querying both group axes in order `[2,0]` should give
   `[[8,6],[2,0]]` in Å. An extraction must instead follow the actual
   output inventory. Exercise sparse coverage across merged components,
   repeated structures, empty selections and selected H5MSM reads without
   loading the full matrix. Version the Structures layer when its schema changes.
4. Route verified existing prediction files through `msm.convert`. Start
   with the unambiguous manifest schema. Reuse the reader's integrity checks
   and the native conversion hub. Evaluate provider directories and ModelCIF
   against original files before adding forms. Avoid interpreting an arbitrary
   JSON, directory or CIF as a prediction. Preserve the existing conversion
   report convention and the separate AlphaFold DB identifier route.
   Reconsider the experimental loader once conversion can preserve all
   diagnostics, including failed slots and a caller-supplied digest.

Check Recorda at conversion and construction boundaries. Preserve the source
and output axes, effective units, omissions and evidence references without
copying dense matrices or sequences into the journal. A read of a prior run
cannot establish how the provider actually executed.

### Proposed inference and shared evidence

**Design sketch only.** The earlier `msm.build.predict_structure` proposal
combined inference and molecular projection. Under the expanded proposal,
the predictor would return a complete prediction record. An explicit
projection would return the native molecular system. The names illustrate
the two boundaries and are unavailable today.

```python
prediction, operation = modelmt.predict_structure(
    molecular_system, engine="Boltz-2", msa=local_a3m, output_directory=new_directory,
    n_candidates=1, seed=711, max_seconds=300,
    return_recorda=True,
)
result = prediction.to_molsys(return_report=True)
molsys = result["molecular_system"]
```

The counts, seed and deadline illustrate an explicit request. Accept a
single sequence or one supplied FASTA record. Require a local A3M whose
query matches the sequence. The canonical alphabet means the 20 standard
amino acids. No UniProt identity or lookup is required. Keep a SHA-256 of
the exact submitted uppercase ASCII letters, without FASTA header, wrapping
or newline, alongside separate original input and MSA hashes. Record parsing
and case normalization. Reject gaps or ambiguous letters in the target,
multiple records and remote inputs before starting the worker.

- The projection would return a native MolSys by default.
  With `return_report=True`,
  follow [other build operations](../molsysmt/build/add_missing_residues.py)
  and return `molecular_system` and `report`. The JSON
  `result["report"]["candidates"]` has one row per requested slot, even
  when no model passes. A row carries `candidate_id`, `requested_rank`,
  `source_rank`, `structure_index`, `status`, `reasons`, maps and artifact
  references. Use `status` values `valid`, `invalid`, `missing` or `failed`
  for technical checks. Map the archive's `output_index` to the initial native
  `structure_index` explicitly. Subsequent extractions can reorder and repeat
  candidate IDs. Missing slots retain a null source rank. Unusable slots
  have a null structure index. Before appending, check the ordered stable
  inventory and chemical states. On incompatibility preserve all originals
  and diagnose the mismatch. Never pick one compatible subset silently.
  Preserve the provider's zero-based model suffix independently of the
  zero-based requested rank. Neither proves diffusion order. Reject duplicate
  or mismatched artifacts without renumbering the remaining models.
- Record `position_to_group_index`, `position_to_chain_index` and
  `token_to_position` per candidate. Use zero-based positions and indices,
  null missing entries and separate original file IDs. Check the token
  order against polymer positions and mmCIF label identifiers, including
  repeated residues. Verify sequence, site uniqueness, coverage, required atoms
  and finite coordinates against the mmCIF and the requested letters.
  Reuse native conversion, sequence and coverage tools. Report chemical
  assignments and omissions separately. Never complete a missing position
  or change a predicted coordinate during import.
- Retain the [Boltz output files](https://github.com/jwohlwend/boltz/blob/v2.2.1/docs/prediction.md)
  by rank. Preserve NPZ pLDDT per token and JSON pTM on the unit interval.
  The [mmCIF writer](https://github.com/jwohlwend/boltz/blob/v2.2.1/src/boltz/data/write/mmcif.py)
  scales pLDDT by 100. Keep this distinct from experimental B factors.
  Request full PAE explicitly. Preserve its original matrix in angstroms.
  In the [Boltz-2 loss](https://github.com/jwohlwend/boltz/blob/v2.2.1/src/boltz/model/loss/confidencev2.py),
  row `i` supplies the alignment frame and column `j` the evaluated token.
  Preserve direction and validate both axes with asymmetric data. Expose
  lengths through PyUnitWizard. A conversion to nm or pLDDT on 0–100 for
  template transfer requires an explicit, recorded projection. Mark absent
  optional fields unavailable. Reject present but inconsistent arrays.
- The local manifest `molsysmt.structure_prediction@1` binds
  `sequence_sha256`, candidate IDs, ranks, maps, software and weight
  identities, requested and effective
  parameters, seed, limits, statuses and relative artifact paths with
  SHA-256 digests. Persist IDs once per run and slot. Verify the retained
  mmCIF, confidence files and H5MSM on relocation and reopening. A fresh
  load must not require weights, Boltz, Torch, the original MSA or a network.
  [Recorda](recorda_provenance.md) should retain separate run and read
  operations with bounded facts, manifest digest, counts and failure causes.
  Keep raw sequences, alignments and matrices out of the journal.

### Feasibility and acceptance

The [PATCHR worker](../molsysmt/build/_patchr_loop_worker.py) conditions
on observed flanks. Reuse the current-interpreter worker pattern and
[shared asset inventory](shared_development_data.md), subject to independent
verification. Its gap recovery evidence does not qualify whole-chain inference.
[Boltz 2.2.1](https://github.com/jwohlwend/boltz/blob/v2.2.1/pyproject.toml)
requires Python below 3.13 and NumPy below 2. Evaluate a single Python 3.12
environment containing MolSysMT, the proposed component and this optional
provider. Check which distribution owns the `boltz` import, since PATCHR
uses that name too.
Keep the Python 3.14 development environment available for the loader.

The [provider entry point](https://github.com/jwohlwend/boltz/blob/v2.2.1/src/boltz/main.py)
invokes a downloader before validating inputs, including a check for
affinity weights. The shared inventory lists structure weights and the
molecular dictionary only. Require a verified local structure-only route
that bypasses acquisition entirely, with network access denied. Reject
missing assets before execution. No remote MSA, fallback engine or shared
cache writes. Use a fresh output directory. Apply DepDigest only to the
live route, ArgDigest at both public boundaries and SMonitor for diagnostics.
Distinguish unsupported input, missing engine, import failure, absent or
mismatched assets, timeout, execution failure and unreadable results.
Preflight errors retain their typed diagnostics. Once a run starts, preserve
all requested slots even on failure. For the proposed projection, test
`molecular_system=None` with diagnostic rows when no common system can be
returned. Without a report, fail explicitly and identify the retained manifest.

Start with a pinned archived result, engine imports blocked and network
attempts monitored. Check sequence and confidence mismatches, missing
ranks, reordered rows, corrupt files, unavailable assets and a failed worker.
Then qualify one public monomer with a local A3M and a bounded resource
budget. Match every retained candidate to its native files and reopen in
the offline environment. Multichain predictions, modified residues, affinity
and remote providers are outside this first profile.

## Steric radius sensitivity

[Forgejo #746](https://git.uibcdf.org/MolI/molsysmt/issues/746) asks whether
changing the radii simply changes the severity of the steric screen.
On 14 December 2026 we ran the [comparison](../benchmarks/steric_radius_sensitivity.py)
on MolSysMT `2611a71c6`. The [counts and input digests](../devtools/data/steric_radius_sensitivity_20261214.json)
cover six cases and nine combinations of case and exclusion policy.
The [regression tests](../devtools/tests/test_steric_radius_sensitivity.py)
use bundled inputs. The two additional prepared controls are private.

**Decision.** Keep elemental `vdw` as the default and offer ProtOr for
comparisons of typed heavy atoms. Choose and record the definition, H
treatment, threshold and exclusions before comparing proposals. Neither
model consistently selects a subset of the other. Adjusting one threshold
cannot recover the same atom identities. This panel has no independent
labels of structural defects and gives no basis for ranking the models
by accuracy, accepting a structure or automatically moving a side chain.

### Observed 181L protein

We evaluated the same 825,070 unordered pairs of 1,289 protein heavy
atoms under each definition. All sites received ProtOr types. Bond paths
through three edges excluded 5,046 pairs. Each affected group count is
the union of both sides before limiting the witnesses.

| Threshold (Å) | Both | Elemental only | ProtOr only | Total elemental / ProtOr | Affected groups elemental / ProtOr |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0.30 | 22 | 54 | 17 | 76 / 39 | 99 / 53 |
| 0.35 | 14 | 33 | 9 | 47 / 23 | 72 / 35 |
| 0.40 | 5 | 20 | 6 | 25 / 11 | 43 / 18 |
| 0.45 | 2 | 4 | 7 | 6 / 9 | 10 / 14 |
| 0.50 | 2 | 1 | 5 | 3 / 7 | 6 / 11 |

At 0.40 Å the [31 pairs](../devtools/data/steric_radius_181l_20261214.csv)
span 25 elemental and 10 ProtOr group pairs. Eleven individual groups
occur in both screens, 32 only in the elemental screen and seven only
with ProtOr. The CSV records original indices, roles, types, assignment
sources, distances, both pairs of radii and signed overlaps in nm.
At fixed distance the change in overlap equals the change in the sum
of radii.

- Of the 20 elemental-only hits, 19 are C3H0–O1H0. The sum decreases
  by 0.19 Å, from 3.22 to 3.03 Å. Seventeen join two backbone sites
  and two join backbone and side chain. His31 ND1–Asp70 OD2 crosses
  the boundary with a decrease of just 0.01 Å, from 0.40788 to 0.39788 Å.
- ProtOr alone flags four C–C and two C–N pairs. Five join two side
  chains. The sums increase by 0.09 to 0.36 Å.
- Both maxima occur at Asp159 OD1–Lys162 NZ, indices 1261 and 1288.
  At 2.325454 Å their overlaps are 0.744546 and 0.734546 Å. Explicit
  hydrogen geometry is unavailable in this input.
- For Lys16 O–Ile17 C and Met1 CG–Trp158 CE3 we translated only the
  second atom in separate copies. Each boundary was tested 0.001 nm
  inside, exactly on it and 0.001 nm outside. All four triples gave
  one, one and zero hits. All other coordinates stayed exact.

### Other environments and exclusions

- **181L protein against benzene.** The six ligand carbons use elemental
  fallback assignments. Of 7,734 eligible pairs, only Val111 CG1–BNZ400
  C5 reaches 0.30 Å with ProtOr (0.33375 Å). It falls below 0.35 Å.
  Keep this mixed assignment separate from fully typed protein sites.
- **1TCD interface.** Of 3,644,272 heavy pairs between chains 0 and 1,
  only Thr76 OG1–Glu98 OE1 reaches 0.40 Å, with elemental radii
  (0.50111 versus 0.34111 Å). Explicit hydrogen geometry is unavailable.
- **1L2Y, structure 0.** The graph excluded 618 pairs. The sole hit
  at 0.40 Å was Asp9 O–Ser14 OG with elemental radii. It also meets
  Baker–Hubbard geometry (H–A 0.15537 nm, D–H–A 167.42°).
  The mapped OpenMM model excluded 379 pairs and retained 239 modified
  interactions. At 0.40 Å this gave 22 elemental and 49 ProtOr hits,
  including 21 shared hits. All 49 additional distinct pairs were marked
  modified. The ordinary pairs agreed. Report modified 1–4 interactions
  separately when comparing the two policies.
- **Prepared TcTIM interface.** Two P52270 fine controls from one parent
  each had 3,705,625 eligible pairs and no interchain exceptions.
  Both policies agreed. Neither definition found a hit at 0.40 Å.
  At 0.30 Å ProtOr alone selected Leu47 CD1–Ile83 CD1 in both controls
  (0.33025 and 0.39327 Å for seeds 732 and 1732). Only the second
  reached 0.35 Å. The mapped Lennard-Jones terms for these pairs were
  −0.08940 and +0.11676 kJ/mol, respectively. The corresponding Coulomb
  terms were +5.60358 and +5.80186 kJ/mol. Treat each energy as a model
  diagnostic. A geometric hit alone does not establish repulsion.

### Reproduce the comparison

Run from a Git checkout with SciPy, OpenMM and Recorda installed.
Use a new output directory. For the full comparison first follow the
[shared data verification](shared_development_data.md#verifying-and-using-a-dataset)
with `dataset=benchmarks/steric-radius-746-20261214`. The second command
below uses the verified directory. Run either command according to access.

```bash
out=$(mktemp -d "${TMPDIR:-/tmp}/msm-746.XXXXXXXX")
python -m benchmarks.steric_radius_sensitivity "$out/bundled"
python -m benchmarks.steric_radius_sensitivity "$out/panel" --tims-directory "$data_root/$dataset"
```

We repeated the full panel from the shared H5MSM files. All six case
reports matched the original archive run exactly after removing journal
names and operation IDs. The benchmark checks each input digest before
loading it. All cases use
structure and chemical state 0, Cartesian distances, no periodic images
and heavy atoms only. It checks the independent sparse neighbor search
against the public witnesses at 0.30 and 0.40 Å and compares all five
counts with `max_witnesses=0`. The inclusive test subtracts 1e−12 nm
from the threshold. Coverage was complete. The cap preserved counts,
affected groups and maxima. Boolean adjacency powers use every atom
for paths of length one to three. The alternative model uses AMBER14,
CutoffNonPeriodic at 1 nm, default reaction field, no constraints,
flexible water and no center-of-mass remover. We verified the system,
atom map and coordinates before using the OpenMM inventories. Only
zeroed exceptions were excluded. For structures with explicit H we used
Baker–Hubbard with `assume_complete_connectivity=True` and checked H–A
distances and D–H–A angles independently on the input coordinates.

Each case file retains original axes, exclusions, the union of qualifying
pairs from 0.30 Å upward, strata and operation references. The full run
reopened 139 Recorda operations, including 126 steric screens, nine
model operations and four energy calculations. To inspect a stored
operation, pass the path `output / "recorda" / ref["journal"]` and
`ref["operation_id"]` to `recorda.inspect_operation`, with `ref` taken
from the corresponding profile's `metrics[definition]["operations"]`.

## Linux development check on 14 December 2026

At `43bbb2a3d`, the default suite selected 36,906 tests on Linux with
Python 3.14.10, OpenMM 8.6.1 and MDTraj 1.11.2. Eight disjoint partitions
used pytest-receptor, JUnit and a combined eight-core CPU allocation.
A process limit interrupted one partition during concurrent OpenMM work.
The replacement repeated all 4,081 tests of that partition and serialized
the OpenMM families. No results from its interrupted attempt count.
Six optional modules skipped collection (OpenFF and pytraj) and the default
selection excluded 40 LEaP cases.

| Coverage | Passed | Skipped | Failed |
| --- | ---: | ---: | ---: |
| Original selection with the replacement partition | 36,784 | 107 | 15 |
| Same tests after targeted repeats through `0db89d629` | 36,799 | 107 | 0 |

The repeats also passed 47 checks outside the original selection.
The corrections cover [OpenMM metadata](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#empty-structure-axis-in-openmm),
mass units, executable documentation and
[MolSysViewer delegation](molsysviewer_addon.md). The receipt joins each
test once across the original selection and repeats. A full run on a
single corrected revision remains separate from this development check.

The operator retained the JUnit files, pytest-receptor events and
`reconciled-retry2.json` under the private Ixtlilton run
`molsysmt-20261214-Fq6KYkvu`. The SHA-256 of `SHA256SUMS` is
`0f826bb51112c2906b4647759940e9920629187374542c23ea52e59e7f2b79aa`.

The subsequent [pair inspection](https://git.uibcdf.org/MolI/molsysmt/issues/745)
landed in `2ec6aa461` with [separate tests](../tests/molecular_mechanics/test_non_bonded_pair_parameters.py).
All 130 targeted checks passed, including the steric controls, particle
order, OpenMM references and MolSysViewer preflight. The eight Python
blocks from the two tutorials and the export recipe also ran successfully.
The operation uses the prepared atom axis for both OpenMM exception inventories.
Compare the inventories with geometric exclusions on matching structures
and chemical states. A per-pair energy diagnostic remains separate.

## Resume after the 5 December pause

Historical baseline. For current development use the
[16 December handoff](#resume-on-16-december-2026).

Use Forgejo `main` as the development baseline. At the pause, the verified
product revision is `50406ff996b022605bd458fa054b077127b75f59`. The editable
Linux environment `MolI_dev@3.14` loaded MolSysMT `0.24.0+8.g50406ff99`
and its Rust extension from that checkout. `pip check` and two smoke tests
passed after the synchronization. When resuming, check the branch and the
actual import origin from outside the repository. Use the shared manifests
for non-Git fixtures and keep generated outputs in a disposable directory.
[Shared development data](shared_development_data.md) ·
[Post-tag execution receipt](../devtools/data/post_024_engine_and_conversion_20261205.json)

The published `0.24.0` tag points to `600e76ad4f915fea9cdb9053eda03b170e16df09`.
It is a source tag with a Linux x86-64 and Python 3.14 qualification. The
maintainer accepted the earlier full suite and exact-tag focused validation,
including successful reruns of the original seven failures and the 118
scientific evidence cases. Keep subsequent development results attached to
the revision and environment that produced them.
[Annotated source tag](https://git.uibcdf.org/MolI/molsysmt/src/tag/0.24.0)

### 1. Expand MDTraj HDF5 and AMBER conversion tests

On 2026-12-07, the Linux/Python 3.14.10 profile with MDTraj 1.11.2 passed all
14 direct and public cases for the seven selected HDF5 routes. Both input
forms were tested with native topology, structures and molecular systems.
The file form was also tested with H5MSM output. A provider-written fixture
checks atom names, stored group IDs, bond correspondence, coordinates, time
and boxes in structure order `[2, 0, 2]` with atom selection `[1, 3]`.
The MDTraj writer omits atom serials from its embedded topology. The tests
also verify open-reader position and unchanged source bytes. The focused
campaign passed 75 tests, including the conversion partition check.
[HDF5 conversion cases](../tests/conversion_truth/test_declared_mdtraj_hdf5_edges.py) ·
[Structure counts](../tests/conversion_truth/test_mdtraj_file_structure_count.py) ·
[Selected adapters](../tests/conversion_truth/test_selected_external_adapters.py)

The same profile with OpenMM 8.6.1 passed 78 AMBER tests, including the
parameter-import controls. Both the registered adapters and `convert()`
exercise the `.inpcrd` routes to Structures and the OpenMM coordinate reader.
The reader requires the complete coordinate record. Native Structures retain
the requested atom order and repetitions. Public composition of the pentalanine
`.prmtop` and `.inpcrd` agrees with the OpenMM source particle names and coordinates
in nm for the selected water. Subset writes on both file forms reject before
changing an existing destination.

The follow-up extends the profile to 267 of 590 edges. Direct and public
AMBER topology conversions check selected atom positions, source labels and
remapped bonds. The OpenMM and MDTraj topology paths honor a selection,
and the parameterized OpenMM System path rejects changes to its particle
axis before construction. The open INPCRD reader reports its atom count
from stored positions and delivers ordered, repeated positions to native
Structures. The focused AMBER campaign passed 74 checks.

The next follow-up covers 273 of 590 declared edges. The PRMTOP and INPCRD
identity file exports preserve the original bytes. The OpenMM identity
routes retain the complete reader and reject partial projections. PDB and
OpenMM Modeller export align a PRMTOP selection with either full-source
positions or coordinates already in selected source order. An incompatible
coordinate axis leaves a pre-existing output untouched. The focused AMBER,
profile, and adapter-reference run passed 156 cases on Linux/Python 3.14.10.
PyTraj's optional checks still need an environment with PyTraj installed.

The HDF5 follow-up covers 277 of 590 declared edges. Four additional routes
have direct and public tests for MDTraj and OpenMM outputs. The trajectory
route now accepts scalar, empty, and ordered or repeated structure selections.
It reads contiguous runs of requested positions once and preserves their
order, time and box in the returned trajectory. The OpenMM topology route
closes its temporary reader. The tests check atom identity, group IDs,
remapped bonds, unchanged source bytes and the position of a caller-owned
reader. The focused campaign passed 112 tests on Linux/Python 3.14.10.

The next HDF5 follow-up reaches 281 of 590 declared edges. It exercises
the four remaining routes in the HDF5 source family. A subset HDF5 export
uses the same atom order for coordinates, velocities and the embedded
topology. The tests reopen the output and verify time, cell and per-structure
fields, atom identities and remapped bonds. A failed write leaves the
original file and caller's cursor intact. Files with coordinates and
no embedded topology can still be subset and retain that property.
The two reader routes require
the complete file and reject subset requests. PDB export retains ordered
coordinates at PDB precision and refuses empty outputs before writing.
The focused runs passed 264 HDF5 and documentation checks, followed by
47 file-transaction, PDB and public API checks.
[HDF5 follow-up](../tests/conversion_truth/test_declared_mdtraj_hdf5_edges.py) ·
[AMBER coordinate tests](../tests/form/file_inpcrd/test_getters.py) ·
[AMBER reader selection](../tests/form/file_prmtop/test_openmm_reader_selection.py) ·
[Conversion coverage #29](https://git.uibcdf.org/MolI/molsysmt/issues/29) ·
[AMBER parameter inheritance #711](https://git.uibcdf.org/MolI/molsysmt/issues/711)

The PDBFixer to OpenMM Modeller route brings the executable profile to
282 of 590 edges. Whole, empty, reversed and repeated selections are checked
against independent atom names, bonds and positions in nanometers. The reverse
conversion and PDBFixer subset extraction use the same OpenMM atom ordering.
[Conversion controls](../tests/conversion_truth/test_selected_external_adapters.py) ·
[Extraction controls](../tests/form/pdbfixer_PDBFixer/test_selected_extraction.py)

Three further PDBFixer routes bring the executable profile to 285 of 590 edges.
The direct adapters and public conversions to native `MolSys`, `Topology` and
`Structures` have controls for atom identities, retained bonds and geometry
on the selected axes. Repeating or omitting a structure now selects matching
periodic boxes, and an empty structure selection retains its atom dimension.
[Native conversion controls](../tests/form/pdbfixer_PDBFixer/test_native_conversion_axes.py) ·
[Forgejo #29](https://git.uibcdf.org/MolI/molsysmt/issues/29)

PDBFixer exports to MDTraj Topology and Trajectory bring the execution profile
to 287 of 590 routes. Both public and direct conversions are checked against
the OpenMM atom hierarchy and retained bonds. The trajectory tests compare
coordinate rows, triclinic cells and times for reordered atoms and repeated
structures, including a non-default application unit policy.
[MDTraj conversion controls](../tests/form/pdbfixer_PDBFixer/test_mdtraj_conversion.py) ·
[Forgejo #29](https://git.uibcdf.org/MolI/molsysmt/issues/29)

The final three PDBFixer destinations are PDB file, OpenMM Topology and
PDBFixer itself. All 13 direct routes from this source now have executable
controls in the inventory. The global profile reaches 290 of 590. File tests
reopen individual and repeated poses and verify coordinates, labels, the cell
and explicit bond endpoints. In-memory tests check source atom IDs, precision
and whether repair decisions still address the copied inventory.
[PDBFixer export controls](../tests/form/pdbfixer_PDBFixer/test_pdb_and_inventory_exports.py) ·
[Conversion inventory #29](https://git.uibcdf.org/MolI/molsysmt/issues/29)

The two OpenMM imports into PDBFixer bring the executable profile to 292 of
590 routes, with 298 still awaiting controls. Direct and public tests compare
the source chemistry and full-precision pose with the imported object. A
composed topology and coordinate source also has controls for reversed and
repeated atom selections on a chosen structure.
[OpenMM import controls](../tests/form/openmm_Topology/test_pdbfixer_conversion.py) ·
[Conversion inventory #29](https://git.uibcdf.org/MolI/molsysmt/issues/29)

The eight registered exports from `openmm.PDBFile` bring the executable
profile to 300 of 590 routes. Public conversion now reaches MDTraj Topology
and empty native model selections retain their atom dimension. The
[PDBFile controls](../tests/form/openmm_PDBFile/test_conversion_axes.py)
compare source labels, bonds, model order and cells, and reopen the Recorda
operation to check dispatch and selected axes.
[Profile and remaining coverage](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#openmm-pdbfile-exports)

The [OpenMM runtime controls](../tests/form/openmm_Simulation/test_runtime_exports.py)
bring the profile to 315 of 590 routes. Simulation, Context and State
contribute twelve conversions to other forms and three explicit same-object
routes. They check particle correspondence, captured fields, time, box,
ownership and Recorda evidence. [Independent copies](https://git.uibcdf.org/MolI/molsysmt/issues/71)
remain open. The [execution report](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#openmm-runtime-exports)
separates the selected regressions from the inventory count.

OpenMM Context conversion also accepts per-context platform properties.
The Linux/Python 3.14 CPU checks verify the effective properties and
unchanged platform defaults. The existing Conda Python 3.12 runtime with
OpenMM 8.6.1 and NVRTC 12.9 verified CUDA double precision on logical
device zero for all three OBC2/ACE models across structure order
`[3, 0, 2, 1]`. All 36 role energies were evaluated and the 12 signed
terms matched the archived CUDA values exactly. The separate shared Python
3.14 runtime has NVRTC 13.5 and its CUDA initialization returned
`CUDA_ERROR_UNSUPPORTED_PTX_VERSION` with Ixtlilton's 580.178.04 driver.
[Per-context platform properties #715](https://git.uibcdf.org/MolI/molsysmt/issues/715)

### ElastNetMT receiving controls

- The prepared 181L control returned `24.999999999999822 kJ/mol` from the
  dedicated restraint group 31. The five physical forces retained shared
  group 0 and the result agreed with OpenMM's direct query.
  [Force-group report #692](https://git.uibcdf.org/MolI/molsysmt/issues/692)
- A two-particle constrained minimization exposed successive OpenMM penalty
  phases, a reset local iteration counter and the last callback. The sampled
  relative distance errors and the final projected constraint error are
  reported separately. A second control used prepared 181L with 2,612 atoms
  and 1,318 constraints. At the 360-callback cap, the public history retained
  256 rows and agreed with OpenMM's direct reporter on every retained row
  from the same start. The penalty changed from `1e6` to `1e7 kJ/mol/nm²`
  and the local iteration reset at callback 310. The last raw relative
  error was `0.003273`, and the projected error was `2.99e-6`.
  [Optimizer history #708](https://git.uibcdf.org/MolI/molsysmt/issues/708)
- [Callback coordinates #753](https://git.uibcdf.org/MolI/molsysmt/issues/753)
  extend that history on live OpenMM Contexts. The
  [CPU and Reference controls](../tests/molecular_mechanics/potential_energy_minimization/test_callback_positions.py)
  compare the same optimization with and without coordinates, match a
  direct OpenMM reporter across penalty restarts and separate the raw
  budget endpoint from the projected Context. With eight callbacks and
  stride two, scalar history retains 1, 3, 5, 7 and 8. A two-sample
  budget returns 7 and 8. The user supplies ordered particle indices
  from the verified preparation map or requests all particles.
  Praxis owns analysis of the geometry and the interpretation of gaps.
- The 2,612-atom prepared 181L model on CPU in OpenMM 8.6.1 produced identical
  coordinates for `4 + 3` steps and one seven-step run when both independent
  starts used the same Langevin and thermal velocity seeds. The endpoint was
  reattached to the native preparation in source atom order and state 0.
  [Bounded dynamics #685](https://git.uibcdf.org/MolI/molsysmt/issues/685)
- The 181L experimental PDB yielded 138 mapped Cα occurrences in five images
  at 12 Å with lattice shell one, and 144 in six images with shell two.
  Independent brute-force distances and the original six SMTRY operations
  verified each source index and transformed position on the nonorthogonal
  cell. The implemented reader covers the original PDB and its parsed handler.
  [Mapped crystal contacts #706](https://git.uibcdf.org/MolI/molsysmt/issues/706)

### Deposited construct sequences for Praxis

The public `topology.get_deposited_sequence` reads PDB and PDBx declarations
from the original file or a parsed document. The bundled 1TCD BinaryCIF
declares 249 polymer positions in both A and B. A begins with SER at PDB
number 3 and an unknown author number. B begins with SER at PDB and author
number 3. Tests distinguish a missing reference, partial numbering, conflicting
assignments and alternative monomers at a single position. The MolSysViewer
add-on inventory lists this source-document query separately because an
extracted scene can lack the original declaration.
[Praxis request #722](https://git.uibcdf.org/MolI/molsysmt/issues/722) ·
[Public reference controls](../tests/topology/test_get_deposited_sequence.py)

### Ambiguous sequence and SMILES inputs

The public form detector reads bare `CCC` as a one-letter peptide sequence.
`amino_acids_1:CCC` selects that same form. With RDKit, `smiles:CCC` selects
propane. If the SMILES detector is unavailable, the latter spelling raises
`NotSupportedFormError`. This contract lets Sabueso ask for a prefix before
looking up a property when the user's intended molecule is ambiguous.
[Sabueso request #719](https://git.uibcdf.org/MolI/molsysmt/issues/719) ·
[Detection controls](../tests/basic/test_get_form_prefixes.py)

### Sabueso sequence coverage

`topology.get_sequence_alignment(return_report=True)` returns counts, coverage
fractions and the original source positions from one selected alignment. The
mapping includes substitution columns and uses `None` for gaps. With
`alignment_index=None`, several optimal alignments raise an argument error.
The existing alignment and identity calls retain their default return values.
Sequence-based Card acceptance remains a Sabueso decision.

The `ACD`/`MACDE` control reports three identical pairs with query coverage
3/3 and reference coverage 3/5. Reversing the inputs swaps the coverage
denominators. With Linux, Python 3.14 and Biopython 1.88, both protein copies of
1SUX reported 250/250 identical query positions and 250/251 reference coverage.
The copies of 1TCD reported 248/248 and 249/249 identical query positions with
reference coverage 248/251 and 249/251. Their source group maps matched the
original molecular inventories and the existing identity correspondence. All
four alignments were unique under the selected scoring.

The receiving check used the manifest-verified `structures/1SUX.pdb` and
`structures/1TCD.pdb` under AlloMT's shared `local_data` and the canonical
[UniProt P52270 FASTA](https://rest.uniprot.org/uniprotkb/P52270.fasta) with
SHA-256 `d883d8c67ad650ede5aad820296383d7847b1ee16d893ce54de52723f945cafd`.
[MolSysMT #720](https://git.uibcdf.org/MolI/molsysmt/issues/720) ·
[Sabueso #161](https://git.uibcdf.org/MolI/sabueso/issues/161) ·
[Alignment regression tests](../tests/topology/get_sequence_alignment/test_get_sequence_alignment.py)

### Per-call provenance for target preparation

The [Recorda developer contract](recorda_provenance.md) lists the adopted
boundaries, capture behavior and evidence. The initial pilot established
conversion, extraction and pairwise sequence alignment. The preparation
delivery added assembly construction and residue insertion and verified
the nesting of their recorded public child operations.
[MolSysMT #721](https://git.uibcdf.org/MolI/molsysmt/issues/721) ·
[MolI #99](https://git.uibcdf.org/MolI/MolI/issues/99) ·
[Integration guard](../tests/basic/test_recorda_call_provenance.py)

#### Preparation coverage

| Public operation | Coverage and evidence owned by the operation |
| --- | --- |
| `model_terminal_segment` | Implemented. Capture the flank, fit, sampling budget, stop reason and bounded candidate summaries, including unsuccessful screens. [Terminal search control](peptide_reconstruction_plan.md#fixed-backbone-terminal-alternatives) |
| `get_missing_residue_coordinates_from_template` | Next proposal boundary. Record the donor reference, resolved gap and flank, executed route, fit and junction summaries, and the native outcome and reasons. Cover unavailable candidates and exhausted alignment budgets as ordinary scientific outcomes. |
| `model_missing_loop` | Proposal boundary. Record the actual provider and version, seed, attempt budget, attempted outcomes and available artifact hashes. Preserve provider failures, budget limits and geometry screening separately. Limit per-attempt evidence without serializing trial coordinate arrays. |
| `add_missing_heavy_atoms`, `add_missing_terminal_cappings`, `add_missing_hydrogens` | Implemented for the corresponding reconstruction and observation scopes. [Recorda coverage](recorda_provenance.md#checking-preserved-observations) and [three original ModelCIF controls](BUILD_ECOSYSTEM.md#receiving-control-for-retained-observations). |
| `apply_hydrogen_addition` | Implemented in [#747](https://git.uibcdf.org/MolI/molsysmt/issues/747). Check original parent positions and the complete addition axis before transferring H. Preserve both maps in [preparation history](../tests/build/test_apply_hydrogen_addition.py). |
| `add_terminal_atoms` | Preparation boundary. Reuse the step history for provider, effective source scope, atom counts, losses and measurement coverage. Capture the native decision before returning an external form. |
| `potential_energy_minimization` | Mechanics boundary. Reuse execution metadata and the stopping summary for the actual OpenMM platform, mobile atom scope, budget and convergence. Keep the optional optimizer trace in the native report. Cover the empty selection and native in-place failure contracts. |

[MolSysMT #729](https://git.uibcdf.org/MolI/molsysmt/issues/729) ·
[Preparation integration guard](../tests/build/test_preparation_recorda.py)

### Terminal peptide reconstruction and local minimization

Start with the public Cα measurement in #724. Use it to evaluate the terminal
candidates in #723. The fixed-environment minimization in #725 can proceed
independently. The implementation plan records the 1TCD pilot, the existing
OpenMM restraint tools and the controls for preserving the physical model.
[Implementation plan for Forgejo #723–725](peptide_reconstruction_plan.md)

#### TMol Cartesian refinement pilot, 14 December 2026

**Experimental.** Keep TMol as a candidate for structural refinement.
The pilot runs from the checkout and adds no public engine or runtime
dependency. The [runner](../benchmarks/tmol_refinement.py) and
[measurements](../devtools/data/tmol_refinement_20261214.json) cover two
prepared single-chain inputs. The [controls](../devtools/tests/test_tmol_refinement.py)
also reject broken atom maps, a displaced fixed atom, unexpected connectivity
and an incomplete N-terminal ammonium group.

The [reviewed checkout](https://github.com/RosettaCommons/tmol/tree/38ed9ebe86e9d275d945600170d0dc6181a1935a)
uses BSD-3-Clause. The run used the [TMol 1.1.0 wheel](https://pypi.org/project/tmol/1.1.0/)
and CPU PyTorch 2.15.0 on Linux x86-64 with Python 3.14.10. The binary
installation needed conda-forge `biotraj=1.2.2=py314hf3b331d_3` since
the PyPI binary-only install could not resolve that package for this
interpreter. Install it in the disposable MolSysMT environment first.
Follow the [installation guide](https://rosettacommons.github.io/tmol/latest/installation.html)
and keep both engines in the interpreter running MolSysMT. The tested
TMol and CPU PyTorch wheels had SHA-256 digests
`6841b81b050b7fd4e68d9211dacb43fe69adc2c88a33303ceb8195afbcd0ed94`
and `f089c94912c955269a20e5fee6b6a371209b610849c9ece26e908a748d87a723`.
The editable installation's version metadata predates the checkout.
The receipt identifies the imported package by its Git tree at
`c4c0c08b9`, hashes the native module and both benchmark sources,
and records the effective software versions and score weights.

Use a fresh private run directory and remove the disposable journal after
verifying the receipt. A second process reproduced the complete result
byte for byte on the same host.

```bash
run_dir=$(mktemp -d "${TMPDIR:-/tmp}/msm-tmol.XXXXXXXX")
export RECORDA_JOURNAL_DIR="$run_dir/journal"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export OPENMM_CPU_THREADS=1 NUMBA_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=-1
python -m benchmarks.tmol_refinement "$run_dir/result.json"
python -m pytest --receptor=llm -n0 devtools/tests/test_tmol_refinement.py devtools/tests/test_loop_recovery_controls.py
```

The [Cartesian minimizer](https://github.com/RosettaCommons/tmol/blob/38ed9ebe86e9d275d945600170d0dc6181a1935a/tmol/optimization/_minimizers.py#L452)
received the full prepared system with a Boolean mask. The bridge mapped native
indices through canonical atom names and TMol's PoseStack indices.
It verified both permutations, element and group identities, terminal
variants, bond endpoints and all supplied positions in float32 Å.
[Hydrogen optimization](https://rosettacommons.github.io/tmol/latest/user_guide/optimization.html)
was disabled. On Met-enkephalin the unadjusted import replaced the
first N-terminal H while keeping the atom count. The bridge translates
`H` to `H1` only after verifying the N-bound triplet. Only the mobile
coordinates are written into a native copy. All 68 fixed atoms in
Met-enkephalin and 570 in 1VII stayed exact. Recorda stored a summary
and a digest covering the full maps for each case. Both journals reopened
with matching results.

Met-enkephalin's middle glycine passed the geometry checks before and
after refinement. Its score fell from 517.19 to 510.03. For 1VII, withhold
ALA and VAL at group indices 8 and 9, take the first unrefined PDBFixer
proposal with seed 711, add the missing H atoms and allow only the 26
new atoms to move. The withheld positions enter only the evaluation.
The backbone RMSD uses a fit to the two observed groups on each side.
OpenMM Reference evaluates every endpoint on the same AMBER14 system
without constraints or a cutoff. The longer direct and sequential runs
are exploratory controls added after observing the first inversion.

| 1VII endpoint | Backbone RMSD (Å) | beta2016 | Potential (kJ/mol) | Mobile force RMS (kJ/mol/nm) | Cα geometry | Heavy atom overlaps |
|---|---:|---:|---:|---:|---|---:|
| Raw proposal | 1.670 | 2028.28 | 75804.08 | 394595.79 | L/L | 29 |
| TMol, budget 200 | 0.645 | 832.06 | 3068.52 | 1073.50 | L/L | 0 |
| OpenMM, budget 200 | 0.767 | 881.62 | 2561.82 | 17.36 | L/D | 0 |
| OpenMM, budget 1000 | 0.772 | 881.13 | 2561.25 | 5.08 | L/D | 0 |
| TMol then OpenMM, budgets 200 and 1000 | 0.592 | 847.55 | 2598.69 | 5.57 | L/L | 0 |

The overlap screen uses van der Waals radii, a 0.04 nm threshold and
exclusions through three bonds. The independent 0.18 nm junction screen
found two initial clashes and none after refinement. The direct OpenMM
control reached its force tolerance of 10 kJ/mol/nm with an inverted
valine Cα. The sequential control met that tolerance and passed the
geometry screen despite a higher potential. These observations apply to
this starting geometry.

[Rosetta scores](https://docs.rosettacommons.org/docs/latest/rosetta_basics/Units-in-Rosetta)
have no general conversion to kJ/mol. TMol returned no stopping reason.
The maximum absolute mobile gradient in score units per Å was 0.00558 on
the peptide and 0.07669 on 1VII against 0.01 requested. The latter
remains above tolerance. Keep score decrease, gradient, force and geometry
as separate observations. Before considering a public operation, repeat
the direct and sequential controls across the held-out panel with more
seeds, count every rejected preparation and test chemical variants.
Torsional moves, repacking, FastRelax and GPU execution remain untested.

#### Paired loop refinements, 14 December 2026

**Experimental.** This [panel](../benchmarks/loop_refinement_panel.py) compares
refinement of a shared proposal. Retain the first raw PDBFixer candidate even
when it fails geometry, allow one attempt and 40 seconds for generation, and
use seeds 711 and 1729 for generation and hydrogen placement. Both stages
vary together. This stress test differs from the four-attempt recovery study.
The original 1VII and 1ATP gaps have lengths 2, 4, 7 and 10. Keep the three
additional Trp-Cage (1L2Y) gaps of lengths 2, 4 and 7 separate. Overlapping
gaps and seeds from one protein are correlated.

The [receipts](../devtools/data/loop_refinement_panel_20261214.json) include
each preparation outcome, an independent [FIRE stopping check](pending_proposals/openmm_openmmtools_capability_review_20261117.md#minimizer-review-and-measured-controls-14-december-2026),
input hashes, method settings, versions, coordinate digests and local
measurements. The Recorda summary of each comparison was reopened and
checked. Its case digest covers the complete maps and geometry before
compaction. Timing covers a whole comparison. Peak RSS is the cumulative
high-water mark of the Linux parent process. These are operating observations
only. No step, iteration or wall-time equivalence is assumed across methods.

Use the one-thread environment above, adding conda-forge
`mpiplus=0.0.3=pyhd8ed1ab_0` and the OpenMMTools dependencies. Set
`OPENMMTOOLS_SRC` to the checkout of `f6fe77ad09a1122ffe87e29e5b76a4c2761b5be2`.
The two original pilot scripts at `fb7d472e2` pin the exact sources for
the earlier two-case receipt.

```bash
export PYTHONPATH="$OPENMMTOOLS_SRC:$PWD"
python -m benchmarks.loop_refinement_panel "$run_dir/panel.json"
python -m pytest --receptor=llm -n0 devtools/tests/test_loop_refinement_panel.py
```

The seven-chain 1ATP system includes SEP, TPO, ATP, manganese and water.
The current bridge requires one complete chain. All eight attempts on
1ATP stopped before generation. We retained the original environment and
recorded unavailable coverage. No comparison on an isolated chain could
qualify the full system.

Use the original junction, handedness and heavy-atom screen. Count recovery
when the screen passes and the flank-aligned backbone RMSD is at most
0.2 nm. Report the 10 kJ/mol/nm mobile-force criterion separately. The TMol
score gradient is a different quantity. OpenMM used Reference and the same
AMBER14 model throughout each comparison. The two OpenMMTools integrators
started from the raw inputs with zero velocities and ran for up to 1000
requested steps, checking the mobile force every ten steps. L-BFGS used
a limit of 1000 iterations for the direct and sequential comparison. A
200-iteration control remains in the receipts.

Across the 14 evaluable proposals, the two 1VII recoveries used the
two-group gap at both seeds. The only Trp-Cage recovery used the two-group
gap at seed 1729. The table separates geometry and the RMSD endpoint from
the independently measured physical tolerance.

| Method | 1VII recoveries / 8 | Trp-Cage recoveries / 6 | Force within tolerance / 14 | Both / 14 | At least one D-like Cα / 14 |
|---|---:|---:|---:|---:|---:|
| Raw PDBFixer | 0 | 0 | 0 | 0 | 10 |
| TMol | 2 | 0 | 0 | 0 | 2 |
| L-BFGS, 1000 | 1 | 0 | 12 | 1 | 11 |
| TMol then L-BFGS, 1000 | 2 | 1 | 14 | 3 | 9 |
| FIRE | 2 | 0 | 2 | 0 | 11 |
| Adaptive gradient descent | 2 | 0 | 0 | 0 | 10 |

All 14 TMol scores decreased, yet only one endpoint met the requested
score gradient threshold. TMol introduced zero L-to-D changes relative to
the initial proposals. Ten already contained at least one D-like Cα.
L-BFGS after TMol sometimes lost the improved stereochemistry. For example,
both ten-group 1VII structures passed the geometry screen immediately after
TMol but remained over 6 Å from the reference. The subsequent physical
minimizations left two and three D-like centers respectively. The first
five endpoints from the original two-group 1VII pilot reproduced their
exact coordinate hashes.

Keep this comparison experimental. No method recovered a gap longer
than two groups. The next comparison should start from better proposals
such as the measured PATCHR and ProMod3 candidates, freeze those inputs
across methods and compare against the existing restrained PATCHR route.
Report the geometry before relaxation and after removing any temporary
restraints. Keep rejected inputs and unfavorable endpoints in the record.
The present results do not qualify an automatic correction or a public
TMol engine.

For [#689](https://git.uibcdf.org/MolI/molsysmt/issues/689), retain the
unrefined coordinates, source-to-candidate maps, identities and digests
before comparing the unchanged control, L-BFGS and experimental FIRE.
A metrics-only receipt cannot reconstruct the starting geometry. Apply
the [paired heavy-atom screens](#steric-radius-sensitivity) to every
endpoint. Separate ordinary pairs, modified interactions and independently
observed hydrogen bonds. Compare flanks, junction geometry, chirality,
held-out RMSD and final unrestrained forces on matching atoms. Keep
engine, version and stopping criteria with the results so a historical
FIRE run cannot be mistaken for a run of the current implementation.

### Paired loop minimization

On 14 December 2026 the [capture and replay harness](../benchmarks/paired_loop_minimization.py)
at `9412a2ec9` compared the public L-BFGS and experimental FIRE methods
on the same initial coordinates. These are the MolSysMT optimizers. The
earlier experiment above used an openmmtools FIRE integrator.

**Sampling.** We hid groups at zero-based start/length 8/2, 10/4 and
7/7 of 1VII, and 7/7 of 1L2Y, always on chain 0 and structure 0.
The [capture command](../benchmarks/loop_recovery.py) checks the BCIF
digest before removing a segment. The engines receive the observed system
and the missing sequence. The reference coordinates enter the RMSD check
only. A single attempt used ProMod3 3.7.1 with OpenStructure 2.12.0 and
seed 0 (deterministic, 50 s limit), or PATCHR 1.0.0 at `6c161b155` with
seeds 711 and 1729 (150 s limit). Both ran in their own Python 3.12.16
profile with MolSysMT from the same checkout. One RTX 2080 Ti ran PATCHR
inference. Its existing OpenMM CPU rescue remained enabled. A failed
preflight lacked the UNK dictionary entry and the launcher had no Python
on PATH. We staged UNK from the verified archive and used the absolute
interpreter path before running all twelve cases.

**Reproduction.** Each receipt has the source and harness hashes, requested
gap, software, seed, budget, attempts and every distinct candidate,
including those that failed geometry. Use the
[shared data verification](shared_development_data.md#verifying-and-using-a-dataset)
with `dataset=benchmarks/loop-paired-689-20261214`. The comparison only needs
the verified JSON files, the bundled references and the CPU development
profile with OpenMM and Recorda.

```bash
out=$(mktemp -d "${TMPDIR:-/tmp}/msm-689.XXXXXXXX")
OPENMM_DEFAULT_PLATFORM=CPU OPENMM_CPU_THREADS=1 OMP_NUM_THREADS=1 \
OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=-1 \
python -m benchmarks.paired_loop_minimization "$data_root/$dataset" "$out/results"
python devtools/scripts/paired_loop_table.py "$out/results" > "$out/endpoints.csv"
```

The [table exporter](../devtools/scripts/paired_loop_table.py) reads existing
results independently of either generator. It requires a complete panel.
Inspect `summary.json` for attempts without candidates.

The original capture options for a single gap are shown below. Use the
corresponding Python 3.12 environment and [private Boltz cache](shared_development_data.md#verifying-and-using-a-dataset).
The shared inputs allow replay without regenerating any prediction.

```bash
PYTHONPATH="$PWD" "$promod_python" benchmarks/loop_recovery.py --source 1vii --length 2 \
    --engine ProMod3 --seed 0 --max-attempts 1 --max-seconds 50 --include-candidates > "$out/1vii-2-ProMod3-0.json"
PYTHONPATH="$PWD" "$patchr_python" benchmarks/loop_recovery.py --source 1vii --length 2 \
    --engine PATCHR --seed 711 --max-attempts 1 --max-seconds 150 --refinement OpenMM --include-candidates > "$out/1vii-2-PATCHR-711.json"
```

**Endpoints.** The Python 3.14.10 replay inserts each graft, preserves
occupancy and B factors, and projects seeded H coordinates (711) onto
the original graph. Each comparison uses one verified AMBER14 System
with no cutoff or constraints. Only atoms in the inserted groups move.
The two methods start independently. Each has a budget of 1,000
iterations or attempted steps. A separate OpenMM 8.6.1 Reference context
measures the unrestrained energy and RMS force over the mobile Cartesian
components. The stopping threshold is 10 kJ/(mol·nm). The starting
geometry of a rescued candidate includes its optimized heavy atoms and
freshly placed hydrogens. Its initial force here therefore differs in
meaning from the force at the end of the restrained calculation.

We kept the existing recovery criterion, a passing geometry screen and
at most 0.2 nm backbone RMSD after fitting the two observed groups on
each flank. The fit uses N, CA, C and O only. The
[paired steric counts](#steric-radius-sensitivity) use 0.40 Å against all
heavy atoms, with graph exclusions through three bonds or the mapped
OpenMM inventory. Explicit-H Baker–Hubbard checks use the supplied graph
with `assume_complete_connectivity=True`. These counts and force convergence
are separate diagnostics. Atom maps, full-precision coordinate arrays
and endpoint evidence are retained per candidate. To inspect a captured
minimization, use `ref = candidate["endpoints"]["FIRE"]["operations"]["minimize"]`
from the corresponding case JSON and call
`recorda.inspect_operation(output / "recorda" / ref["journal"], ref["operation_id"])`.
Generation is recorded in the input receipt. The generator itself does
not expose a Recorda return option.

**Results.** The [57 measurements](../devtools/data/paired_loop_minimization_20261214.csv)
comprise three evaluations per proposal. The twelve raw proposals are the
primary comparison. Seven additional proposals descend from rejected PATCHR
inputs. The [receipt checks](../devtools/tests/test_paired_loop_minimization.py)
keep those parents explicit and verify the same starting digest for both
optimizers. We reopened 380 Recorda operations. Every fixed atom retained
its original coordinates exactly.

| Raw proposals | Geometry passed | Force passed | Recovered | Median RMSD (nm) | Median RMS force (kJ/(mol·nm)) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Initial | 4/12 | 0/12 | 4/12 | 0.09917 | 142601.50 |
| L-BFGS | 11/12 | 12/12 | 11/12 | 0.08552 | 5.24 |
| FIRE | 11/12 | 12/12 | 10/12 | 0.07455 | 9.91 |

L-BFGS ended at lower energy in all twelve comparisons. Each optimizer
was closer to the held-out backbone in six cases. ProMod3 recovered
three of four gaps initially and all four with either optimizer. PATCHR
recovered one of eight raw proposals initially, seven with L-BFGS and
six with FIRE. The two seeds per gap for PATCHR and the use of just two
proteins limit comparisons between generators.

In the seven-group 1VII gap at seed 1729 both optimizers removed the
clashes and retained L chirality. The first junction still failed the
30° trans tolerance, with ω of −146.99° for L-BFGS and −137.74° for
FIRE. At seed 711 FIRE passed geometry but missed the RMSD threshold
at 0.20912 nm. All seven restrained PATCHR products passed recovery
before and after each unrestrained mobile minimization. At seed 1729
the resulting RMSDs for that gap were 0.16439 and 0.16492 nm.

Ordinary overlap counts with elemental and ProtOr radii were 119 and
144 initially, 4 and 13 after L-BFGS, and 6 and 14 after FIRE. All four
elemental hits after L-BFGS coincided with hydrogen bonds. The counts
with three-bond exclusions matched the ordinary mapped pairs at all
57 endpoints. Keep the radius convention and the hydrogen-bond evidence
with each finding.

**Historical stopping criterion.** The two-group 1VII PATCHR case at
seed 711 reproduced the earlier raw screen. We repeated the restrained
step twice per setting with one initial geometry, 26 mobile atoms,
570 fixed atoms and a 350-iteration cap. Using a global OpenMM tolerance
of 10 reproduced the historical 0.046301 nm at iteration 71 with a mobile
RMS force of 26.197 kJ/(mol·nm). The present mobile tolerance of 10 gives
an engine tolerance of `10 × sqrt(26/596)`. Both repeats stopped at
iteration 104 with a mobile RMS force of 5.286 kJ/(mol·nm) and the exact
captured endpoint at 0.043330 nm. This change in stopping criterion
suffices to explain the difference for this case.

**Next test.** Keep L-BFGS as the default and FIRE experimental. Using
the existing restrained rescue for rejected PATCHR proposals before
unrestrained L-BFGS, and L-BFGS directly for the other proposals, would
recover all twelve in this panel. This is a retrospective observation.
Test that rule prospectively on other proteins, longer gaps and several
seeds, retaining all failures, before considering any policy change.

### 2. Continue the loop recovery comparison

Use the recorded Python 3.12 profiles for ProMod3 and the pinned PATCHR
revision. Install each optional engine in the same Conda environment as
MolSysMT. Reuse the same held-out gaps, seeds and search budgets when
comparing engines. Keep the one-sample, 150-second PATCHR diagnostics as
separate observations. Both 1ATP modifications passed through the parser
and the accepted 1ATP graft preserved all retained atoms. On 7 December,
the two-residue 1VII case with seed 711 reproduced a raw graft with
one clash and a `0.07952 nm` flank C–N distance. OpenMM hydrogen placement
with the inherited GPU default failed the exact atom-lineage check.
With OpenMM CPU, the same raw graft passed refinement. The three C–N
distances were `0.13380`, `0.13317`, and `0.13648 nm`. All checked angles,
peptide torsions and L Cα centers passed. The graft had zero retained or
internal clashes, preserved all 570 retained coordinates exactly and
reached `0.04630 nm` flank-aligned backbone RMSD.

Commit `e5434f2c6` pins OpenMM CPU inside the refinement subprocess while
PATCHR uses CUDA. The exact revision reproduced the raw and refined geometry
with CUDA selected in the parent environment on the RTX 2080 Ti. The single
attempt finished in `68.60 s` under the `150 s` limit. The directed loop
and hydrogen-lineage suite passed 37 tests. The JSON receipt in the local
Ixtlilton run directory has SHA-256
`cd71eea351d6a46341e1c86925aaf497336a4a1cf7779663e05e12c1f9093c6a`.
[Loop recovery harness](../benchmarks/loop_recovery.py) ·
[Modelled loop follow-up #689](https://git.uibcdf.org/MolI/molsysmt/issues/689)

On `2f220165f`, another two held-out 1VII gaps used the same seed 711 and
one PATCHR attempt per gap under the 150 s limit. PATCHR 1.0.0 ran with
Python 3.12.16 on the RTX 2080 Ti and OpenMM 8.6.1 CPU refinement.

| Gap length | Raw environment clashes | Refined backbone RMSD (nm) | Retained atoms | Total time (s) |
|---:|---:|---:|---:|---:|
| 4 | 3 | 0.07898 | 538 | 79.20 |
| 7 | 1 | 0.16673 | 490 | 75.34 |

Both refined models passed the local geometry checks with zero clashes and
preserved the retained coordinates exactly. The one-attempt PDBFixer controls
on the same gaps were rejected by the geometry gate. They took 3.42 s and
4.83 s. These measurements cover one protein and one seed. Extend the comparison
to other proteins and several seeds to measure recovery rate and cost.
[Length-four and length-seven receipts](https://git.uibcdf.org/MolI/molsysmt/issues/689#issuecomment-13975)

The comparison script now accepts an explicit seed and adds Trp-Cage
(`1l2y`) from the bundled experimental structures. For seven-residue
gaps in `1atp` and `1l2y`, deterministic ProMod3 accepted its only
candidate in each case. The withheld backbone RMSDs were 0.06709 nm
and 0.05813 nm. PDBFixer generated candidates for both gaps with seeds
711 and 1729. All four failed the geometry screen. These CPU runs used a
50 s limit and one attempt.

PATCHR at `a70438cda` accepted both seeds on the same two seven-residue gaps
with one attempt and a 150 s limit on the RTX 2080 Ti. OpenMM CPU refinement
was available and was needed by the accepted Trp-Cage candidate at seed
1729. All four accepted candidates had zero clashes and preserved the
retained atom coordinates exactly.

| Structure | Seed | Flank-aligned backbone RMSD (nm) | Retained atoms | Total time (s) |
|---|---:|---:|---:|---:|
| Trp-Cage (`1l2y`) | 711 | 0.06393 | 220 | 71.52 |
| Trp-Cage (`1l2y`) | 1729 | 0.06687 | 220 | 72.18 |
| `1atp` | 711 | 0.03626 | 3,011 | 89.61 |
| `1atp` | 1729 | 0.04018 | 3,011 | 84.49 |

Before inference, the 1ATP worker required the SEP and TPO chemical
components for observed modified residues. Both entries came from the
verified provider archive. The successful runs used Python 3.12.16,
PATCHR 1.0.0 and OpenMM 8.6.1. The CPU and GPU time limits differ, and the
measured recovery here applies to these two gaps.
[#689](https://git.uibcdf.org/MolI/molsysmt/issues/689)

The six-residue natural gap at deposited positions 96–101 in 1CEN also
passed on working revision `e6d55d1d0`. ProMod3 3.7.1 screened 12 candidates
in 9.36 s and accepted candidate index 2. The accepted geometry had zero
internal or environment clashes and terminal C–N distances of 0.13130
and 0.12719 nm. The inserted system preserved all 3,048 observed atom
coordinates exactly, including both BGC groups and 221 waters. The
default insertion policy discarded occupancy and B factors from the
result because the inserted atoms lacked those attributes. This naturally
unresolved gap has no experimental loop coordinates for a recovery RMSD.

### 3. Complete Jupyter receiving when the paired archives are available

The exact Linux wheel pair passed four atom-map cases, the continuous
Jupyter scenario and 30 consecutive recoveries in one kernel. The remaining
acceptance uses the final coordinated Conda pair. Use the receipt for those
archives, verify the imports and widget runtime inside the actual kernel,
and repeat both Jupyter scenarios. Keep the selected archive hashes and
kernel receipts with the result. The experimental Build add-on expansion
retains its source-review checkpoint on #699 and #701. The Linux/Python
3.14.10 suite on their stacked `03f13bb8d` revision recorded 35,641 passes,
97 skips and 14 failures across 35,752 distinct cases. A serial retry
covered every case interrupted by OpenMM reaching the task limit. All 14
remaining failures reproduced on published `main` `d4095cd32`: six PyTraj
requirements, four OpenFF requirements, and four stale documentation anchors.
Strict Sphinx HTML passed. The documentation corrections and optional-runtime
test guards each passed directed checks in the working source. On public
`main` `2f220165f`, the refreshed #699 `58076c182` passed 92 targeted
tests and stacked #701 `148137968` passed 185 with 10 skips for the
unavailable optional dependencies. All four documentation failures passed
in the refreshed stack. Keep the stack order #699 then #701 for integration.
[Receiver issue #694](https://git.uibcdf.org/MolI/molsysmt/issues/694) ·
[Receiver PR #696](https://git.uibcdf.org/MolI/molsysmt/pulls/696) ·
[Build add-on scope #695](https://git.uibcdf.org/MolI/molsysmt/issues/695) ·
[Stacked source receipt](https://git.uibcdf.org/MolI/molsysmt/pulls/701#issuecomment-13948) ·
[Refreshed #699 receipt](https://git.uibcdf.org/MolI/molsysmt/pulls/699#issuecomment-13964) ·
[Refreshed #701 receipt](https://git.uibcdf.org/MolI/molsysmt/pulls/701#issuecomment-13962)

## Source tag validation decision on 3 December

Diego approved a one-release exception for the `0.24.0` source tag during
the Forgejo CI interruption. The tag requires a passing full suite on the
exact candidate on Linux x86-64 with Python 3.14. Preserve the pytest result,
the scientific evidence certificate and the results of the applicable local
release checks. Keep the candidate SHA and the execution receipts with the
integration record.

The Linux Python 3.11–3.13, macOS and Windows lanes are deferred for this tag.
Publish only the Forgejo source tag. Report Linux x86-64 with Python 3.14
as the tested scope. Conda build and publication are outside this checkpoint. The exception is limited to this source tag. Review the
platform gaps when hosted validation resumes or before the next release
decision. [Integration record](https://git.uibcdf.org/MolI/molsysmt/pulls/716) ·
[Forgejo validation recovery](https://git.uibcdf.org/MolI/MolI-git/issues/9)

The source-tag run selects the OpenBLAS profile used for the committed
peptide lesson scene and forces OpenMM to use CPU. The exploratory MKL
profile produced a different peptide conformation while meeting the lesson's
backbone-torsion and bond-length checks. A proposed deterministic tie rule
reconciled that scene but caused the native Val-to-Pro mutation control to
leave three heavy atoms unbuilt. The release candidate retains the original
builder. Keep cross-BLAS peptide reproducibility open for a later correction
that passes both controls. [Course scene test](../tests/documentation/test_peptide_synthesis_course.py) ·
[Mutation controls](../tests/build/mutate/test_mutate_engine_MolSysMT.py)

## Implementation on 2 December

The public AMBER reader now requires the complete particle inventory in
source order (#710). XTC and MDTraj HDF5 count structures with bounded
reads when reader length fails (#709). PDB + XTC composition retains atom
identity, coordinates, times, boxes and step order (#707). PDBFixer sequence
exports and the open MDTraj HDF5-to-OpenMM topology route apply the source
atom selection (#712, #713). The executable conversion profile now covers
226 of 590 declared edges at the source tag. Six newly exercised edges have
both direct and public entry-point checks. [Regression fixtures](../tests/conversion_truth)

The combined Linux/Python 3.14.10 run with pytest-receptor passed 562 cases.
One optional PyTraj case skipped because that package was absent. The
selection included the native chain, AMBER, XTC, MDTraj HDF5, PDBFixer,
legacy H5MSM units, named columns, composite conversion and SASA tests.
The 97 adapter conformance checks and the soft-dependency audit also passed.

Forgejo issues #707, #709, #710, #712 and #713 are closed with their
fixing commits and public regression tests. Parameter-preserving AMBER model
extraction remains on [#711](https://git.uibcdf.org/MolI/molsysmt/issues/711).

Selected writes reject dangling atom-to-chain references before changing the
table. Group queries diagnose previously stored dangling references. A
native-to-H5MSM control preserves a group spanning two user chains, unknown
atom membership and a covalent bond across chains.
[Chain controls](../tests/build/test_get_peptide_bond_candidates.py)

The 1U19 cookbook example wrote the selected ensemble from the development
checkout and verified it in a separate process. The source PDB and XTC have
the same SHA-256 digests in the checkout and the published 0.23.0 installation.
The writer records both digests. The paired check compares atom and group IDs,
source atom positions, XTC steps and times exactly, and every coordinate and
box vector to 0.000001 nm. Two source-generated samples passed the paired
check. Offsetting one coordinate in opposite directions by 0.00000075 nm
kept each sample within tolerance of the reference and made their direct
comparison fail. The two clean Conda installations also passed against
the reference and each other. [Executable recipe](../devtools/scripts/verify_pdb_xtc_roundtrip.py) ·
[Positive and negative controls](../tests/conversion_truth/test_pdb_xtc_composition.py)

The development writer also emitted matching 0.5 and 1.0 files with atom
IDs `010`, `011`, `012`, bonds 0–1 in state 0 and 1–2 in state 1, and
structure-to-state order `[1, 0]`. The current reader recovered the IDs, both
bond lists, the state map and every coordinate from each file. Installed
0.23.0 recovered the same fields from 0.5 and raised `FormatError` on 1.0.
Adding a named structure column made the 0.5 export fail before creating a
new file or modifying an existing destination. The maintainer chose H5MSM
1.0 as the ordinary write default for MolSysMT 0.24.0 and explicit
0.5 export for exchanges within the older reader's supported layer revisions.
[Reader results and installed file digests](../devtools/data/h5msm_upgrade_024_20261202.json)

The SASA registry now includes the unequal carbon/oxygen cap construction
in both atom orders at 960 sphere points. The generated matrix incorporates
the pending #704 entries and the new reference. For Collantes ECI and ISA,
a labeled comparison with a later published study matched 17/20 and 18/20
entries, respectively. ASN and GLN exchange values in both columns.
The later ECI studies also disagree about LEU. The original 1995 table,
dimensions and aggregation are still open. [SASA evidence](../tests/scientific_truth/physchem/test_sasa.py) ·
[ECI comparison](pending_bugs/collantes_eci_charge_semantics.md#comparison-with-published-application-tables--2026-12-02) ·
[ISA comparison](pending_bugs/physchem_surface_area_unit_contract.md) ·
[Collantes and Dunn](https://pubmed.ncbi.nlm.nih.gov/7629809/)

All 118 scientific cases from 75 registered nodes passed on clean
Linux/Python 3.14.10 source at `4383460a1`, `6ed2cbec9` and `0771b0d7c`, with
zero skips on each revision. The independent peptide construction reference
used AmberTools 24.8 LEaP. [Initial certificate](../devtools/data/scientific_execution_024_20261202.json) ·
[Torsion-edit certificate](../devtools/data/scientific_execution_024_6ed2cbec9.json) ·
[Certificate for the two-build source](../devtools/data/scientific_execution_024_0771b0d7c.json)

Explicit triplets and quartets now share coordinate-block execution and a
numerical output budget. Tests compare eager and forced execution on MolSys
and H5MSM with analytic angles, signed torsions, periodic images, repeated
structures and undefined values. With eight structures per block, increasing
the trajectory from 64 to 512 structures kept projected coordinates at 9,216
bytes per triplet block and 12,288 per quartet block. The 16-column result
grew from 8,192 to 65,536 bytes. Fresh process peaks ranged from 174 to 175
MiB, including Python and imports. [Measurements](../devtools/data/angular_geometry_memory_20261202.json)

The previously delivered 4W52 and 4W59 preparations have a receiving record
in PharmacophoreMT. The two occurrence IDs resolve to separate prepared
files with 2,634 atoms apiece, 35 mapped site atoms and structure/state
indices 0/0. All 1,287 and 1,295 retained input coordinates, respectively,
matched their observed sources. The maps identify added atoms. The physical
accessibility of each site remains unresolved.
[MolSysMT #702](https://git.uibcdf.org/MolI/molsysmt/issues/702) ·
[PharmacophoreMT #194](https://git.uibcdf.org/MolI/pharmacophoremt/issues/194)

The experimental ProMod3 and PATCHR providers from review commit
`ffb175d13` are integrated alongside PDBFixer. The active interpreter owns
each optional provider. On Python 3.14.10 the focused Build suite passed
153 cases, including missing-provider refusal, time budgets, atom maps,
handedness, native mutations and template transfer. The shared environment
has PDBFixer and lacks both optional engines. The Python 3.12 profiles and
the measured dependency versions are recorded with
[MolI #84](https://git.uibcdf.org/MolI/MolI/issues/84).

The maintainer retired NGLView during 0.24 development. This removes the
backend, widget form and converters, selection translation and third-party
helpers. Use `msm.view(molsys)` to open MolSysViewer. The bundled peptide
and trajectory files remain available in `msm.systems["trialanine"]` and
`msm.systems["rhodopsin"]`. The 1U19 PDB and XTC retained their reference
SHA-256 hashes. The source and previously installed Conda package produced
the same 348-atom selection in structure order `[2, 0, 2]`.
[Viewer support](../docs/content/user/foundations/support/viewers.md)

### Frozen loop recovery controls

Use structure 0 of bundled 1VII (villin headpiece) and 1ATP (protein
kinase A). Treat each chain-0 protein as a held-out family. Freeze source
chain positions 8–9, 10–13, 7–13 and 12–21, inclusive and zero-based, for
gap lengths 2, 4, 7 and 10 in each protein. These overlapping gaps are
paired measurements within the same protein. Report counts by family and
length. Earlier Trp-Cage experiments are development controls. They do not
enter these recovery denominators. Database membership and training overlap
are unknown. Do not use this set to tune acceptance or rank candidates.

Remove each span before generation, retain observed environmental atoms,
and pass only the sequence, flanks and observed system to the engine. For
each provider use at most four attempts and 40 seconds per gap. Use seed
711 for stochastic providers and the deterministic default for ProMod3.
Select the first candidate passing the public geometry screen, including
both peptide junctions, handedness and the 0.18 nm heavy-atom clash cutoff.
Report all eight outcomes, including timeouts and zero candidates.
For an accepted candidate, check every retained coordinate and report RMSD of
N, CA, C and O after least-squares alignment of those atoms in two observed
residues on each flank. Count recovery at RMSD ≤0.2 nm; this is a predefined
study endpoint. The naturally missing 1CEN loop has no coordinate-recovery
endpoint. Record provider version, seeds, elapsed time, peak memory and
any unavailable hardware or shared-data dependencies.

Reinserting the observed heavy atoms passed the fixed geometry screen for
all eight gaps. Every retained coordinate matched exactly, and the largest
flank-aligned backbone RMSD against the observed structure was below
10⁻¹⁵ nm. In a separate scoring control, rotating and
translating the entire system preserved zero RMSD within numerical tolerance.
Moving one Cα by 0.6 nm in the two-residue gap then gave the expected
0.6/√8 nm. These checks used the reference coordinates exclusively for
validating the screen and the scoring procedure. [Reference controls](../devtools/tests/test_loop_recovery_controls.py)

PDBFixer 1.12.0 produced zero admissible candidates across all eight gaps
under the fixed geometry screen and attempt and time limits. The 1ATP gaps
of four, seven and ten residues reached the 40-second budget. The other five
cases reached the four-attempt limit. The final five cases ran at `0771b0d7c`
on one logical CPU with OpenMM CPU. ProMod3 3.7.1 recovered six of eight
gaps at the 0.2 nm endpoint. The first admissible candidate for each of
those six gaps preserved every observed coordinate exactly, with backbone
RMSDs from 0.02737 to 0.16265 nm. ProMod3 recovered all four gaps in 1ATP and
the two- and seven-residue gaps in 1VII. The ProMod3 profile used Python
3.12.16 and OpenStructure 2.12.0. Forty-two tests covering the recovery
controls and the public loop API passed with pytest-receptor.

PATCHR ran all eight cases at `37c92ff17` on one RTX 2080 Ti with one
logical CPU. The four 1VII runs reached the 40-second budget before the
worker returned a shortlist. The four 1ATP runs failed during template
preparation. The observed residues TPO and SEP at one-based sequence
positions 183 and 324 differed from the canonical THR and SER labels
expected by the worker. These four runs remain incomplete at template
staging. Twenty of 24 combinations therefore reached a
recovery outcome. A previous measured PATCHR development case completed
in 100.87 seconds. Both elapsed times include provider startup.
[Earlier PATCHR control](../devtools/data/loop_clean_conda_review_20261201.json)

An isolated Boltz-2 parser probe kept TPO and SEP in both the target and
the template for the two-residue 1ATP case. It used explicit CCD
modification positions and the matching assets from `mols.tar`. This
verified input parsing. The MolSysMT adapter still needs to transfer and
validate the explicit modified residue identities through inference.
[Forgejo #689](https://git.uibcdf.org/MolI/molsysmt/issues/689) ·
[Harness](../benchmarks/loop_recovery.py) ·
[Measured outcomes and runtime profiles](../devtools/data/loop_recovery_024_20261202.json)

Run the eight PATCHR cases in separate processes in the same Python 3.12
Conda profile as MolSysMT. Set `CUDA_VISIBLE_DEVICES` to the admitted GPU
and `BOLTZ_CACHE` to the prepopulated Boltz-2 cache. From the recorded
checkout, use the same command for each pairing of `1vii` and `1atp` with
lengths 2, 4, 7 and 10.

```bash
env PYTHONPATH="$PWD" "$patchr_python" benchmarks/loop_recovery.py --engine PATCHR --source "$source" --length "$length" \
    > "$receipt/$source-$length.json" 2> "$receipt/$source-$length.log"
```

Record the checkout and native extension hash alongside the results. The
JSON retains the provider runtime and checkpoint and input hashes when the
search returns them. It also preserves attempt diagnostics and the junction,
handedness and clash checks for each evaluated candidate. Include a returned
time-budget outcome in the denominator and retain infrastructure failures
as incomplete runs. Identify successful cases through the same 0.2 nm
endpoint and observed-coordinate check used for the first two engines.

### Upgrade and edit controls

The signature checkpoint against 0.23.0 reported 37 unwaived differences.
Of these, 27 added optional keyword-only arguments, including H5MSM format
and layer options, file output destinations and GRO input naming. Three
added an optional positional `skip_digestion=False` argument to MDAnalysis
Universe copy, secondary structure and the subsequently retired NGLView HTML
export. H5MSM writing has a separate on-disk compatibility decision below.

Two obsolete adapter implementation files had exposed a function named
`extract` inside `copy.py`. Both forms now register separate copy and
extraction adapters. Use the supported `msm.copy` and `msm.extract`
entry points. Five OpenMM adapter signatures had inserted a structure
selector in the published positional slot for `skip_digestion`. The PDBFile
trajectory conversion and the atom/system coordinate setters for Context
and State now take the new selector by keyword. Executing the 0.23.0 calls
recovers all 38 requested PDB models, the intended live Context coordinates,
or the immutable State diagnostic, respectively.
[PDBFile controls](../tests/form/openmm_PDBFile/test_to_mdtraj_Trajectory.py) ·
[Context controls](../tests/form/openmm_Context/test_position_assignment.py) ·
[State controls](../tests/form/openmm_State/test_immutable_positions.py)

At `a696eae94` the five restored calls preserve their published positional
arguments. Against 0.23.0 the remaining 32 unwaived signature differences
are the additive options and two adapter renames described above. The
guard now counts its separate waiver summary as information.

The edit controls exercise two chemical states with distinct bond lists,
an evaluated-empty interaction structure repeated during extraction, and
H5MSM reload. Subsetting a partially observed serine preserves measured
occupancies, B factors, missing values, atom IDs and per-atom force-field
types. Heavy-atom expansion preserves the mapped coordinates and IDs,
records loss of the two dense observation fields and force-field table,
and rejects each under strict attribute policy. The XYZ projection
also reports discarded labels and trajectory metadata.
[Native edits](../tests/native/test_chemical_domain_separation.py) ·
[Repair and loss controls](../tests/build/add_missing_heavy_atoms/test_domain_preservation.py)

An internal valine missing CG2 exposed a defect in native mutation to
isoleucine. The incomplete inventory requested historical CD while the
construction layout supplied CD1. With CD1 as the missing distal carbon,
the repaired peptide has the eight ILE heavy atoms and seven internal
bonds. Both stereocenters agree in handedness with ILE E 46 in the bundled
1ATP coordinates. Retained backbone and neighboring atoms kept their string
IDs and exact coordinates. An input with an observed CD still selects the
historical layout. [Mutation control](../tests/build/mutate/test_mutate_engine_MolSysMT.py)

The combined Python 3.14.10 edit, mutation, conversion, OpenMM and
developer-tool run passed 496 cases with 57 warnings, including the
expected dense attribute losses. The five Forgejo issue regressions passed
27 cases, covering both the original 1U19 structure order and a repeated,
nonconsecutive order. The selected doctests and documentation examples
passed 15 cases. [Upgrade and edit changes](https://git.uibcdf.org/MolI/molsysmt/commit/a696eae94) ·
[Isoleucine change](https://git.uibcdf.org/MolI/molsysmt/commit/1be704028)

The installed-build checker compared the 0.23.0 package initializer, version
stamp, conversion module and loaded Rust extension byte for byte with the
published Conda archive. Two cached copies had the producer's SHA-256.
These copies establish the published baseline. At the development build
checkpoint run the verifier separately for each new archive and runtime,
then compare both archives for differing files and packaging metadata.
[Conda verifier](../devtools/scripts/verify_molsysmt_conda_build.py)

For each untagged development checkout, the release recipe derives its
package version from the last Git tag. The Python build stamp includes
the commit distance and revision. A local conda-build metadata preflight
returned `0.23.0` from the release recipe at clean revision `a176729c1`
and `0.23.0+1104.ga176729c1` with the development override.
For the two development archives use a temporary `--clobber-file` that
sets only `package.version` to the clean checkout's complete versioningit
value. This preserves the recipe's runtime requirements. Place the file
outside each checkout and use the existing ABI3 variant and
`--no-anaconda-upload`. The installed verifier checks the resulting
package and imported versions.

Ixtlilton compiled two Linux ABI3 Conda archives from independent
checkouts of `0771b0d7c`. Both archives installed as
`0.23.0+1112.g0771b0d7c` on Python 3.14.10 and had matching host, build and
installed dependency plans. The installed core profiles passed H5MSM 1.0
reopening and the missing MDTraj diagnostic. Both profiles with MDTraj
passed 1U19 against the reference and each other. The broader installed
runtime gate failed in all four profiles because the resolved
MolSysViewer 0.24.0 host lacks the closed-view lifecycle required by the
registered tools.

The two archives have different SHA-256 digests. Eight members differ in
contents, including the Rust extension, and another 3,619 differ in
archive-member metadata. The Rust extension includes the corresponding
Conda build paths and differs in `.text`, `.rodata` and `.rela.dyn`.
Byte-for-byte reproducibility remains open.
[Conda and 1U19 results](../devtools/data/conda_reproducibility_024_20261202.json) ·
[Site turn record](https://git.uibcdf.org/MolI/MolI-Infraestructura/issues/1)

The default pytest selection against verified package A reached a result
for all 33,076 collected cases across fresh processes. The recorded
outcomes were 29,628 passes, 182 skips, 2,456 failures and 810 execution
errors. The resolved Viewer host also produced 32 distinct collection
errors. The add-on suite accounted for 3,250 failing or errored cases.
The 118 registered scientific cases passed in the installed environment.

Two processes aborted during OpenMM context creation. The affected
nonbonded-energy module passed all 36 cases in a fresh process under the
same limits. An independent NGLView 4.0.1 probe retained 12 remote-call
threads after creating and closing six widgets. The terminal continuation
reported all remaining cases and peaked at 123 tasks. The cause of both
OpenMM aborts remains open.

The other 16 failing cases had targeted follow-up. The docking case passed
with the verified Rust extension on its explicit source subprocess route.
Ten prepared-system checkpoint cases passed with the test helpers available
to their otherwise isolated readers. The five cases covering stale form
references passed in the 97-case run at the documentation correction.
The original outcomes remain in the receipt.
[Full-suite results](../devtools/data/conda_reproducibility_024_20261202.json)

```bash
python3.14 devtools/scripts/verify_molsysmt_conda_build.py verify "$first_archive" --python "$first_prefix/bin/python"
python3.14 devtools/scripts/verify_molsysmt_conda_build.py verify "$second_archive" --python "$second_prefix/bin/python"
python3.14 devtools/scripts/verify_molsysmt_conda_build.py compare "$first_archive" "$second_archive"
```

In a separate working directory, use the same absolute path to the 1U19
script and distinct output directories for the two installations with MDTraj.
Keep both output directories alongside the archive verification records.

```bash
"$first_prefix/bin/python" -I "$replay_script" write first-1u19
"$second_prefix/bin/python" -I "$replay_script" write second-1u19
"$second_prefix/bin/python" -I "$replay_script" compare first-1u19 second-1u19
```

## Validation on 3 December

The footer test now releases Sphinx's global registrations before the next
build. The bond-editing tutorial test verifies the real ChemicalStates page
and detects a broken link to the retired tutorial. The retained Toolbox
draft renders with standard card markup. The peptide course scene was
regenerated from its executable lesson cells with MolSysViewer
`5164f13bb503625dbe65f3b657ab5260feadcb65`, the documentation and CI pin.
Its 109 atoms and coordinates agree with the lesson in both tested unit
policies. All 903 documentation and public API documentation checks passed
in one Python 3.14.10 invocation with pytest-receptor. Sphinx 9.2.0 rebuilt
all HTML pages from the tested source in a scratch tree with
`-j 1 -a -W --keep-going` and exited successfully. Notebook schema
validation covered 483 stored sources.
[Course scene test](../tests/documentation/test_peptide_synthesis_course.py)

Both previously built MolSysMT Conda archives also passed the installed
public-runtime check in their core and MDTraj environments when the same
MolSysViewer revision was supplied as a temporary wheel installation on
the Python import path. The test ran outside the source tree and loaded
MolSysMT and its Rust extension from each original Conda prefix. This
isolates the earlier Viewer compatibility failure to the resolved
provider pairing. The next installed qualification requires a recorded
compatible Viewer artifact and two new MolSysMT archives, as tested below.
[Public-runtime verifier](../devtools/scripts/validate_installed_molsysmt.py)

The archived pair differed only in modification times for 3,619 tar
members with identical payloads. The Conda index differed only in its build
timestamp. The variant inputs decoded to equal JSON with different key order.
Pip's direct URL recorded a different local source path in each build. The
archive comparison now reports payload changes and counts differences in tar
headers. At the next build, control timestamps and logical build paths
independently, then compare the Rust extension and the complete archives.
[Conda archive verifier](../devtools/scripts/verify_molsysmt_conda_build.py)

### Inputs for the next development build

The Conda release plan and both staging workflow defaults select
`0.24.0`. Citation preparation and validation passed in a scratch copy.
Apply the citation update with the release date when preparing the tag.

The local trial pins MolSysViewer `0.24.0+385.g5164f13b` to wheel SHA-256
`de449fbbf126152533ae5e5a88de0673855bc479018a53584276e50a79b79af3`.
Its `viewer.js` and `runtime_actions.json` match the pinned Git commit byte
for byte. The local noarch recipe takes that wheel as an input and keeps the
provider's declared runtime requirements and entry points. The installed
public API smoke passed with that wheel and development package
`0771b0d7c`.

The prepared Linux ABI3 trial uses the same clean source commit, Conda
builder, package inputs, absolute build path, source epoch and Python hash
seed for both independent builds. The builds use fresh work directories
sequentially under the same absolute path. Metadata rendering verified that
the trial version overlay preserves the production recipe's runtime
requirements and ABI3 setting. The existing Conda builder writes a wall-clock
timestamp into its index. Compare the unmodified archives and the native
extension after both installations pass. Each installation must identify
the same Viewer archive and load resources matching the pinned wheel.

### Installed development trial on 3 December

Two independent Linux ABI3 builds from `cc7242edd` produced
`0.23.0+1124.gcc7242edd`. Both Python 3.14.10 profiles of each archive
passed the installed API, package identity and dependency checks. The core
profiles reopened H5MSM 1.0 and reported absent MDTraj correctly. The two
MDTraj profiles agreed with the independent 1U19 reference and each other
for 348 atoms and structure order `[2, 0, 2]`. The build and host package
plans matched. The four installations used the same pinned Viewer archive,
and the dependency archive sets matched between builds for each profile.
The runtime profiles reused the channel-corrected dependency metadata from
the previous successful solves. In particular, the corrected `xcb-util-wm`
record permits the installed `libxcb` version.

The Rust extension was byte-identical across builds. The package payload
files, variant-input JSON and pip source URL also matched. The Conda
archives have distinct SHA-256 digests. Their two differing file contents
are the Conda index's build timestamp and the source-directory timestamp in
a rendered recipe comment. Another 3,553 entries differ in tar modification
times. The release candidate still needs the exact-commit installed suite
and a decision on normalizing packaging timestamps.
[Archive and installed receipts](../devtools/data/conda_reproducibility_024_20261203.json) ·
[Ixtlilton release](https://git.uibcdf.org/MolI/MolI-Infraestructura/issues/1#issuecomment-13452)

### MolSysViewer 0.25.0 Linux rehearsal on 3 December

The pre-integration rehearsal of `Interactions.temporal_presence()` passed
on Linux x86-64 with Python 3.14.10. The installed wheels passed 82 MolSysViewer
tests and 23 OpenCASTp tests. Chromium 158.0.8127.88 loaded the installed
MolSysViewer runtime. The TcTIM contact gave 50% with uniform weights and 66.67%
with explicit weights. The viewer distinguished observed, evaluated-absent,
unevaluated and excluded structures and selected atoms `[0, 1, 1912]`.

| Wheel | Source commit | Wheel SHA-256 |
| --- | --- | --- |
| MolSysMT `0.23.0+1123.g3b9ecaf4a` | `3b9ecaf4a2e8d21689384ab805c6717639fa7347` | `d84e3c050cc1f313937c3d63b926cf62eac17ef736025fae068d3a2abb0d30bb` |
| MolSysViewer `0.24.0+568.g3796c9e4` | `3796c9e4704f649fa1e0ea4be3eb365e31f184e8` | `2377ead95c56b20b28cedf810ac7005174bbc346e3dff9f8f29b83fe11939d9d` |
| OpenCASTp `0.1.0+349.g169c15d` | `169c15db967fae8a329fb521c2b4198203da1df3` | `828b247b8dd0da0a9b6ab38ee0f55f978fb2282b64c7be73b5f6f9eff857f210` |

The OpenCASTp source commit has parent `ced98cb0e6fba4835dad626eacc13d8ea3334d77`.
The MolSysViewer rehearsal retains `linux-review-receipt.json` under
`build/0.25-rehearsal/qualification/`, with SHA-256
`47ef4f5015b193db6d9c59aad252cb026c81cc8b64ad8e539a3237652d7869d5`.
The three wheel hashes and the JavaScript bundle hash were independently
verified. The installed Conda matrix for the final pair remains pending. It
requires the integrated MolSysMT 0.24.0 revision and the accepted MolSysViewer
0.25.0 candidate. [MolSysMT PR #716](https://git.uibcdf.org/MolI/molsysmt/pulls/716) ·
[Exact-artifact release gate](release_gate.md#4-native-conda-artifacts)

### Source tag qualification on 4 December

Linux x86-64 with CPython 3.14.10, NumPy OpenBLAS and OpenMM CPU covered all
35,656 default cases at `bfec329934989852be31cf8d212e101b073a116b`. The initial
process aborted in OpenMM Reference context creation. The continuation ran
all 14,955 cases without completed results. Across both processes, 35,523
passed, 126 were skipped and seven failed. All 118 registered scientific
cases passed. The 29,581 cases outside `tests/molsysviewer_molsysmt/` had no
failures.

The seven add-on failures cover the missing-residue, heavy-atom repair and
minimization signatures, the periodic namespace inventory, the inherited
doctest count, and distance display after session recovery with the MolSysViewer
review wheel. The recovery control passed with the CI-pinned MolSysViewer revision
`5164f13bb503625dbe65f3b657ab5260feadcb65`. The source tag remains pending.
[Ixtlilton outcome and coverage digest](https://git.uibcdf.org/MolI/MolI-Infraestructura/issues/1#issuecomment-13573)

MolSysViewer reproduced the distance error with the review wheel from `3796c9e4`
and with its `0.25.0` source tag `8d016bbc`. The exported state retained
structure 2 as active and preserved the complete distance series.
`export_state()` serialized the distance for structure 0 (1.818515133 Å),
while `measurements.info()` reported the distance for structure 2
(1.857738286 Å). MolSysViewer verified the correction at
`fa474207bcc3fc5b227e5e1dbaa06a3f0f801c29` with the installed MolSysMT review
wheel from `3b9ecaf4a`. The MolSysMT candidate `bfec3299` also passed
`test_ensemble_interactions_and_nonconsecutive_recovery` in a targeted
Linux/Python 3.14.10 run with the corrected MolSysViewer source. The correction
is local to MolSysViewer and the CI pin remains `5164f13b`. Six other
failures remained at this checkpoint.

### Issue and pull request review on 4 December

The release candidate includes the temporal-presence implementation from
[#716](https://git.uibcdf.org/MolI/molsysmt/pulls/716). The scientific
matrix already includes the update proposed in
[#704](https://git.uibcdf.org/MolI/molsysmt/pulls/704). The add-on review
incorporates the changes from
[#698](https://git.uibcdf.org/MolI/molsysmt/pulls/698),
[#700](https://git.uibcdf.org/MolI/molsysmt/pulls/700) and
[#705](https://git.uibcdf.org/MolI/molsysmt/pulls/705), forwards the
native minimization options and checks inherited doctests against the
native examples. The H5MSM inventory also requires the named structure
column reader from [#697](https://git.uibcdf.org/MolI/molsysmt/pulls/697),
which is covered by a file round trip with reordered and repeated rows.

The add-on inventory records five deferred Build routes.
They are `add_missing_residues`, `add_missing_virtual_sites`,
`assess_peptide_junctions`,
`get_missing_residue_coordinates_from_template` and `model_missing_loop`.
Review these routes and the Jupyter installed receiver when the Studio
add-on qualification resumes.
[#695](https://git.uibcdf.org/MolI/molsysmt/issues/695) ·
[#699](https://git.uibcdf.org/MolI/molsysmt/pulls/699) ·
[#701](https://git.uibcdf.org/MolI/molsysmt/pulls/701) ·
[#696](https://git.uibcdf.org/MolI/molsysmt/pulls/696)

The mapped AMBER import and parameter inheritance reached BindingMT in
[#711](https://git.uibcdf.org/MolI/molsysmt/issues/711). Per-context
accelerator options remain a separate request in
[#715](https://git.uibcdf.org/MolI/molsysmt/issues/715). The fixed-state
receptor preparations from
[#702](https://git.uibcdf.org/MolI/molsysmt/issues/702) reached their
consumer with the observed occurrence IDs. Physical accessibility remains
an open scientific question. New loop engines remain on
[#689](https://git.uibcdf.org/MolI/molsysmt/issues/689). Collantes ECI and
surface area retain their provisional scope pending primary-source
verification. [ECI](pending_bugs/collantes_eci_charge_semantics.md) ·
[Surface area](pending_bugs/physchem_surface_area_unit_contract.md)

The source tag uses the documented MolSysViewer CI revision `5164f13b`.
The separate MolSysViewer `0.25.0` source tag has the measurement export
defect described above.

## Starting point and work order

### Torsion edits on assigned chemical states

The public calls reproduced the ElastNetMT report at `1a6251293` on
Linux with Python 3.14.10. In the
bundled 5XJH structure, put the Cys273–Cys289 disulfide in the assigned
state and remove it from the reference state. Cutting the central bond of
φ at residue 280 separates its end atoms only in the reference graph.
Increasing φ by 10° with `shift_dihedral_angles`, or specifying the same
target with `set_dihedral_angles`, stretches the assigned S–S bond from
2.0483 to 5.0187 Å with `pbc=False`. Both calls return state index 1.
[MolSysMT #714](https://git.uibcdf.org/MolI/molsysmt/issues/714) ·
[ElastNetMT #5](https://git.uibcdf.org/MolI/elastnetmt/issues/5)

In a four-atom path with an extra bond connecting its ends in the assigned
state, changing the torsion from 45° to 105° stretched that bond from
0.14142 to 0.21753 nm. Swapping the two graphs allowed a physical rotation,
but the setter returned 45°. With an open path in both states it returned
105°. All 318 existing torsion-edit tests passed with pytest-receptor on
the same checkout. [Existing torsion controls](../tests/structure/test_dihedral_edit_contract.py)

Both editors now use `chemical_state='structure'` by default when they
derive moving atoms. They resolve one graph for the selected structures
and cut each quartet's central bond independently. A cyclic axis or a
missing or mixed assignment rejects the complete batch before coordinates
are written. A state index or `'reference'` selects another graph for
the edit. Explicit `blocks` retain their shared-pool behavior.

With the disulfide assigned, both 5XJH edits rejected the 10° rotation
and preserved every coordinate and the assignment. With the open state
assigned, the shift agreed with 10° to within 10⁻¹²° and the largest change
in the 1,976 stored bond lengths was below 5 × 10⁻¹⁶ nm. Two nested rotations
matched successive calls with individually specified moving atoms within
10⁻¹² nm. The receiving test at ElastNetMT `1d4ae61` also passed against
the development source. The next qualification uses two independently built
and installed packages. [Native regressions](../tests/structure/test_dihedral_edit_contract.py) ·
[File-backed state queries](../tests/topology/test_selected_state_connectivity.py)

The Linux/Python 3.14.10 pytest-receptor selection passed 472 of 473 cases,
including calls with both editors' published positional arguments.
The sole failure was the deferred Viewer inventory's expectation for
`h5msm.read_structure_column`. It also reproduced at `e16a8e530`.
Both H5MSM 0.5 and 1.0 supplied the full-atom graph for each assigned state
while direct reads of the coordinate dataset were forbidden. The torsion
examples in the Toolbox and Common Core also ran against the edited source.

### Baseline and original work order

The published MolSysMT baseline is 0.23.0. Its Linux Conda archive was checked
against the producer SHA-256 on 2 December. The installed Python module and
Rust extension matched the archive, and the installation read the bundled
alanine dipeptide as 22 atoms, three groups and one structure. Development
was assessed at `4326f837d`. That checkout derived version
`0.23.0+1094.g4326f837d`, while the imported build stamp identified
`0.23.0+1045.gbe9aadc06`. The first clean development build should establish
a baseline that another checkout can reproduce. [0.23.0 producer record](../devtools/data/stabilization_023_staging_handoff_20261006.json)

The review at `84cc7e2ce` found 97 adapters passing structural checks.
That revision declared 620 conversion edges and planned smoke tests for 220. Among 496 direct Tier 1 edges, 42 have exhaustive
loss preflight. These counts measure three different properties. The public
registry classifies 124 stable, 184 experimental and 11 outside-contract
symbols. The scientific evidence matrix evaluates a narrower set of
observables. In four targeted pytest-receptor runs, 551 of 552 distinct
cases passed. The failure reproduces the dangling chain membership described
below. Separate public conversion probes exposed defects outside those tests.
[Review measurements, test selections and environment](../devtools/data/development_plan_024_review_20261202.json)

| Priority | Work to complete | Evidence for closing the work |
| --- | --- | --- |
| First | Fix the silently expanded AMBER selection (#710), the structure count (#709) and the peptide proposal produced by a dangling chain reference. Then repair direct topology + trajectory assembly (#707) and the two adapter failures under #29. Establish a clean build and start the published-reader comparison in parallel. | Normal and failing public calls, original atom and structure order, and an explicit compatibility decision for files written by 0.24.0. |
| Next | Qualify native edits and state-dependent results, resolve the physical-property evidence and measure the memory cost of explicit triplets. | Field-by-field comparisons, independent numerical references or a documented limit on a claim, and a measured resource budget. |
| After atom correspondence is verified | Benchmark mutations and loop reconstruction, then replay the workflows from two independent builds. | Observed recovery by gap length, including failures, and repeatable installed results. Each optional engine and the quartet extension enter the supported scope when their own controls pass. |

The opening Forgejo snapshot had 109 open issues. The closing snapshot had
113, including the incoming AMBER defect and parameterized-model proposal
(#710 and #711) and the two new conversion reports (#712 and #713). Seven
of eight open PRs concern the deferred Viewer work. The eighth updates the
scientific matrix (#704). Reproduce an
open issue at the working commit before scheduling a repair. For example,
the nullable-membership and mmCIF entity-identity regression tests associated
with #656 and #660 already passed at this checkpoint. [Issue tracker](ISSUE_TRACKING.md)

### 1. Return the requested atoms and structures

- **Honor AMBER selections.** For the bundled pentalanine topology, source
  atoms `[62, 63, 64]` are O, H1 and H2 of one water. Converting the file to
  `openmm.AmberPrmtopFile` with that selection silently returns all 5,207
  atoms in the original order. Give this ordinary public call first priority.
  Return the supported selection with its parameter and atom correspondence,
  or raise a typed unsupported-selection error before delivery. Check a
  whole-file import, the water and a full reordered selection against the
  documented ordering policy. A user must be able to tell which population
  a subsequent energy calculation will use. [Forgejo #710](https://git.uibcdf.org/MolI/molsysmt/issues/710)

- **Count structures.** In the XTC and MDTraj HDF5 adapters, reproduce the
  public `get(n_structures=True)` failure with three structures and five
  atoms. Both readers return three normally and five when their length
  operation raises. Obtain the actual structure count with bounded reads
  where supported, or surface an informative failure with its cause. Test
  both adapters with a working length operation, an unavailable length and
  an actual read error. [Forgejo #709 with executable reproducer](https://git.uibcdf.org/MolI/molsysmt/issues/709)
- **Assemble topology and coordinates directly.** Repair the attribute
  dispatch for `convert([pdb, xtc], ...)`. On the bundled 1U19 example the
  direct call should select the same 348 Cα atoms as the working route
  through `Structures`, with steps `0` and `10000` and times 0 and 20 ps.
  Compare atom identities and order against the PDB, and coordinates, boxes,
  steps and times against the trajectory reader. Repeat with nonconsecutive
  structures. Distinguish a genuinely invalid selection from a failure to
  deliver a structural attribute. [Forgejo #707](https://git.uibcdf.org/MolI/molsysmt/issues/707) · [Trajectory fidelity tests](../tests/conversion_truth/test_coordinate_trajectory_fidelity.py)

Run the XTC and MDTraj HDF5 trajectory tests together from the repository
root. Add the AMBER selection fixture to the file adapter's own tests.
[AMBER file adapter tests](../tests/form/file_prmtop)

```bash
python -m pytest --receptor=llm -n 0 tests/form/file_xtc tests/form/file_h5 tests/conversion_truth/test_coordinate_trajectory_fidelity.py
```

All 15 existing trajectory cases passed on Linux with Python 3.14.10 at
`4326f837d`. Capture each issue's reproducer on the affected public call
before applying its fix.

### 2. Preserve molecular identity through editing and conversion

**Topology and ChemicalStates.** A chain is a user-defined grouping.
`chain_index` refers to a declared row and `chain_id` is its label.
Reconcile the selected atom setter with the group query. With only chain
`0` declared, assigning `[0, 0, 0, 0, 1]` to five atoms currently stores an
unresolved reference which the group query drops. The peptide search then
proposes atom pair `[2, 5]`. With both chains declared, the same assignment
returns both memberships and leaves the link unassessed. The all-unknown
control also leaves it unassessed. Make a partial write to an undeclared row
fail atomically and diagnose a dangling reference already present in input.
Keep documented whole-inventory reassignment available. Give the existing
ambiguity test two declared rows, and cover refusal by the setter and
diagnosis of previously stored invalid data in separate cases. Test
disconnected components sharing a chain and a covalent bond across chains.
Round-trip the valid cases through H5MSM. Treat same-chain membership in
peptide candidate discovery as a search criterion. Stored bonds belong to
the selected chemical state. [Group query contract](native_queries.md) · [Peptide candidate tests](../tests/build/test_get_peptide_bond_candidates.py)

**Forms and native edits.** Exercise public selection, extraction and
mutation on a small system with identifiable atom coordinates, string IDs,
multiple chemical states and an existing analysis. Check the old-to-new
atom map, coordinates of retained atoms, bond endpoints in each represented
state, and treatment of stored analysis results and force-field parameters.
An error partway through an edit must leave the input usable with its
original data. Include a system with unknown connectivity and one with
known empty connectivity. The Build runs emitted drop warnings for
`atoms_ff`, `b_factor` and `occupancy` on specific concatenations. Use a
partially observed system to verify retained values on mapped atoms, the
default loss report and the strict refusal when a field cannot be carried.
[Native domain contracts](CORE_SPECIFICATION.md) · [Controlled chemistry edits](../tests/form/molsysmt_MolSys/test_chemistry_edit_interactions.py)

Start with PDB + XTC to MolSys, MolSys to H5MSM and back, and a
coordinate-only XYZ export. For each route, state which
fields survive, compare values with the source using the format's precision,
and exercise the supported loss report or strict refusal. Cover the public
ordering rules for subsets and repeated structure indices. Track progress
by the fields and routes actually tested. [Conversion contracts](forms_and_conversions.md) · [Fidelity audit](../devtools/scripts/audit_conversion_fidelity.py)

Two adapter families in the execution backlog failed through `msm.convert`
with the dependencies installed. Use these as the next additions to the
executable profile. Repair them through the existing source-form adapters
and cover the delegated argument names and index domain. For PDBFixer, a
chain containing ALA and GLY must yield
`AG` through `biopython.Seq`, `biopython.SeqRecord` and
`string:amino_acids_1`. The first target imports a missing module and the
other two forward an unsupported keyword. For an open MDTraj HDF5 reader,
the whole-system OpenMM topology has eight atoms. Selecting atoms `[1, 5]`
raises `AttributeError`. The independently subsetted topology contains the
two Cα atoms in ALA, GLY order. Check the public selection and source
identity along with the count. [PDBFixer reproducer #712](https://git.uibcdf.org/MolI/molsysmt/issues/712) · [HDF5 subset reproducer #713](https://git.uibcdf.org/MolI/molsysmt/issues/713) · [Conversion execution inventory](../devtools/data/conversion_execution_baseline.json) · [Forgejo #29](https://git.uibcdf.org/MolI/molsysmt/issues/29)

The 4W52 and 4W59 crystal controls offer a real-system test of state and
atom correspondence. Once a preparation is validated, bind its H5MSM,
structure and chemical-state indices and bidirectional atom map to the
original `occurrence_id` and observed file digest. Identify added atoms
explicitly. Physical accessibility remains a separate scientific question. [Forgejo #702](https://git.uibcdf.org/MolI/molsysmt/issues/702)

### Qualify an upgrade from the published 0.23.0

Both writers started from the same H5MSM 0.4 file distributed with 0.23.0.
The two readers ran in separate processes on each output. The alanine
dipeptide has 22 atoms, three groups and 21 bonds. Successful
reads below matched the ordered atom names and IDs, group IDs, every
coordinate in nm and all 21 unordered bond endpoint pairs of the source
fixture.

| Writer and public option | Root H5MSM version on disk | Installed 0.23.0 reader | Development reader |
| --- | --- | --- | --- |
| Published 0.23.0 default | 0.5 | Passed | Passed |
| Development default | 1.0 | `FormatError` | Passed |
| Development with `format_version="0.5"` | 0.5 | Passed | Passed |

**Decision for 0.24.0, 2 December 2026.** New ordinary output uses H5MSM
1.0. Use `format_version="0.5"` for exchange with the published 0.23.0
reader when it supports the selected domains and layer revisions. The
new writer refuses named structure columns and stored mechanics for root
0.5. With topology revision 1 the published reader recovered the atom IDs,
coordinates, both bond sets and their structure-to-state map. The sparse
interaction control preserved its two participants and the distinction
between one observed occurrence and an evaluated structure with none. Declaring the
group order `[1, 0]` within a chain produced root 0.5 with topology revision
2. The published reader rejected that revision. The current reader
restored the declared order. This decision concerns ordinary writes during
0.24.0 development. The coordinated first-stable schema announcement
retains its separate qualification.
[Exchange replay](../devtools/scripts/verify_h5msm_023_exchange.py) ·
[H5MSM version contract](h5msm_format.md#version-identities) · [Named-column controls](../tests/form/file_h5msm/test_named_structure_columns.py)

The selected H5MSM, legacy-unit, mechanics, naming, documentation and replay
controls passed 193 cases with pytest-receptor on Linux/Python 3.14.10.
The 45 warnings came from explicitly exercised 0.3/0.4 legacy reads.

Run the exchange control from a development checkout, then replay the same
files with the published installation in an isolated Python process.

```bash
python -m devtools.scripts.verify_h5msm_023_exchange write "$output/exchange"
python -m devtools.scripts.verify_h5msm_023_exchange read "$output/exchange"
"$published_prefix/bin/python" -I devtools/scripts/verify_h5msm_023_exchange.py read-023 "$output/exchange"
```

Compare public calls against the published tag as well as the preceding
development commit. The signature guard saw zero modified Python files
against the previous documentation commit. Against `0.23.0` it listed 37
file-level differences in addition to the existing waivers. Classify which
touch a supported call, whether a previously valid call still works, and
which need a migration example. Run examples for copy versus in-place edits
and the move of bond access from Topology to ChemicalStates. Review units,
return shape and error behavior even when the signature is identical.
[Signature guard](../devtools/scripts/validate_public_api_stability.py) · [Editing conventions](INTERFACES.md) · [ChemicalStates migration](chemical_states_migration.md)

### 3. Resolve what the reported physical quantities mean

**PhysChem.** Resolve the Collantes electronic charge index (ECI) and
isotropic surface area (ISA) against the primary definitions. Recover the
formula, table, normalization, physical dimension and permitted aggregation
for each. Use independently transcribed cases to test group values, sums
where justified, and unit conversions. Preserve compatibility explicitly if
a descriptor needs a different public interpretation. If a primary
definition remains unavailable, document exactly which interpretation is
provisional and keep that evidence gap open. [ECI investigation](pending_bugs/collantes_eci_charge_semantics.md) · [ISA investigation](pending_bugs/physchem_surface_area_unit_contract.md)

Extend the independent solvent-accessible surface area (SASA) controls
beyond carbon spheres. Use two partially overlapping spheres of different
elements, independently specified radii and a known probe radius. Compare
each exposed area with its analytic spherical-cap result and justify the
tolerance from the sampling resolution. Register and execute the new
scientific cases. The registry lists 42 validated stable scopes and one
partial scope (`get_charge`). Of 12 separately claimed scopes, four are
validated, seven partial and secondary-structure assignment has an evidence
gap. A symbol can occur in both sets. Keep secondary-structure accuracy
conditional on a curated, independently assigned reference with a stated
assignment convention. [Existing SASA controls](../tests/scientific_truth/physchem/test_sasa.py) · [Scientific evidence matrix](scientific_evidence_matrix.md)

Preserve these cross-domain controls when changing the shared native
storage, correspondence, geometry or unit handling. Each can expose a
scientific error even when a round trip preserves array shapes.

| Surface | Check on the changed code path |
| --- | --- |
| PBC and structure | Compare a nonorthogonal minimum image to independent lattice enumeration and check molecule reconstruction. Check rigid alignment and ensemble observables with analytical coordinates. [Geometry references](../tests/scientific_truth/pbc) · [Reconstruction control](../tests/scientific_truth/curated/test_multimolecule_reconstruction.py) |
| Chemical states and interactions | Retain participant identities and structure-to-state correspondence during extraction. Distinguish evaluated structures with zero occurrences from unevaluated structures, and verify invalidation after relevant edits. [Validity tests](../tests/interactions/test_frame_validity.py) · [Edits and interactions](../tests/form/molsysmt_MolSys/test_chemistry_edit_interactions.py) |
| Molecular mechanics | Compare a harmonic force with the negative gradient of an independent energy and verify the represented constraints. Keep the measured input and parameterization profile with the result. [Force controls](../tests/scientific_truth/molecular_mechanics/test_forces.py) · [Model and constraint controls](../tests/scientific_truth/molecular_mechanics/test_model_recipe.py) |
| File-backed execution | Check eager and chunked results against the same independent values, propagate an injected read failure and check cleanup. Measure memory on the supported path. [Executor failure controls](../tests/heavy/test_chunked_executor_failures.py) · [Scalability contract](SCALABILITY.md) |

The proposed AMBER model receiver has a separate scientific acceptance
test. It needs exact particle maps, independently verified effective
solvation settings and a deliberately perturbed parameter that the
inheritance check detects. [Model proposal #711](https://git.uibcdf.org/MolI/molsysmt/issues/711)

The first delivery adds `molecular_mechanics.import_amber_model`. Each
supplied file returns its compiled OpenMM System, the validated carrier-to-
particle map and the effective OBC2/ACE parameters and force groups. On the
BindingMT T4 L99A–p-xylene control, all three maps and every AMBER GB charge,
radius and screening value matched the independent inputs. OpenMM Reference
reproduced the saved per-role MM, GBSA and total values for all four
structures in order `[3, 0, 2, 1]` at chemical state 0. The maximum gap
against the saved CUDA double signed terms was 0.000181 kJ/mol, within
the control's 0.01 kJ/mol tolerance.

BindingMT independently received the three imports in `7993e598`. Reversing
the 2,621-atom carrier axis preserved the energies with recomposed maps and
the original maps were rejected against that axis.

`molecular_mechanics.compare_amber_parameter_inheritance` now compares
each imported partner with the corresponding population of the imported
reference. It checks stored bonded terms with multiplicity, compiled
particle and GB parameters, exclusions, scaled 1–4 terms and the effective
12–6 coefficients for accessible pairs. Both positive partners pass. The
receptor check covers 3,372,331 accessible pairs and the ligand check covers
72. The original negative reports exactly two reordered improper torsions
per partner on the carrier axis. The verifier checks the reported quartets
against the independent ordered-improper control.
[Public import call](../docs/content/user/tools/molecular_mechanics/get_model_recipe.md) ·
[Control verifier](../devtools/scripts/verify_amber_obc2_ace_control.py)

BindingMT uses the comparison from MolSysMT `0771b0d7c` in
`estimate_mm_gbsa` (implementation `446cf241`, receiving evidence
`a66e0a85`). Both the BindingMT checkout and its installed Linux wheel
used the pinned MolSysMT source and reproduced all 36 OpenMM Reference
energies in structure order `[3, 0, 2, 1]` at chemical state 0. Each
negative partner had its input digest updated and was rejected before
construction of an energy context. Each report preserved the two reordered
impropers on the carrier atom axis. The stored 0.2 result retained both
positive reports and reopened with OpenMM and ParmEd blocked. BindingMT
passed 45 targeted tests. Deriving parameterized partners from one input
remains a later extension.
[BindingMT #67](https://git.uibcdf.org/MolI/bindingmt/issues/67) ·
[MolSysMT #711](https://git.uibcdf.org/MolI/molsysmt/issues/711)

### 4. Measure where molecular construction succeeds

**Build.** Start with native side-chain mutation, transfer from a template
and the PDBFixer loop baseline on `main`. Reuse the ProMod3 and PATCHR
adapters already tested on the review branch. Evaluate each through
`build.model_missing_loop(engine=...)` with its soft dependencies in the
same Conda environment as MolSysMT. Recheck the reported cases on the
integrated source. Record any new shared development dependencies with MolI
and keep the supported Python, hardware and engine profiles in
`devtools/conda-envs/`. [Forgejo #689](https://git.uibcdf.org/MolI/molsysmt/issues/689) · [Clean engine runs on the review branch](https://git.uibcdf.org/MolI/molsysmt/src/commit/ffb175d136eedb8d633bde1a3a600ddc2357bdaa/devtools/data/loop_clean_conda_review_20261201.json)

Use observed gaps of 1–3, 4–5, 6–8 and 9–12 residues from several proteins.
Predeclare cases, family separation, acceptance thresholds and attempt
budgets before evaluating held-out structures. Keep reference coordinates
out of generation and ranking, disclose fragment or model training overlap
when known, and record each engine's inputs, seeds, time and memory. Report
how often a method finds an admissible candidate and how close its selected
candidate lies to the held-out backbone after aligning the observed flanks.
Use the naturally missing 1CEN loop for junction geometry and environmental
contacts. Reserve recovery RMSD for cases with an observed reference. [Existing comparison and provenance](../devtools/data/loop_provider_comparison_20261129.json)

For mutations, verify atom names, state-local connectivity, stereochemistry
and retained coordinates for a branched side chain, a ring and a partially
observed side chain. For loops, check both junctions, handedness, clashes,
insertion maps and preservation of the observed system. Record failed
attempts in the denominator. Report each optional engine under the Python
and dependency versions actually exercised. The clean Python 3.12 engine
runs on the review branch leave the regular Python 3.14 profile to verify.
Test the public diagnostic with the engine absent and the actual computation
with it installed in the same environment.
[Native mutation tests](../tests/build/mutate/test_mutate_engine_MolSysMT.py) · [Loop candidate tests](../tests/build/test_model_missing_loop.py)

### 5. Bound memory for angular measurements

**Structure.** Bring explicit triplets in `get_angles` through the existing
chunk executor and geometry kernels. Then extend the measured route to
explicit quartets in `get_dihedral_angles`. Compare MolSys and H5MSM with
analytic geometries and eager execution for nonconsecutive and repeated
structures, periodic boxes, undefined angles and nondefault units. Force a
chunk boundary through a known case. [Forgejo #74](https://git.uibcdf.org/MolI/molsysmt/issues/74) · [Scalability contract](SCALABILITY.md)

Repeat the measurement with a longer trajectory at the same chunk size and
budget. Record peak resident memory, input working set, result bytes and wall
time. Demonstrate that the budget covers both the requested output and a work
chunk, or reject the call before materializing an oversized result. Keep
quartets on their owning issue if only triplets meet these criteria.

## Reproduce the result from an installed development build

Build from a recorded clean commit and install the resulting artifact in a
fresh environment. Run outside the source tree. Capture Python, resolved
dependencies and their source revisions where applicable, import origins,
native-extension and package SHA-256, fixture identities, commands and test
outcomes. Run `pip check` and the installed-package checks. Start with
Linux/Python 3.14. In a fresh runtime with the declared hard dependencies,
import MolSysMT, read and write native H5MSM and check the diagnostic for a
missing optional backend. In a separate solve, install MDTraj and exercise
XTC. Record optional-engine runs under the profiles actually exercised.
Use pytest-receptor for targeted regressions and the complete suite at the
agreed heavy-work checkpoint. [Installed-package verifier](../devtools/scripts/validate_installed_molsysmt.py) · [Dependency contract](dependency_contract_audit.md) · [MolI manual validation policy](https://git.uibcdf.org/MolI/MolI/src/branch/main/devguide/policies/interim_linux_validation_and_conda.md)

The opening registry validator reported a stale generated matrix. The
updated matrix includes the #704 entries and the unequal-sphere control.
At qualification, execute its registered cases with
`execute_scientific_evidence.py --require-clean --receptor llm --certificate <path>`.
Keep the exact commit, executed nodes, skips and failures with that
certificate. Report other platforms and external engines under the evidence
available for each. [Scientific matrix PR #704](https://git.uibcdf.org/MolI/molsysmt/pulls/704) · [Scientific execution command](../devtools/scripts/execute_scientific_evidence.py)

The end-to-end example for the 0.24.0 review reads the matching 1U19 PDB
and XTC, selects the 348 Cα atoms, records their original PDB atom indices
and saves the result as H5MSM. Exercise source structure order `[2, 0, 2]`,
including the repeat. Reopen in a fresh process and compare **every**
coordinate with the corresponding XTC value in nm at the format's precision.
Use the PDB topology and an independent trajectory reader to construct the
expected result. Check atom identity, structure order, steps `[20000, 0, 20000]`,
times `[40, 0, 40]` ps and box vectors. The guide can illustrate the distance
between the first two Cα atoms. Swapping the coordinates at positions 2 and
3 leaves that distance exactly correct on this fixture. Require the array
comparison to detect that exchange. Make the example executable in the
User Guide or Cookbook. Update affected docstrings and Four Paths examples
with each public change. [Documentation lifecycle](documentation_sync.md) · [Scientific validation](scientific_validation.md)

Rebuild the same commit from a second clean checkout with the recorded
environment specification. Run the example again, compare IDs and maps
exactly, and compare quantities using the recorded format and numerical
tolerances. For each run verify that the loaded Python module and Rust
extension belong to the recorded archive and match its file hashes.
Retain both archive digests alongside the scientific comparisons. Record
whether the archives are byte-identical. If they differ, locate the
differing payload or build metadata before claiming binary reproducibility.

Before preparing a 0.24.0 package, reconcile the intended version with the
build stamp, citation metadata and selected publication route.
The staged Conda plan and workflow defaults now select `0.24.0`.
Check first-shipped versions in the user documentation too. The three public missing-residue
and loop functions are absent from the published tags through 0.23.0.
Their implementation now identifies the intended 0.24.0 milestone.
For older adapters compare the actual contents of version tags, including
those on earlier development histories. Verify the installed version and
archive name at packaging. [Release and citation procedure](release_and_citation.md) · [Conda plan](../devtools/conda-build/release_plan.toml) · [Distribution workflow](../.github/workflows/build_and_upload_conda_packages.yaml)

Close each work item with its fixing commit, a regression or independent
reference, and the executed result, including skips or limitations. At the
milestone review, identify the repeatable installed build, supported routes
and measured modelling ranges, and name any deferred engine, observable or
geometry path with the test that would admit it. A subsequent maintainer
decision selects a package for publication. [Issue tracker](ISSUE_TRACKING.md) · [Release procedure](release_and_citation.md)

## Post-tag engine checks on 5 December

The Linux x86-64 Bioconda build of ProMod3 3.7.1 requires the CPython
3.12 ABI. OpenStructure 2.12.0 has builds through CPython 3.13. The
pinned PATCHR revision declares Python `>=3.11,<3.13` and NumPy
`>=1.26,<2.0`. Use the recorded Python 3.12 profiles with MolSysMT and
each engine in the same environment.
[ProMod3 build metadata](https://api.anaconda.org/package/bioconda/promod3) ·
[OpenStructure build metadata](https://api.anaconda.org/package/bioconda/openstructure) ·
[PATCHR runtime requirements](https://github.com/DeepFoldProtein/patchr/blob/6c161b155b52e1cdee3496b0beac40306793f4c7/pyproject.toml)

With ProMod3, the existing panel recovered the two-residue gap of 1ATP
and the seven-residue gap of 1VII at 0.0274 and 0.1627 nm flank-aligned
backbone RMSD. The independent reconstruction compared every retained
coordinate and verified the correspondence.

The PATCHR worker now carries each recognized observed modified
component into the target and template and verifies the returned
component at the same mapped position. On the two-residue 1ATP case,
the pinned parser retained TPO at position 183 and SEP at position
324 on both axes. Both withheld template positions remained masked.
On an RTX 2080 Ti, the one-sample public call returned an admissible
1ATP candidate in 98.29 s at 0.0306 nm backbone RMSD. It preserved
all 3,052 retained atoms checked by the panel. A separate two-residue
1VII run returned a candidate in 76.24 s. The transferred candidate
required adjustment and failed the geometry screen.

Both PATCHR diagnostics used seed 711 and a 150 s provider budget.
The eight-case comparison retains its original 40 s budget and its
original outcomes. The [receiving record](../devtools/data/post_024_engine_and_conversion_20261205.json)
identifies the implementations, inputs, versions and results for
these follow-up checks. [Forgejo #689](https://git.uibcdf.org/MolI/molsysmt/issues/689)
