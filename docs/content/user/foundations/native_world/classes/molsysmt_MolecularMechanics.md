(user-foundations-native-world-classes-molsysmt-molecularmechanics)=
# MolecularMechanics

The native `MolecularMechanics` domain, accessed through `molsys.molecular_mechanics`,
holds prepared force-field parameters and non-bonded interaction settings.
It remains experimental. Default H5MSM 1.0 output preserves its admitted
parameters and original assignment reports; explicit 0.5 output refuses stored
mechanics. Persistence does not certify parameterization or execute a model.
See {ref}`user-tools-form-h5msm-10` for the versioned storage contract.

---

## Overview and Role

Use `molsysmt.native.MolecularMechanics` to share settings and atom-aligned
assignments across operations. The corresponding
{ref}`dictionary form <user-foundations-native-world-classes-molsysmt-molecularmechanicsdict>`
exports working values by default. Select `format_version="1.0"` to keep
the assignment reports and saved parameter sets. A prepared engine model also needs its
particle map, actual force terms, constraints and construction evidence.
Keep those with the engine model. Two models can use the same atoms
and different effective parameters.

(Mechanical_Parameterization_On_Demand)=
## Temporary models

A new MolSys gives you a place to store mechanical data. Even when
`repr(molsys)` shows `molecular_mechanics=True`, that container can be
empty. For example, the bundled trialanine PDB already has the atoms
needed for OpenMM to assign parameters. You can minimize it directly.

```python
import molsysmt as msm

molsys = msm.convert(msm.systems["trialanine"]["ala3.pdb"], to_form="molsysmt.MolSys")
assert not msm.has_attribute(molsys, "forcefield")
result = msm.molecular_mechanics.potential_energy_minimization(
    molsys, platform="Reference", return_report=True
)
minimized = result["molecular_system"]
assert result["report"]["converged"]
assert not msm.has_attribute(minimized, "forcefield")
assert not msm.has_attribute(minimized, "particle_parameters")
```

OpenMM constructs a model for this calculation. The result contains
the new coordinates. Writing it to H5MSM leaves out the empty mechanical
layer. With `in_place=True`, the original system receives the coordinates
and its mechanical data also stay unchanged. Other PDB inputs may require
hydrogen placement, bond corrections or additional templates first.

Inspect the {ref}`model recipe <Tutorial_Get_model_recipe>` to see the
settings an ordinary calculation would use. If you override a stored
AMBER14 request with a CHARMM36 recipe in a mapped minimization, the
returned MolSys still carries the AMBER14 request. For an energy comparison,
use the same model for both structures. Check the constraints as well as
the force field. Keep the calculation report and the construction inputs
if you need to reproduce how the coordinates were obtained.

(Minimization_Recorda)=
## Checking a run

To find out which model produced new coordinates, inspect the calculation
itself. With Recorda installed and output capture enabled, repeat the
trialanine calculation with a one-call CHARMM36 recipe. Keep an AMBER14
request on a copy for the next calculation.

```python
import recorda

trial = molsys.copy()
msm.set(trial, forcefield="AMBER14")
result, receipt = msm.molecular_mechanics.potential_energy_minimization(
    trial, mobile_selection="all",
    recipe={"forcefield": "CHARMM36", "constraints": None},
    platform="Reference", return_report=True, return_recorda=True,
)
view = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
run = next(item for item in view.operations if item["id"] == receipt.operation_id)
facts = run["outputs"]
assert facts["model_selection"]["forcefield"] == "CHARMM36"
assert facts["model_selection"]["n_constraints"] == 0
update = facts["coordinate_update"]
assert not update["in_place"]
assert update["stored_mechanics"]["forcefield"] == "AMBER14"
assert facts["minimization"]["stop_reason"] == result["report"]["stop_reason"]
```

The journal contains model and coordinate digests. Keep the structures,
model inputs and maps separately for replay. In particular, an existing
OpenMM Context can reveal its current parameters while the original force
field remains unknown. If you disable output capture, the journal omits
the fields inspected above. Without a session or a per-call request,
there is no journal to reopen.

(Mechanical_Stored_Assignments)=
## Choosing the source of the parameters

A stored partial charge is a value you can query. How it enters an
energy calculation depends on the model you select.

| Request | Source of atom and particle parameters |
|---|---|
| {ref}`Energy and force queries with an explicit potential <Cookbook_Explicit_particle_evaluation>` | Supply a complete table with `particle_parameters` or choose a saved set with `parameter_set_index`. Use `non_bonded_method="no cutoff"`. Working parameters and construction settings stay separate. |
| Ordinary OpenMM conversion, ordinary L-BFGS or automatic FIRE | Stored partial charges, force-field atom types or a working particle table make the request ambiguous. Construction stops. |
| Mapped minimization with an explicit `recipe` naming a force field | OpenMM assigns fresh parameters from the templates. Supported stored settings such as the solvent model still apply unless overridden. |
| Mapped minimization with a `prepared_model` | The supplied System provides the parameters. Check the map and the construction evidence before reuse. |

