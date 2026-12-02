# MolSysMT 0.24.0 development plan

On 2 December 2026 the maintainer selected **MolSysMT 0.24.0** as the next
development milestone. The aim is for a scientist to combine topology and
trajectory files, edit a molecular system, and recover the same atoms, states
and measurements after saving and reopening it. The second aim is to extend
what can be measured or modelled with a known accuracy and resource cost.
The Studio add-on and the coordinated 1.0 review are deferred.

## Starting point and work order

The published MolSysMT baseline is 0.23.0. Its Linux Conda archive was checked
against the producer SHA-256 on 2 December. The installed Python module and
Rust extension matched the archive, and the installation read the bundled
alanine dipeptide as 22 atoms, three groups and one structure. Development
was assessed at `4326f837d`. That checkout derived version
`0.23.0+1094.g4326f837d`, while the imported build stamp identified
`0.23.0+1045.gbe9aadc06`. The first clean development build should establish
a baseline that another checkout can reproduce. [0.23.0 producer record](../devtools/data/stabilization_023_staging_handoff_20261006.json)

Start **#709**, then **#707**, while preparing the clean build.
The proposed core for 0.24.0 comprises those fixes, native edit and
conversion fidelity, the physical-property review, a memory-bounded triplet
angle calculation and a clean installed replay. Scientific reference work
can start alongside the I/O fixes. The construction benchmark can start once
the atom maps and edit controls are in place. Individual loop engines and
the quartet extension have their own acceptance tests below.

### 1. Return the right trajectory axis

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

Run the adapter and conversion tests together from the repository root.

```bash
python -m pytest --receptor=llm -n 0 tests/form/file_xtc tests/form/file_h5 tests/conversion_truth/test_coordinate_trajectory_fidelity.py
```

All 15 existing cases passed on Linux with Python 3.14.10 at
`4326f837d`. Add each issue's reproducer and observe it fail on the
affected public call before applying the fix.

### 2. Preserve molecular identity through editing and conversion

**Topology and ChemicalStates.** A chain is a user-defined grouping.
`chain_index` refers to a declared row and `chain_id` is its label.
Reconcile the selected atom setter with the group query. With only chain
`0` declared, assigning `[0, 0, 0, 0, 1]` to five atoms currently stores an
unresolved reference which the group query drops. Make a partial write to
an undeclared row fail atomically and diagnose a dangling reference already
present in input. Keep documented whole-inventory reassignment available.
Test unknown membership, a group spanning two declared chains, disconnected
components sharing a chain and an explicit covalent bond across chains.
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
known empty connectivity. [Native domain contracts](CORE_SPECIFICATION.md) · [Controlled chemistry edits](../tests/form/molsysmt_MolSys/test_chemistry_edit_interactions.py)

Start with PDB + XTC to MolSys, MolSys to H5MSM and back, and a
coordinate-only XYZ export. For each route, state which
fields survive, compare values with the source using the format's precision,
and exercise the supported loss report or strict refusal. Cover the public
ordering rules for subsets and repeated structure indices. The Tier 1 audit
at the starting point counted 42 of 496 direct routes with exhaustive loss
preflight. Track progress by the fields and routes actually tested. [Conversion contracts](forms_and_conversions.md) · [Fidelity audit](../devtools/scripts/audit_conversion_fidelity.py)

