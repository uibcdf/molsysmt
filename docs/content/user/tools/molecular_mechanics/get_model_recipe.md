(Tutorial_Get_model_recipe)=
# Get model recipe

*Inspecting the physical model that a mechanics adapter actually constructs.*

A stored setting is a request, not proof that an engine used it. Before an
energy or force calculation, inspect the model with
{func}`molsysmt.molecular_mechanics.get_model_recipe`:

```python
import molsysmt as msm

model = msm.systems['alanine dipeptide']['alanine_dipeptide.h5msm']
recipe = msm.molecular_mechanics.get_model_recipe(model)
recipe['requested']['constraints']
recipe['effective']['n_constraints']
recipe['effective']['nonbonded']
```

The result is a detached `molsysmt.model_recipe@1` dictionary. For native or
other supported chemistry, this query constructs an OpenMM System and reads
its settings. It creates no Context or integrator, chooses no device and
neither prepares chemistry nor changes coordinates. Parameterization can
consume provider memory; this is not a metadata-only lookup.

## Applying a separate parameter request

Supply one compatible molecular input and a mechanics object or dictionary.
The last provider of a stored setting wins. Explicit conversion arguments
take precedence. Check the effective model before calculating an energy.

```python
import molsysmt as msm

source = msm.convert(msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"])
settings = {"forcefield": "AMBER14", "implicit_solvent": "OBC2", "constraints": "none"}
system = msm.convert([source, settings], to_form="openmm.System")
recipe = msm.molecular_mechanics.get_model_recipe([source, settings])
assert recipe["control_providers"]["constraints"][-1] == 1
assert system.getNumConstraints() == recipe["effective"]["n_constraints"] == 0
assert "CustomGBForce" in recipe["effective"]["provider_force_types"]
```

This route builds the requested model with OpenMM templates. Unsupported
requests such as replacing per-atom charges through that constructor raise
an error. With `return_recorda=True` on `convert`, `mechanics_composition`
records the input forms, carrier index and origin of each control.
The separate `control_providers` field in the recipe and in Recorda
lists zero-based input positions for each populated setting. For example,
`[0, 1]` means both inputs supply a value. Position 1 wins unless the
conversion has an explicit argument for this setting, including an
explicit `None`. A setting with only a default has no provider entry.
Check the {ref}`shared atom axis <Mechanical_Companions>` before using
an atom-level column alongside a structure.

## Comparing two saved requests

This example uses one chemical state. Each saved set supplies the
settings for a separate OpenMM construction. The parent retains its
last working choice throughout the comparison.

```python
import molsysmt as msm

source = msm.convert(msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"])
for control in ("none", "hbonds"):
    msm.set(source, forcefield="AMBER14", constraints=control)
    source.save_mechanical_parameters(chemical_state=0)

counts = []
for index in range(msm.get(source, n_parameter_sets=True)):
    request = source.get_mechanical_parameters(index)
    recipe = msm.molecular_mechanics.get_model_recipe([source, request])
    counts.append(recipe["effective"]["n_constraints"])
assert counts == [0, 12]
assert msm.get(source, constraints=True) == "hbonds"
```

Only supplied settings override the parent's values. Check the full
recipe when other settings differ, especially for multi-state inputs.

## Looking up resources

Given a native `settings` object, `settings.get_openmm_forcefield_names()`
and `settings.get_leap_parameters()` use the
{ref}`resource registry <Tutorial_Get_engine_forcefield>`. The former
returns an ordered XML list. The latter returns a dictionary with the
`forcefield` list of leaprc files and the stored `water_model` and
`implicit_solvent` labels. Both work without loading either engine.
Unsupported combinations raise a diagnostic. Resource lookup prioritizes
an implicit model over water when both are supplied.

`settings.to_openmm_ForceField()` loads a new OpenMM template collection.
Use `return_recorda=True` to inspect which resources loaded. A separate
construction step applies those templates to a topology. Use
`get_model_recipe` on the resulting System to read its effective settings.

## Requested and effective settings

`requested` distinguishes stored values, explicit conversion arguments and
MolSysMT defaults. A stored `None` leaves a setting unset; a conversion keyword
`None` is an explicit override. The query has no model-override keywords:
edit an independent native model first if you want a different model.

A declared implicit model deactivates a conflicting *global default* water
model. That entry has `origin='inapplicable_default'`, `value=None` and an
`inactive_default` recording the omitted default. Two nonempty solvent families
explicitly requested in storage or conversion arguments are rejected. Neither
the source nor application defaults are edited. Resource-name lookup retains
its separate documented precedence; it does not construct or validate a model.