With an explicit particle table, you can measure the
{ref}`interaction between two waters <Cookbook_Nonbonded_water_pair>`
on the original atoms. A complete water selection includes its extra
charge sites. Geometry weights specify site positions and cannot tell
you which share of a charge belongs to one hydrogen. Keep the parents
of each extra site together in each set. A site with a mapped atom
can be selected by its own atom index.

The two mapped minimization choices warn about unused working values and list their
names in `report["model_selection"]["unused_stored_parameters"]`. The
original assignments and saved alternatives remain available. Passing
charges inside a recipe still raises an error. If a calculation requires
specific charges, verify the individual particle terms and the associated
interactions in the supplied model. The total charge alone cannot establish
agreement. Try {ref}`editing a stored charge column <Cookbook_Stored_Charges>`.

## Querying and editing individual fields

Use {func}`molsysmt.get` and {func}`molsysmt.set` on the object, a
parameter dictionary or its parent `MolSys`. The 16 settings apply to
the system. The three atom fields accept one value per selected atom.

```python
import molsysmt as msm
from molsysmt.native import MolecularMechanics

model = MolecularMechanics()
msm.set(model, hydrogen_mass="3 Da", partial_charge=[0.0, 0.0])
msm.set(model, selection=[1, 0], partial_charge=[0.25, -0.25])
assert list(msm.get(model, partial_charge=True)) == [-0.25, 0.25]
assert msm.pyunitwizard.get_value(msm.get(model, hydrogen_mass=True), to_unit="Da") == 3.0
```

Partial charges describe this model. Formal charges describe the chemical
state. An independent `formal_charge` column on a mechanics object is
supported for compatibility. Its values can differ from the state and
remain independent after reopening H5MSM. Edit the parent to change the
chemical assignment. Use the bulk update below when the whole set of
fields must pass validation together or when you need a Recorda journal.

An {ref}`OpenFF Topology <Tutorial_Form_openff_Topology>` can combine
molecules with and without partial charges. MolSys stores each supplied
value in elementary charge units and leaves the other atoms unassigned.
The native atom query returns `NaN` for these gaps, or `None` when the
entire assignment is absent. Check {ref}`coverage <Cookbook_OpenFF_charges>`
before computing a total. Importing the values creates neither a named
assignment report nor a particle parameter table.

A MolSysBuilder retains the editable atom inventory, chemistry and
structures. It omits mechanical assignments. Before sending an OpenFF
or RDKit molecule to the builder, {ref}`inspect the conversion <Tutorial_Get_Conversion_Report>`
for selected partial charges. Keep the source and check atom correspondence
after editing before reusing any assignment.

(Mechanical_Companions)=
### Combining a structure with mechanical data

You can pass a MolSys and a separate mechanics object or dictionary
together. MolSysMT checks all declared atom counts before selection.
A settings-only companion has no atom count. Its first partial assignment
can use the shared axis and leaves the other positions unknown. A particle
table must map every atom, even when it contains additional particles.

For a field such as `constraints`, the last input with a value supplies
it. To review the alternatives, inspect
{ref}`the model recipe <Tutorial_Get_model_recipe>`. For `formal_charge`,
the chemical provider owns reads and edits in either input order. A
mechanical annotation cannot fill an unknown chemical assignment. Query
that annotation on the mechanics object itself.

Equal counts cannot establish atom correspondence. A free charge vector
follows positions. Attach it to the original inventory before
{ref}`permuting atoms and parameters together <Cookbook_Charge_Order>`.

The constructor and direct column assignments accept charge quantities.
They convert to elementary charge before storing values. Bare numbers use
that unit. Supply values in atom order, even for a pandas Series with its
own index. An existing particle map or saved set fixes the number of atoms
even if all working atom columns are empty. A rejected column replacement
leaves its previous values and assignment report intact.
Use unmasked numeric charge quantities. For a partially known vector
you can assign bare numbers in elementary charge with `None` entries.
Boolean magnitudes and masked arrays are rejected before scaling.

If older code passed charges in other units directly to the constructor or
property, compare individual values against the original input. An earlier
write could lose the unit before storage. A neutral total and a `matched`
snapshot can both survive this error. Recover the values from their source
before saving a new set.

## Particle parameters

The experimental `particle_parameters` field holds a complete table of
mechanical particles. Each atom maps to a distinct particle. An extra
particle may have charge and no associated atom. The map in this example
puts the first atom at particle 2 and the second at particle 0.

```python
import molsysmt as msm
from molsysmt.native import MolSys

q = msm.pyunitwizard.quantity
source = MolSys(n_atoms=2)
msm.set(source, particle_parameters={
    "atom_to_particle": [2, 0],
    "mass": q([1., 0., 16.], "Da"),
    "charge": q([0.4, -0.8, 0.4], "elementary_charge"),
    "sigma": q([0., 0., 3.], "angstrom"),
    "epsilon": q([0., 0., 0.5], "kJ/mol"),
})
assert msm.get(source, n_atoms=True, n_particles=True) == [2, 3]
particles = msm.get(source, particle_parameters=True)
assert particles["particle_to_atom"].tolist() == [1, -1, 0]
assert msm.get(source, partial_charge=True) is None
```