The 4W52 and 4W59 crystal controls offer a real-system test of state and
atom correspondence. Once a preparation is validated, bind its H5MSM,
structure and chemical-state indices and bidirectional atom map to the
original `occurrence_id` and observed file digest. Identify added atoms
explicitly. Physical accessibility remains a separate scientific question. [Forgejo #702](https://git.uibcdf.org/MolI/molsysmt/issues/702)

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
scientific cases. The starting matrix records 42 validated scopes and one
partial scope among its 43 stable entries. [Existing SASA controls](../tests/scientific_truth/physchem/test_sasa.py) · [Scientific evidence matrix](scientific_evidence_matrix.md)

### 4. Measure where molecular construction succeeds

**Build.** Start with native side-chain mutation, transfer from a template
and the PDBFixer loop baseline on `main`. Reuse the ProMod3 and PATCHR
adapters already tested on the review branch. Evaluate each through
`build.model_missing_loop(engine=...)` with its soft dependencies in the
same Conda environment as MolSysMT. Recheck the reported cases on the
integrated source. Record any new shared development dependencies with MolI
and keep the supported Python, hardware and engine profiles in
`devtools/conda-envs/`. [Forgejo #689](https://git.uibcdf.org/MolI/molsysmt/issues/689) · [Clean engine runs on the review branch](https://git.uibcdf.org/MolI/molsysmt/src/commit/ffb175d136eedb8d633bde1a3a600ddc2357bdaa/devtools/data/loop_clean_conda_review_20261201.json)

Use short gaps as controls and held-out observed loops of 6–8 and 9–12
residues from several proteins. Keep reference coordinates out of generation
and ranking, disclose fragment or model training overlap when known, and
record each engine's inputs, seeds, attempt budget, time and memory. Report
how often a method finds an admissible candidate and how close its selected
candidate lies to the held-out backbone after aligning the observed flanks.
Use the naturally missing 1CEN loop for junction geometry and environmental
contacts. Reserve recovery RMSD for cases with an observed reference. [Existing comparison and provenance](../devtools/data/loop_provider_comparison_20261129.json)

For mutations, verify atom names, state-local connectivity, stereochemistry
and retained coordinates for a branched side chain, a ring and a partially
observed side chain. For loops, check both junctions, handedness, clashes,
insertion maps and preservation of the observed system. Record failed
attempts in the denominator. Offer an optional engine for the input profile
it passes, with a tested diagnostic when its dependencies are unavailable.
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
outcomes. Run `pip check` and the installed-package checks. Start with the
regular Linux/Python 3.14 profile and record optional-engine runs under the
profiles actually exercised. Use pytest-receptor for targeted regressions
and the complete suite at the agreed heavy-work checkpoint. [Installed-package verifier](../devtools/scripts/validate_installed_molsysmt.py) · [MolI manual validation policy](https://git.uibcdf.org/MolI/MolI/src/branch/main/devguide/policies/interim_linux_validation_and_conda.md)

When establishing the source baseline, review the existing matrix refresh
against the scientific registry and record which registered tests actually
ran. Reuse the pending patch where it agrees with the tested source.
[Scientific matrix PR #704](https://git.uibcdf.org/MolI/molsysmt/pulls/704)

The end-to-end example for the 0.24.0 review reads the matching 1U19 PDB
and XTC, selects Cα atoms in two structures, records their source atom
indices and saves the result as H5MSM.
Reopen it in a fresh process and measure the distance between the first
two selected Cα atoms in each structure. Compare with the Euclidean
distance from the original XTC coordinates in nanometers, and verify atom
identities, structure labels, time and box. Make this installed example
executable in the User Guide or Cookbook. Update affected docstrings and
Four Paths examples with each public change. [Documentation lifecycle](documentation_sync.md) · [Scientific validation](scientific_validation.md)

Rebuild the same commit from a second clean checkout with the recorded
environment specification. Run the example again, compare IDs and maps
exactly, and compare quantities using the recorded format and numerical
tolerances. For each run verify that the loaded Python module and Rust
extension belong to the recorded archive and match its file hashes.
Retain both archive digests alongside the scientific comparisons.

Close each work item with its fixing commit, a regression or independent
reference, and the executed result, including skips or limitations. At the
milestone review, identify the repeatable installed build, supported routes
and measured modelling ranges, and name any deferred engine, observable or
geometry path with the test that would admit it. A subsequent maintainer
decision selects a package for publication. [Issue tracker](ISSUE_TRACKING.md) · [Release procedure](release_and_citation.md)