`effective` reads the actual particle and constraint counts, periodicity,
default box vectors and NonbondedForce settings. Box vectors are rows. Length
quantities follow your active PyUnitWizard policy. Configured dispersion,
reaction-field and Ewald settings are retained even when the chosen nonbonded
method makes them inactive. A custom force inventory retains provider names;
it does not claim to characterize every possible custom energy expression.

| Current construction control | Disposition |
| --- | --- |
| forcefield, water_model, implicit_solvent | Adapter resource selection, with explicit family-conflict checks |
| constraints | Physical policy translated to the engine; effective constraint count is inspected |
| non_bonded_method, switch_distance, dispersion_correction, ewald_error_tolerance | Forwarded through supported construction routes; configured engine values are inspected |
| cutoff_distance, flexible_constraints, rigid_water, hydrogen_mass | Nonempty independent requests are rejected |
| salt_concentration, kappa, solute_dielectric, solvent_dielectric | Nonempty independent requests are rejected; standard OBC recipes remain available |
| partial_charge, atom_ff_type, particle_parameters | This constructor rejects stored assignments because it cannot apply them as overrides |
| legacy MolecularMechanics.formal_charge | Rejected as a mechanics override; ChemicalStates formal charges remain chemical assignments |

The same checks apply to ordinary System, Context and Simulation conversions,
energy and force evaluation and automatic minimization. A refusal identifies
the fields with catalog diagnostic `MSM-ERR-MECH-001`. A supplied engine model
provides its own parameters. To request fresh template parameters while
retaining existing assignments, see {ref}`Mechanical_Stored_Assignments`.
Mapped minimization reports the unused values by field name and issues
`MSM-WARN-MECH-001`.

## Structure and provenance

For native chemistry, `structure_indices=None` chooses the first stored
structure, or permits coordinate-free chemistry. An explicit selection must
contain exactly one valid structure associated with the reference chemical
state. It supplies the construction box/state context, not a trajectory
observable. A modular H5MSM input reads that context without loading the whole
coordinate trajectory or named analyses. The result retains the source
structure index after internal projection.

For a supplied System, Context or Simulation, leave `structure_indices=None`.
The report inspects that model without changing its live Context. Construction
controls, force-field names and resources remain unknown rather than being
inferred from particle counts. A compact report cannot recreate arbitrary
custom forces; retain the original parameterized model for exact reproduction.

When a ParmEd Structure supplies force-field assignments, automatic
OpenMM construction can reject the request before any energy evaluation.
For example, a stored well depth of zero counts as an assignment.
With Recorda output capture enabled, inspect `outputs["rejection"]["fields"]`
on the failed operation. Compare with the
{ref}`ParmEd return experiment <Cookbook_ParmEd_projection>`.

With {ref}`Recorda <Cookbook_Recording_Molecular_Operations>` installed, add
`return_recorda=True` and unpack `recipe, operation`. When outputs are
enabled, inspect `operation.operations[0]["outputs"]["model_recipe"]`.
It identifies the System XML, the selected source structure, the origins
of requested controls and up to eight compiled nonbonded forces. Distances
in this summary use nm. The recipe retains all inspected settings and
unit-bearing lengths. A supplied Context provides its declared System
without measuring the active energy or reading coordinates.