`mass`, `charge`, `sigma` and `epsilon` are quantities in particle order.
Readback uses Da, elementary charge, nm and kJ/mol. Sigma is the distance
where the ordinary Lennard-Jones potential crosses zero. Epsilon is its
well depth. Values must be finite. Only charges can be negative.
Zero mass alone does not identify a virtual site.

Use {func}`molsysmt.molecular_mechanics.check_particle_charge` to check
the whole inventory, including charged extra particles. Choose the
[reference convention](../../../tools/molecular_mechanics/check_particle_charge.md#choosing-the-reference)
that applies to your model. A binding match alone says nothing about its net charge.

The returned arrays are independent. Edit them and pass the complete
dictionary back with `msm.set(source, particle_parameters=particles)`.
If you change `atom_to_particle`, remove or update `particle_to_atom`.
The derived inverse uses `-1` for each particle without an atom. Clear
the working table with `particle_parameters=None`. Saved sets stay intact.

Use {func}`molsysmt.permute_atoms` to change the atom order and compose the
map. A proper subset or merge discards the table with a warning. Check
{func}`molsysmt.get_conversion_report` with the intended selection. With
`strict=True`, conversion refuses the loss of the working particle table
or any saved parameter sets before writing a destination. A flat
dictionary also omits it. Use the [typed dictionary](molsysmt_MolecularMechanicsDict.md#preserving-a-collection)
or H5MSM 1.0 for transport. Supply the calculation method separately.
The experimental {ref}`OpenMM bridge <Tutorial_OpenMM_particle_transfer>`
can use a complete table for a nonperiodic potential without a cutoff.
Keep the original model for unsupported terms and engine settings.
Ordinary OpenMM construction from stored settings and ParmEd structural
export reject a working particle table. See the
{ref}`worked example <Cookbook_OpenMM_particle_transfer>` for optional
storage and recovery of one state-bound set.

For an assigned SMIRNOFF potential, the
{ref}`Interchange reader <Tutorial_OpenFF_particle_transfer>` checks
your atom map against a native chemical state. Several equivalent
atoms can pass the same chemical checks. Keep the atom order used for
assignment. The report compares working partial charges with the mapped
particle charges. A {ref}`TIP4P-Ew dimer <Cookbook_OpenFF_water_sites>`
has six atoms and eight particles. The two extra sites carry charge.
Their construction rules belong to the particle table. The topology,
chemical bonds and atom coordinates keep their original sizes.
In a {ref}`solute and water mixture <Cookbook_OpenFF_solute_water>`,
the same particle table can hold solute charges, water sites and
harmonic terms on constrained atoms. You decide whether to keep it.

If you already have a dry AMBER model, the
{ref}`ParmEd reader <Tutorial_ParmEd_particle_transfer>` matches the
particle table to one native chemical state. Its report distinguishes
the file bytes from values read from a live ParmEd object. Check the
atom correspondence and the reported 12–6 coefficient errors before
storing the table. The type matrix can retain unused types after atom
removal. The reader leaves the working values and saved sets unchanged.

For a {ref}`parameterized ParmEd Structure <Tutorial_ParmEd_build_structure>`,
supply a complete table or the index of a saved set. Only the latter
checks a stored association with the chemical state. The resulting
object follows the native atom order. Keep the original AMBER file
for atom type definitions. See the
{ref}`pentalanine export <Cookbook_ParmEd_build_structure>` for the
difference between supplied and saved assignments.

Converting that ParmEd Structure back into MolSys retains the assigned
partial charges. Recreating the same potential also requires the
particle masses, nonbonded coefficients, pair exceptions and bonded
terms. In the {ref}`file comparison <Cookbook_ParmEd_files>`,
PDB retains formal charges, while PSF requires working partial charges
and force-field types. Reading a PSF file or an
{ref}`OpenMM CharmmPsfFile <Tutorial_Form_openmm_CharmmPsfFile>`
into MolSys places both columns in MolecularMechanics. The topology
alone cannot supply them. The working columns carry no particle
masses. Save the original PSF if masses changed during preparation.
An all-zero MOL2 export can lose the charge column. These files omit
force constants. Keep the mapped table for this purpose. The {ref}`return experiment <Cookbook_ParmEd_projection>` shows how to check each step.

Adding terminal atoms or reconstructing missing atoms with the native
tools changes the inventory. Working atom parameters, their reports,
the particle table and saved sets no longer apply. See
[mechanical data after attachment](../../../tools/build/add_terminal_atoms.md#checking-mechanical-data-after-attachment)
for the difference between a retained request and a model for the new atoms.

## Nonbonded pairs

:::{note}
Check historical partial charges before reusing a saved model. In the
tested source tags from 0.20.0 through 0.24.0, passing coulombs directly
to the constructor or the `partial_charge` property could lose the
unit. A neutral total can conceal the error. Compare each charge with
its original value in elementary-charge units using the same atom map
and chemical state. Keep the original file when rebuilding an assignment.
[Historical charge audit](https://git.uibcdf.org/MolI/molsysmt/issues/764)
:::

When you know how the model treats ordinary and exceptional pairs, supply
`combining_rule` and `exceptions` together inside `particle_parameters`.
Both supported rules multiply the particle charges and take the geometric
mean of epsilon. `"lorentz-berthelot"` uses the arithmetic mean of sigma.
`"geometric"` uses its geometric mean.

Each exception replaces all three mixed values. Use `particle_pairs` with
one row per unordered pair of distinct **particles**. In the same row order,
supply `charge_product` in squared elementary charges, `sigma` in nm and
`epsilon` in kJ/mol, or compatible quantities. The product can be negative.
Supply the effective values after any scaling. MolSysMT preserves the
original row order and orientation and rejects duplicates in either order.

Use `exceptions={}` when you know there are no exceptions. Reading this
table returns empty arrays. Omit both fields when the pair model is
unknown, as in the preceding example. No exceptions are inferred from the
chemical bonds. See [Inspecting native pairs](../../../tools/molecular_mechanics/get_non_bonded_pair_parameters.md#inspecting-native-pairs)
for an example that also queries an extra particle.

With one structure and a complete nonperiodic pair model, choose
`engine="MolSysMT"` for a direct nonbonded energy. Supply the table or its
checked saved set and declare the virtual site inventory. See the
{ref}`water interaction example <Cookbook_Nonbonded_water_pair>`.

## Bonded terms

Each mechanical term acts on an ordered tuple of particles. A harmonic
distance term does not create a chemical bond in `ChemicalStates`.
For example, restoring a spring between particles 2 and 0 leaves the
chemical graph unchanged.

```python
import molsysmt as msm
from molsysmt.native import MolSys

q = msm.pyunitwizard.quantity
source = MolSys(n_atoms=3)
msm.set(source, particle_parameters={
    "atom_to_particle": [2, 0, 1],
    "mass": q([12., 1., 14.], "Da"),
    "charge": q([0., 0., 0.], "elementary_charge"),
    "sigma": q([0.3, 0.1, 0.3], "nm"),
    "epsilon": q([0.4, 0., 0.5], "kJ/mol"),
    "harmonic_bonds": {
        "particle_indices": [[2, 0]], "pbc": False,
        "length": q([1.4], "angstrom"),
        "force_constant": q([1000.], "kJ/mol/nm**2"),
    },
    "harmonic_angles": {
        "particle_indices": [[2, 0, 1]], "pbc": False,
        "angle": q([110.], "degree"),
        "force_constant": q([250.], "kJ/mol/radian**2"),
    },
    "periodic_torsions": {},
})
table = msm.get(source, particle_parameters=True)
assert table["harmonic_bonds"]["particle_indices"].tolist() == [[2, 0]]
assert table["periodic_torsions"]["particle_indices"].shape == (0, 4)
assert msm.get(source, n_bonds=True) == 0
```

Include any of the three families in the complete `particle_parameters`
replacement. Omit a family if its coverage is unknown. Use `{}` for a
known empty family. Every nonempty table needs `particle_indices` with
distinct endpoints in each row. Supply `pbc` as a Boolean for all rows
or one Boolean per row. This flag controls spatial periodic images.
It is independent of the angular periodicity of a torsion.

| Table | Energy per row | Parameter columns and readback units |
| --- | --- | --- |
| `harmonic_bonds` | $k(r-r_0)^2/2$ | `length` in nm and `force_constant` in kJ/mol/nm² |
| `harmonic_angles` | $k(\theta-\theta_0)^2/2$ | `angle` in radians and `force_constant` in kJ/mol/radian² |
| `periodic_torsions` | $A[1+\cos(n\phi-\delta)]$ | `periodicity` as a positive integer, `phase` in radians, `amplitude` in kJ/mol and `kind` |

Use nonnegative harmonic constants and lengths. Equilibrium angles span
zero to π. Supply angles and phases in degrees or radians. Angular force
constants need kJ/mol or kcal/mol divided by squared degrees or radians.
Torsion amplitudes can have either sign. Use J/mol, kJ/mol, cal/mol or
kcal/mol. Readback keeps phases outside a single turn.

Each torsion needs a source classification of `proper`, `improper` or
`unknown`. Keep all rows in their original order. Repeated quartets
give additive terms. A change in the middle indices of an improper can
change the energy. See the [torsion round trip](../../../cookbook/delivering_coordinates.md#keeping-an-ordered-torsion).

For a {ref}`partition energy <Tutorial_Get_non_bonded_partition_energies>`
on a MolSys, supply a table explicitly or choose a saved set. Declare
the pair terms above and the site rules below, including `virtual_sites=[]`
when every particle is independent. A fixed-geometry pair sum needs
neither bonded parameters nor constraint targets. See the
{ref}`water pair counts <Cookbook_Native_partition_energies>`.

## Particle geometry

Use `distance_constraints` for fixed distances and `virtual_sites` for
particles whose positions follow a construction rule. Both fields use
particle indices. The following illustrative table places a charged site
at a weighted average of the positions of three atoms.

```python
import molsysmt as msm
from molsysmt.native import MolSys

q = msm.pyunitwizard.quantity
source = MolSys(n_atoms=3)
msm.set(source, particle_parameters={
    "atom_to_particle": [0, 1, 2],
    "mass": q([16., 1., 1., 0.], "Da"),
    "charge": q([0., 0.4, 0.4, -0.8], "elementary_charge"),
    "sigma": q([0.3, 0., 0., 0.], "nm"),
    "epsilon": q([0.5, 0., 0., 0.], "kJ/mol"),
    "distance_constraints": {
        "particle_indices": [[0, 1], [0, 2], [1, 2]],
        "distance": q([0.1, 0.1, 0.15], "nm"),
    },
    "virtual_sites": [{
        "kind": "weighted_average",
        "site_indices": [3],
        "parent_indices": [[0, 1, 2]],
        "weights": [[0.8, 0.1, 0.1]],
    }],
})
table = msm.get(source, particle_parameters=True)
assert table["particle_to_atom"].tolist() == [0, 1, 2, -1]
assert table["virtual_sites"][0]["site_indices"].tolist() == [3]
```

Each pair has one positive target distance. Each site has zero mass and
one definition. Sites may depend on other sites without cycles. A distance
constraint cannot include a dependent site. Replace the full table on
update. Use `{}` for a known absence of constraints and `[]` for a known
absence of sites. Omit a field when its coverage is unknown.

A constraint fixes a distance. A harmonic stretch contributes potential
energy. Store both when the model declares both, independently of the
chemical bond list. For example, a rigid TIP3P water has two O–H bonds
in `ChemicalStates` and three distance constraints in `MolecularMechanics`.
The H–H target fixes the angle. The {ref}`Interchange example <Cookbook_OpenFF_constraints>`
shows why the assigned angle can still contribute energy when all three
distances are satisfied. The two O–H stretches and the H–O–H angle
retain their own equilibrium values.

The {ref}`OpenMM bridge <Tutorial_OpenMM_particle_transfer>`
reads all three even when the general constraint setting is `"none"` and
`rigid_water=True`. It also transfers weighted averages, out-of-plane
sites and local coordinates. With a preparation map and an explicit
`reference_molecular_system`, the original atoms can own a larger particle
table. For example, two TIP5P waters need six atoms and ten particles.
Four entries in `particle_to_atom` are `-1`. Their charges contribute to
the total and their positions follow the parent atoms. Independent
particles without atoms and symmetry sites are native storage options
outside the supported OpenMM transfer.
See the {ref}`water pair example <Cookbook_OpenMM_virtual_sites>`.

Each block holds one row per site, with the same number of distinct
ordered parents per row. All weights are dimensionless except `cross_weight`.

| `kind` | Parents | Parameters per row |
| --- | --- | --- |
| `weighted_average` | 2 or 3 | `weights`, one per parent, summing to one |
| `out_of_plane` | 3 | Two `weights` for the displacements from parent 1 to parents 2 and 3 and signed `cross_weight` (1/nm) for their cross product in that order |
| `local_coordinates` | 2 or more | `origin_weights` summing to one, `x_weights` and `y_weights` each summing to zero, `local_position` (three coordinates in nm) |
| `cartesian_symmetry` | 1 | Orthogonal 3 × 3 `matrix` and three-component `translation` in nm |
| `fractional_symmetry` | 1 | Orthogonal 3 × 3 `matrix` and dimensionless three-component `translation` in fractional coordinates |

Storing these rules leaves coordinates and chemical bonds unchanged.
See [Checking rigid water](../../../cookbook/delivering_coordinates.md#checking-rigid-water)
to check the distances in a separately built OpenMM model.

## Saving several parameter sets

Each `MolSys` has one editable set of working fields. Capture those fields
when you want to keep several alternatives for a chemical state. The
experimental collection belongs to `molecular_mechanics`. A saved set
contains the requested settings, atom columns and any assignment reports
present at capture. The example uses illustrative charges in elementary charge.

```python
import molsysmt as msm
from molsysmt.native import MolSys

system = MolSys(n_atoms=2)
msm.set(system, formal_charge=[0, 0])
msm.set(system, partial_charge=[0.2, -0.2])
first = system.save_mechanical_parameters(chemical_state=0)
msm.set(system, partial_charge=[0.3, -0.3])
second = system.save_mechanical_parameters(chemical_state=0)
assert msm.get(system, n_parameter_sets=True) == 2
saved, report = system.get_mechanical_parameters(first, return_report=True)
assert report["status"] == "matched"
assert list(msm.get(saved, partial_charge=True)) == [0.2, -0.2]
assert list(msm.get(system, partial_charge=True)) == [0.3, -0.3]
```

`first` and `second` are positions in the saved collection. Each records
its source chemical-state index. Use that distinction when one chemical
state has several models. Pass the desired position explicitly when there
is more than one saved set. Retrieval returns an independent copy. You
can use `msm.get` and `msm.set` on it without modifying the saved values.
Engine calls continue to use their usual working inputs.

Verification checks the stored graph, template names, atom IDs, formal
charges and mechanical values. Moving atoms leaves this check unchanged.
An edit to the selected chemical state can make a set stale. Without
`return_report=True`, retrieving an unverified set raises an error.
With the report, only `matched` returns parameters.

| Status | Interpretation |
| --- | --- |
| `matched` | The saved fields agree with their source binding. The chosen engine may still need to construct a model. |
| `stale` | The source has changed. Check `reason` and review the original assignments. |
| `unavailable` | No saved set or required source domain is available. |
| `invalid` | The stored snapshot or assignment evidence is inconsistent. |

`source_atom_indices` maps current rows to positions at capture.
`source_formal_charge` retains the corresponding original values in
current row order. Both belong to the report. A full permutation remaps
verified sets. Subsetting the inventory or merging systems drops the
complete sets with a warning. Save the original system first.

Use {ref}`user-tools-form-h5msm-10` for persistent sets. The flat
dictionary projection carries only the working values. For an in-memory
round trip follow [Preserving a collection](molsysmt_MolecularMechanicsDict.md#preserving-a-collection).
The
[worked example](../../../cookbook/delivering_coordinates.md#checking-a-saved-model-after-a-chemical-edit)
shows how to inspect a stale set and its Recorda evidence.

(External_Rebuild_Mechanics)=
## Checking a model after external repair

Keep the original MolSys when you add hydrogens at a given pH with OpenMM
or PDBFixer. Do the same for PDBFixer heavy-atom repair, terminal capping
and mutation. These operations rebuild the topology. Even if the atom
count stays constant, the new chemical graph, labels and parameter
correspondence need independent verification.

The new MolSys keeps requests such as the force field and cutoff. A
`StructuralAttributeDropWarning` identifies any discarded atom table,
charge or type assignment reports, working particle table and saved
parameter sets. Reparameterize the rebuilt system before evaluating its
energy. A request is independent of the model used during repair.

If you pass a MolSys and a separate native mechanics object or dictionary,
keep both returned items. Each retains its own settings, including an
explicit `False`. Returning a versioned dictionary preserves its format.
Use the [two-input example](../../../cookbook/delivering_coordinates.md#checking-mechanical-data-after-a-rebuild)
to trace a request to its source.

With one MolSys and OpenMM, inspect `report["dropped_mechanical_attributes"]` in the
{ref}`pH placement <Tutorial_Add_missing_hydrogens>`. If you need the
original graph, {ref}`project the generated positions <Tutorial_Apply_Hydrogen_Addition>`
onto a copy of the original MolSys. An empty projection preserves the
whole model. Attaching any hydrogen changes the atom inventory.

(Solvation_Mechanics)=
## Checking a model after adding solvent

An explicit solvent box needs parameters for the whole inventory. When
you {ref}`solvate a native MolSys <Tutorial_Solvate>` and keep the output
native, keep the dry source too. Its atom and particle tables, assignment
reports and saved sets remain there. The new system retains independent
requests, including the force field. It excludes implicit solvent,
its screening and dielectric settings and any stored water request that
conflicts with the builder. A warning lists exclusions. The builder's
water template alone does not assign a force field to the new system.

For example, a stored OBC2 request must not select an implicit model
on the hydrated system. Its salt concentration does not request ions
in the box. Set the added salt with `ionic_strength`. Verify the resulting
composition, charge and water model before calculating an energy.

With complementary inputs, request `to_form="molsysmt.MolSys"` to collect
the independent settings in one object. The last populated input for
each setting wins. If you request `openmm.Modeller` or `molsysmt.Topology`,
the warning also lists the native requests that the output cannot hold.
A force field can participate in building the box even when its name
does not survive the export. Inspect the builder's `solvation` record.

## Updating parameters

```python
from molsysmt.native import MolecularMechanics

settings = MolecularMechanics()
other = settings.set_parameters(
    return_non_processed=True, forcefield="AMBER14", water_model="TIP3P",
    rigid_water=True, cutoff_distance="10 angstroms", platform="CPU",
)
assert other == {"platform": "CPU"}
assert settings.get_openmm_forcefield_names() == ["amber14-all.xml", "amber14/tip3p.xml"]
```

`set_parameters` checks all recognized fields before applying any of them.
It matches names without case sensitivity and rejects duplicate spellings.
Unknown options remain unapplied. Request `return_non_processed=True` and
inspect the result when forwarding mixed options. A supplied `None` clears
a field. Use a single text label per model, booleans for flags and explicit
units for physical settings. Lengths use nm, hydrogen mass uses Da, salt
concentration uses mol/L and inverse screening length uses nm⁻¹.

Supply one entry per atom in positional order. In a standalone container
the first vector establishes the table size. For a selection on a parent
MolSys use {func}`molsysmt.set` with its atom axis. A manual update to
`partial_charge` or `atom_ff_type` clears that column's assignment report.
The legacy mechanics field `formal_charge` leaves ChemicalStates unchanged.
With `return_recorda=True`, the second result records the fields updated,
fields cleared, invalidated reports and the number of unprocessed keys.

---

## Internal Attributes

Per-atom parameters share the row axis of the `atoms_ff` table. Scalar settings
are separate attributes:

| Attribute | Data Type | Description |
| :--- | :--- | :--- |
| **`forcefield`** | String or `None` | Declared solute parameterization request; a label does not prove completed assignment. |
| **`implicit_solvent`** | String or `None` | Requested physical solvent variant, for example `'OBC1'` or `'OBC2'`, independently of the solute field. |
| **`water_model`** | String or `None` | Explicit-water model request, separate from implicit solvation. |
| **`constraints`** | String or `None` | Stored policy such as `'hbonds'` or `'none'`; container `None` leaves it unset. |
| **`partial_charge`** | Numerical column | Partial atomic charges for each atom `(n_atoms,)` in elementary charge `e`. |
| **`formal_charge`** | Legacy integer column | Optional independent values in elementary charge `e`. The parent queries its chemical state. |
| **`atom_ff_type`** | Label column | Prepared force-field or parameter typing labels on the same atom axis. |
| **`partial_charge_assignment`**, **`atom_type_assignment`** | Optional reports | Original named-model provenance, cleared when the corresponding property is replaced. |
| **`non_bonded_method`** | String | Non-bonded interaction method (e.g. `'PME'`, `'NoCutoff'`). |

Physical model names and settings belong here; engine classes, force-field XML
files and device objects do not. Engine selection belongs to the executing
operation or requested external form. Adapters translate supported choices and
refuse incompatible ones. Current conversion reads supported stored mechanics
settings before fallback defaults. An explicit keyword wins, including
`implicit_solvent=None` to override a stored model without editing this domain.
Construction rejects two nonempty explicitly requested solvent families. An
implicit model suppresses a conflicting global water default, without changing
the source. Clear a stored implicit model explicitly before requesting water.
For constraints, store `'none'` to retain an explicit no-constraints request;
an unset container field uses the operation's default. An explicit conversion
keyword `constraints=None` requests no constraints for that call.

Use `msm.get(molsys, constraints=True)` to inspect that stored policy. The
Boolean is a reader flag: False omits the attribute; a missing stored setting
returns None. The same flags apply to other scalar mechanics settings, including
unit-bearing parameters and settings whose stored values are themselves Boolean.
Reads do not construct a physical model, fill operation defaults or certify
engine support. These queries work on MolSys, MolecularMechanics and
MolecularMechanicsDict; native `molsys.get(...)` shares the contract on MolSys.

OBC1 and OBC2 denote distinct mathematical variants. OpenMM currently executes
its standard OBC recipes; a stored label or tuning parameter does not certify
engine support or completed parameterization. Its dielectric/screening tuning
fields are not yet independently forwarded by the converter. Consult
{ref}`supported mechanics <user-foundations-support-molecular-mechanics>` for
the effective recipe and its limits. The optional Ackredit capture records
the actual constructed variant and executed engine/version; reading saved
OpenMM XML performs no new calculation and does not reconstruct that separate
bibliography.

Within one application-owned Ackredit session, implicit-model construction and
OpenMM solvation with native ion replacement share a software reference for
the OpenMM version actually used. Each operation retains its own contextual
use; solvation does not inherit the implicit-model paper. The native-ion
preparation history keeps its detached solvation reference even without
Ackredit. These records do not qualify a complete simulation protocol.
---

## Invariants and Performance

Stored `partial_charge` queries return detached float64 arrays in elementary
charge. For a partly populated column, `pandas.NA`, `None` and `NaN` become
`numpy.nan`; an absent or entirely missing column returns `None`. Explicit
indices retain their order and repetitions, including an empty array for an
empty selection of a partly populated column. Reading does not replace missing
charges, edit the stored nullable dtype, or certify assignment completeness.


`mechanics.copy()`, Python copies and enclosing `MolSys` copies preserve stored parameters, producer
reports and supported extension state through the same copy memo, without
running a constructor or legacy restoration. Mutable mechanics data remain
independent. This does not add mechanics persistence to H5MSM 0.5.

- Native charge values use elementary charge independently of the session's unit
  policy. {func}`molsysmt.build.assign_partial_charges` does not require a charge
  presentation standard and preserves the caller's policy. The quantity-returning
  {func}`molsysmt.physchem.get_partial_charges` requires that standard.
  Use public atom attributes for atom masses in Da. The optional mechanical
  particle masses belong to a different axis and may reflect mass repartitioning.
- Merging concatenates prepared columns in input and selected atom order.
  Columns missing from a contributing input are cleared with a warning. Empty
  selections contribute nothing. Scalar settings come from the first input.
- Combining inputs or selecting atoms invalidates named assignment reports with
  a warning: the original reports do not describe the combined atom graph.
  A single full input retains detached reports. Input data are not modified.

---

## API Documentation

Use {func}`molsysmt.basic.convert` for conversion and the
{doc}`form tools reference </api/form/api_form>` for form discovery and capabilities.


## Legacy Translation

`molsys.molecular_mechanics.get_openmm_System_parameters()` returns an
engine-specific keyword dictionary; it does not execute a model. The native
class can also be imported from `molsysmt.native`. Constraint translation is
shared with the public OpenMM conversion: `None`/`none`, `hbonds`, `all bonds`
and `h angles` accept underscores, spaces and hyphens. In particular,
`all_bonds` selects **all bonds**, rather than only bonds involving hydrogen.
Unknown policies are rejected. The method supports the standard keyword-only
`skip_digestion` validation control and diagnoses an unavailable optional engine.

This legacy dictionary is not a generic constructor recipe. Individual OpenMM
constructors accept different keyword sets, and returning a value does not prove
that a physical model consumed it. Prefer the public conversion and evaluation
tools with their documented capability/refusal contracts. The broader requested-
versus-effective contract is available through
{func}`molsysmt.molecular_mechanics.get_model_recipe`. This separate query reads
compiled settings without a Context, records origins and refuses unsupported
requests. It does not add independent dielectric/screening tuning. Supplied
parameterized models retain unknown construction provenance.

For dry AMBER files with known particle correspondence, use
{func}`molsysmt.third_party.openmm.amber.import_amber_model`. This operation takes the particle parameters from the
`.prmtop` and checks mapped identity and connectivity against the state
assigned to the carrier structures. It returns an engine model with an
effective-parameter report. The inheritance comparison checks the compiled
particle and nonbonded terms and the ordered bonded definitions retained by
each partner. See {ref}`Mapped AMBER import <Tutorial_Import_Amber_Model>`.

A dry complex can supply two partner parameter files through
{func}`molsysmt.third_party.openmm.amber.derive_amber_partner_models`.
Each model has its own carrier-to-particle map. The independent
{func}`molsysmt.third_party.openmm.amber.get_amber_polar_model` result
keeps this correspondence and removes the ACE surface energy. Retain
the AMBER files and the effective model reports alongside the carrier.
H5MSM stores the molecular data used for the evaluation.

{func}`molsysmt.third_party.openmm.amber.build_solvated_amber_model` creates a
separate periodic OpenMM System with explicit water. The dry carrier,
dry import and solvated model have distinct roles. Keep all three for
{func}`molsysmt.third_party.openmm.amber.verify_solvated_amber_model`. Its
verification covers the initial box and the inherited solute parameters.
The coordinates and atom table alone cannot certify that inheritance.
Keep the original prmtop available through verification. A dry model can
preserve pair-specific interactions in a table that the periodic profile
cannot represent.
See {ref}`the explicit profile <Tutorial_Build_Solvated_Amber_Model>`.

A {ref}`solvent-only minimization <Tutorial_Relax_Amber_Solvent>` returns
a new pose on the wet atom axis. The original dry mapping still identifies
the fixed solute. The temporary zero masses and omitted solute constraints
belong only to the working OpenMM System. They leave native parameters and
the original periodic System unchanged.

One imported OBC2/ACE model can receive multiple poses. A full particle
bijection supports L-BFGS on a single native structure. A partner may
cover fewer atoms for {func}`molsysmt.third_party.openmm.amber.export_amber_coordinates`.
That operation returns the coordinates decoded from the new file in
particle order. Save the map with the file to recover carrier indices.

## Verifying parameterization

A prepared native MolSys and its exported System supply different
evidence. The native carrier binds the selected chemistry, atom labels,
source coordinates and structure association. The exported System binds
the actual engine parameters. During {ref}`local minimization <Tutorial_Local_Parameterization_Check>`,
a precursor missing the added hydrogens supports only a partial check.
Preserve the prepared carrier and original construction report for
full verification.

## Observing minimization

The {ref}`OpenMM L-BFGS minimizer <Tutorial_Potential_energy_minimization>`
can return a bounded set of intermediate coordinates from a live Context.
Select OpenMM particle indices through the model's verified atom map.
These are raw optimizer observations without a physical time axis. The
minimizer reports the final state separately because constraints can change
the published positions after the last callback.