`software`, `resources` and detached `attribution` identify the adapter and
versions used now. OBC construction credits the actual variant and
[Onufriev, Bashford and Case (2004)](https://doi.org/10.1002/prot.20033), separately
from executed OpenMM software. Optional Ackredit failure preserves the completed
report and emits a diagnostic. Inspecting a previously constructed model does
not invent its historical scientific provenance.

The mechanics domain and this query remain experimental. This is neither an
engine-neutral numerical-equivalence claim nor a complete reproducibility
archive. Hardware, temperature, integrators and other execution settings remain
separate. The read-only addon mirror is available as
`view.addons.molsysmt.molecular_mechanics.get_model_recipe()`; it reads the current
system without choosing the visible structure or changing the scene.

See {ref}`user-foundations-support-molecular-mechanics` and
{ref}`Tutorial_Get_forces` for scientific and execution limits.

(Tutorial_Import_Amber_Model)=
## Importing a mapped OBC2/ACE model

In the development version, use `msm.third_party.openmm.amber` for the
seven operations below. The corresponding `msm.molecular_mechanics` names
call the same functions. Both paths keep the existing Recorda operation
names and reports. Use `msm.molecular_mechanics` for energies, forces and
minimization.

Use {func}`molsysmt.third_party.openmm.amber.import_amber_model` when you already
have a dry, nonperiodic AMBER topology and a carrier with an assigned chemical
state. The carrier supplies the atom axis. The input `molsysmt.atom_map@1`
record identifies the carrier atom for each particle in the original AMBER
order. All selected structures must resolve to one chemical state. Atom names,
elements and mapped bonds must agree with the assigned graph.

Check `report["lennard_jones"]` for each model. For ordinary 12–6
pairs the importer compares OpenMM's effective coefficients with the
original AMBER matrix. A `lorentz-berthelot` representation must reproduce
the pairs within the {ref}`AMBER writing precision <Tutorial_ParmEd_particle_transfer>`.
A `tabulated` representation can preserve pair-specific changes. Here
only floating-point roundoff is allowed. If compilation loses a change
outside the allowance, the import fails. The check uses the OpenMM
reader directly and works without ParmEd. It does not cover scaled 1–4
interactions or any additional inverse-fourth-power term.

The following call uses the topology and four-structure archives from the
T4 lysozyme L99A–p-xylene control. Extract each archive to its own directory.
[Control topologies](https://git.uibcdf.org/attachments/82c8a662-8656-4f7e-a910-b27bfd8b5632) ·
[Four-structure carrier](https://git.uibcdf.org/attachments/56dc29a0-5a7f-4f79-aa83-b4c7faa59ed8)

```python
import json
from pathlib import Path

import molsysmt as msm

topologies = Path("topologies")
series = Path("series")
carrier = series / "series.h5msm"
preparation = json.loads((series / "preparation.json").read_text())
order = [3, 0, 2, 1]
models = {
    role: msm.third_party.openmm.amber.import_amber_model(
        carrier, topologies / f"{role}.prmtop",
        preparation["atom_maps"][role], structure_indices=order,
    )
    for role in ("complex", "receptor", "ligand")
}
```

Each result contains the OpenMM `system`, a detached `atom_map` and a
JSON-ready `report`. The report records the AMBER file hash, selected state
and structures, and the effective settings. Read `mm_groups` and
`gbsa_group` for the groups assigned to the compiled forces. For each
structure, gather the coordinates in
`atom_map["output_to_source_atom_indices"]` order before setting positions
in a Context for that model. Each result describes its own imported
parameters.

OpenMM may warn about non-optimal GB parameters for OBC2. Inspect
`report["effective"]["gb_radius_nm"]` and `report["effective"]["gb_screen"]`
against the topology and your solvent prescription. The reader can retain
the file values even when they differ from the OBC2 defaults. Matching
the source establishes which parameters were used. Their suitability
for your system requires a separate assessment.

### Exporting one pose in particle order

Use {func}`molsysmt.third_party.openmm.amber.export_amber_coordinates` with
the original OBC2/ACE import and a native, nonperiodic MolSys. Keep the
complete carrier for all roles. Choose one original structure index from
the imported scope, even if the import order has repetitions. The writer
reimports the readable topology to verify the carrier labels, bond graph,
state, map and System. It gathers the current coordinates using each
particle's own carrier index. This can include a permutation.

```python
native = msm.h5msm.read(str(carrier))
exported, operation = msm.third_party.openmm.amber.export_amber_coordinates(
    native, models["complex"], "complex.inpcrd",
    structure_index=3, return_recorda=True,
)
print(exported["report"]["max_abs_error_nm"])
print(operation.operations[0]["outputs"]["amber_export"]["file_sha256"])
```

Choose a new path. The file has six F12.7 fields per line in angstroms
and carries no velocities, time or box. OpenMM decodes the staged file
before publication. Each component must agree within 5.1 × 10⁻⁹ nm.
Use `exported["coordinates"][0]` for the same rounded pose in a second
engine. The full result includes a detached atom map. The JSON report
records the structure and chemical state indices, output-to-source indices,
rounding error and hashes for the file, model and both coordinate arrays.
Coordinate digests use little-endian float64 triples in nm in particle order.

(Tutorial_Build_Solvated_Amber_Model)=
### Building a periodic model

{func}`molsysmt.third_party.openmm.amber.build_solvated_amber_model` accepts
a native nonperiodic MolSys with a single chemical state, no solvent or
ions, and a complete {func}`molsysmt.third_party.openmm.amber.import_amber_model`
result with its original file. Select one structure in the imported scope.
The following example assumes a dry complex neutralized by nine chlorides.
For other compatible complexes, omit `n_anions` to derive the count from
the actual imported charges.

```python
amber = msm.third_party.openmm.amber
periodic, operation = amber.build_solvated_amber_model(
    molsys, dry, structure_index=0, random_seed=732, clearance="1.2 nm",
    n_anions=9, cutoff_distance="1 nm", return_recorda=True,
)
report = periodic["report"]
print(report["effective"]["net_charge_e"])
print(operation.operations[0]["outputs"]["solvated_amber_model"]["system_sha256"])
```

The seed controls native ion placement. The cubic edge spans the greatest
solute extent plus twice the clearance. The cutoff must be strictly below
half that edge. The experimental profile fixes rigid TIP3P, Joung–Cheatham
chloride, no added salt and a net charge tolerance of 3 × 10⁻⁶ e. Charges
remain unchanged. The pinned `amber14/tip3p.xml` supplies the added particles
only. The dry topology must use ordinary AMBER bonded and 12–6 terms.
Custom nonbonded tables and virtual sites are unsupported.

Keep the same readable `.prmtop` throughout the operation. MolSysMT
first reimports the dry model. If a pair-specific change disappears
during mixing, or OpenMM represents it with a custom table, construction
stops before placing any water. The second read compiles the constrained
solute. MolSysMT checks the file digest before and after this step and
compares the compiled solute terms against the dry model.

When Recorda captures outputs, inspect `outputs["rejection"]` in a failed
build for these checks. It includes the normalized request and the reason.
For `changed_coefficients`, inspect `lennard_jones` and the affected AMBER
type numbers. For `unsupported_tabulated_lj`, the dry model retained the
pair table but the periodic profile cannot use it. Keep the original
parameters when choosing another method.

Use `periodic["system"]` for the force parameters. The native MolSys
provides the particle inventory and positions. Merging solvent can drop
optional columns such as `atom_ff_type` when the two inventories differ.
Keep the dry carrier to look up these labels through the inverse map.

The new System uses PME with dispersion correction, switching disabled,
and no implicit solvent, surface term or centre-of-mass remover. The report
gives the Ewald tolerance. Zero alpha and grid dimensions request automatic
selection when OpenMM creates a Context. The builder creates no Context.
HBonds replaces bonds involving hydrogen with constraints at the original
equilibrium lengths. Each rigid water contributes three constraints.
The returned initial coordinates have yet to undergo constraint projection.

(Tutorial_Verify_Solvated_Amber_Model)=
### Checking a periodic model

```python
check, verification = amber.verify_solvated_amber_model(
    molsys, dry, periodic, return_recorda=True,
)
print(check["status"], check["reason"])
print(verification.operations[0]["outputs"]["solvated_amber_verification"]["status"])
```

{func}`molsysmt.third_party.openmm.amber.verify_solvated_amber_model` checks
the initial configuration against its trusted construction report.
It reimports the original dry parameters, checks the selected state,
solute, solvent, maps and translation, and rebuilds the expected System.
It compares complete ordered torsions, including impropers, and checks
charges, Lennard-Jones parameters and exceptions. The status must be
`verified`. Treat `mismatch` and `unevaluated` as unverified. Invalid
call arguments can raise an exception before this comparison.

If the topology becomes unavailable, the verifier can report
`unavailable_topology`. A change detected during constrained compilation
gives `changed_topology`. Compare `expected_topology_sha256` with
`topology_sha256` when both are present. Restore the original file to
check the original calculation. If the new parameters are intentional,
import them and build a new model.

Keep the original report separately. Verification cannot authenticate a
wholly substituted record. It checks the saved solvent coordinates and
placement history without resampling. Verify before changing any position.
See {ref}`the inverse map example <Cookbook_Recover_Amber_Solute>`.
For a bounded {ref}`solvent relaxation <Tutorial_Relax_Amber_Solvent>`,
supply both dry inputs again and retain this initial model separately.

### Checking a stored map without OpenMM

In `molsysmt.amber_obc2_ace_model@1`, `atom_map_sha256` is the lowercase
SHA-256 hex digest of the UTF-8 JSON array containing the source atom count
and the ordered output-to-source index list. Use integer values and the
default Python JSON separators, including the space after each comma.

```python
import hashlib
import json

payload = json.dumps([5, [3, 0, 2]]).encode("utf-8")
assert hashlib.sha256(payload).hexdigest() == (
    "105aa25aa040ede286aec31c687f543a139622bed8694016d476f8bd49c106a6"
)
```

Check the map's index bounds, uniqueness and inverse independently. The
digest links the ordered map to the report. Verifying the model against
its source parameters still requires the original import.

### Checking inherited parameters

Pass the imported complex and each partner to
{func}`molsysmt.third_party.openmm.amber.compare_amber_parameter_inheritance`.
Use the original AMBER files and the maps returned by import. Run this
check before changing the compiled Systems or their force groups.

```python
inheritance = {
    role: msm.third_party.openmm.amber.compare_amber_parameter_inheritance(
        models["complex"], models[role],
    )
    for role in ("receptor", "ligand")
}
assert all(result["inherited"] for result in inheritance.values())
```

The report compares particle charges, masses and GB parameters, bonded
terms, exclusions, scaled 1–4 interactions and all accessible 12–6 pair
coefficients. It accepts OpenMM's mixed and tabulated AMBER 12–6 terms.
Differences reference zero-based carrier atom indices. For an improper,
the report gives the ordered quartet in each file, allowing only full
reversal when comparing the orders. A covalent cut, a cross-partner
exception or an unsupported force raises a typed error.

### Deriving partners from one complex

With only the mapped complex, pass the two explicit selections on the
carrier atom axis to
{func}`molsysmt.third_party.openmm.amber.derive_amber_partner_models`. Here the
archived maps supply the two populations so the result can be checked
independently. Both selections together must cover exactly the mapped
complex. Atoms outside that complex stay outside both models.

```python
amber = msm.third_party.openmm.amber
axes = [preparation["atom_maps"][role]["output_to_source_atom_indices"]
        for role in ("receptor", "ligand")]
derived = amber.derive_amber_partner_models(
    carrier, models["complex"], *axes, output_directory="partners",
)
receptor, ligand = derived["models"]
assert all(check["inherited"] for check in derived["report"]["inheritance"])
for model, expected in zip((receptor, ligand), axes, strict=True):
    assert model["atom_map"]["output_to_source_atom_indices"].tolist() == expected
```

Choose a fresh directory with an existing parent. ParmEd removes the
complement from independent copies. Each output follows the retained
complex particle order, even for reversed selections. MolSysMT checks
both projections before delivering `partner_1.prmtop` and
`partner_2.prmtop`. Keep each `source_filename` available. Its file digest
is `report["topology_sha256"]`. A covalent or exception cut fails the
operation. This route starts after chemical preparation and parameterization.

### Separating polar GB and ACE

Use {func}`molsysmt.third_party.openmm.amber.get_amber_polar_model` to clone
a complex or partner and zero the surface coefficient. The companion
keeps the atom map, chemical state, GB parameters and force groups.

```python
polar = {role: amber.get_amber_polar_model(model) for role, model in models.items()}
for role, model in polar.items():
    report = model["report"]
    assert report["effective"]["surface_model"] is None
    assert report["source_system_sha256"] == models[role]["report"]["system_sha256"]
    assert report["system_sha256"] != report["source_system_sha256"]
for role in ("receptor", "ligand"):
    assert amber.compare_amber_parameter_inheritance(polar["complex"], polar[role])["inherited"]
```

The companion uses `molsysmt.amber_obc2_polar_model@1`. Restoring the
ACE coefficient in a temporary copy must reproduce the original System
digest. Inheritance requires matching profiles. Create separate OpenMM
contexts for the two models and set the same mapped positions in both.
Query `get_potential_energy(context, force_groups=[report["gbsa_group"]])`
for each. The original group gives GB plus ACE, the companion group gives
polar GB, and their difference gives ACE. Both total potentials include
the molecular mechanics terms.

Import, projection, polar isolation and inheritance accept
`return_recorda=True` to return the result and its Recorda view. Keep the
full maps and effective particle arrays with the calculation. The journal
summarizes the scope, digests and comparison outcomes.

From a MolSysMT checkout, the control verifier uses both archives and writes
the effective parameters, both inheritance controls and the five energy
terms for all twelve role and structure combinations to a fresh JSON file.

```bash
python devtools/scripts/verify_amber_obc2_ace_control.py topologies series amber-report.json
```

:::{versionadded} 0.24.0
This release includes `get_model_recipe`, `import_amber_model` and
`compare_amber_parameter_inheritance` in `msm.molecular_mechanics`.
Partner derivation, polar isolation, coordinate export, periodic model
construction and verification, and the `msm.third_party.openmm.amber`
namespace are available in the development version.
:::
