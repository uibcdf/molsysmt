# OpenMM

MolSysMT provides zero-friction interoperability bridges, custom simulation forces, hardware platform diagnostics, and specialized trajectory reporters for the OpenMM molecular dynamics engine.

(Tutorial_Get_water_constraints)=
## Inspecting water constraints in a supplied System

Use {func}`molsysmt.third_party.openmm.get_water_constraints` to check which
O–H and H–H distances the model constrains and whether an explicit harmonic
H–O–H term remains. Pass the topology used to create the System, with the
same particle order and all virtual sites. The caller supplies this
correspondence. The function checks the particle count, which cannot
establish identity on its own. No Context, coordinates or dynamics are needed.

```python
report, view = msm.third_party.openmm.get_water_constraints(
    system, reader.topology, constraints="hbonds", rigid_water=True,
    return_recorda=True,
)
print(report["requested"])
print(report["effective"]["distance_counts"])
print(report["effective"]["angle_counts"])
```

Here `reader` is the OpenMM reader that produced `system` with
`constraints=app.HBonds` and `rigidWater=True`. Omit those two keywords
when the request is unknown. The string `"none"` declares an explicit
request to disable the general constraint policy. Neither keyword modifies
the model. See the {ref}`worked comparison <cookbook-water-constraints>`.

The report keeps each candidate in `groups` on the original zero-based
group and particle axes. Water names come from MolSysMT's water inventory.
An unrecognized OHH group or a named water with an unsupported composition
gets an explicit reason. The two real hydrogens are ordered by particle
index. Virtual extra sites stay in `particle_indices` and are excluded from
the three distances. Inspect `ohh_particle_indices`, `oh_nm`, `hh_nm` and
`harmonic_angles` for the individual targets. A missing constraint has
distance `None`. The angles use radians and kJ/(mol rad²).

| Field | Interpretation |
| --- | --- |
| `distance_class` | `three_distances`, `two_oh`, `none`, `other` or `unknown` |
| `angle_class` | `harmonic` for a positive harmonic constant, `zero_strength`, `absent` or `unknown` |
| `effective` | Counts for each class. A heterogeneous population has the summary class `mixed`. |
| `status` | `evaluated`, `partial` for incomplete coverage, or `unevaluated` when no OHH triplet could be assessed |

Angle inspection covers direct OpenMM `HarmonicAngleForce` terms.
Custom angle, compound bond and collective variable forces are reported
as unassessed. Other interactions may affect the angle. Use the diagnosis
to inspect the model. It does not choose a time step or change stored
preparation history. Recorda captures the request, counts, a bounded
example per observed combination and hashes for the System and group rows.

```python
import recorda

operation = recorda.inspect_operation(view.journal_path, view.operation_id)
saved = operation.operations[0]["outputs"]["water_constraints"]
assert saved["groups_sha256"] == report["groups_sha256"]
```

## Working with mapped AMBER models

If you have a dry AMBER topology and a particle map, start with
{func}`molsysmt.third_party.openmm.amber.import_amber_model`. The carrier
supplies the chemical state and coordinates. The topology supplies the
parameters for the OpenMM OBC2/ACE model.

Use the {ref}`mapped AMBER tutorial <Tutorial_Import_Amber_Model>` to
check parameter inheritance, derive partners, isolate polar GB or export
coordinates in particle order. For a periodic model, build and verify
the initial solvated system before moving any particles. Keep the dry
carrier, topology and maps for those checks.

Use `msm.molecular_mechanics` for energy, force and minimization calls.
If your input is prepared chemistry and XML templates, use the builder
below.

## Building a mapped model from prepared chemistry

Use {func}`molsysmt.third_party.openmm.build_parameterized_system` when a
prepared native MolSys needs an explicit OpenMM template for a group. Supply
the group's positional index and the required template name. For example, the
CHARMM36 resources shipped with OpenMM include the CGenFF `BENZ` template for
benzene. The input must already contain all 12 ligand atoms and their bonds,
and the receptor must match the same force-field recipe.

```python
model = msm.third_party.openmm.build_parameterized_system(
    molsys, {benzene_group_index: "BENZ"}, forcefield="CHARMM36",
    chemical_state="structure",
)
context = msm.convert(
    model["system"], to_form="openmm.Context",
    coordinates=model["coordinates"], platform="Reference",
)
```

You can supply compatible XML files through `parameter_files` and choose a
registered solvent model. The report records the selected state and structure,
template names, force-field resources and OpenMM version. Its `atom_map`
connects prepared atom indices to particles. Compose it with the maps from
earlier preparation to locate observed atoms and identify additions.

The builder uses its arguments and template defaults. It warns about
existing working atom or particle parameters and lists their names in
`model["report"]["unused_stored_parameters"]`. Stored assignments remain
on the MolSys. To inherit supported settings when assigning new parameters,
use an explicit recipe for {ref}`Tutorial_Local_energy_minimization`.

(Tutorial_OpenMM_Softcore)=
### Varying interactions between two atom sets

Use this experimental control to change ordinary direct-space interactions
between two disjoint selections. Start with the native atoms supplied to
{func}`molsysmt.third_party.openmm.build_parameterized_system`. Keep the
original model for endpoint comparisons.

```python
import molsysmt as msm
import openmm as mm
from openmm import unit

api = msm.third_party.openmm
source = msm.build.build_peptide("AceAlaNme", engine="MolSysMT")
model = api.build_parameterized_system(source, {})
pair = api.build_softcore_system(source, model, [0], [10])
context = mm.Context(pair["system"], mm.VerletIntegrator(0.001),
                     mm.Platform.getPlatformByName("Reference"))
xyz = msm.pyunitwizard.get_value(pair["coordinates"], to_unit="nm")[0]
context.setPositions(xyz * unit.nanometer)
controls = api.set_softcore_coupling(context, pair, sterics=0.5, electrostatics=0.2)
saved = context.getState(getParameters=True, getPositions=True)
api.set_softcore_coupling(context, pair, sterics=1.0, electrostatics=1.0)
context.setState(saved)
assert context.getParameter(pair["report"]["sterics_parameter"]) == 0.5
```

{func}`molsysmt.third_party.openmm.build_softcore_system` verifies the
original model, retains the particle map and creates an independent System.
Both strengths default to one. {func}`molsysmt.third_party.openmm.set_softcore_coupling`
checks ownership and reads both live values back. Use a separate saved
State to retain active parameters. The construction report holds defaults.

Each ordinary cross term is multiplied by its strength. For sterics use
$r^6 + (1-s)^2 \max(\sigma^6,10^{-12})/2$ in the denominator of
the Lennard-Jones ratio, with distances in nm. For electrostatics replace
the inverse distance by $1/\sqrt{r^2+0.01(1-q)^2}$. With a cutoff, keep
the reaction-field quadratic term and shift the softened potential to zero
at the cutoff. The periodic dispersion correction scales the cross part of
the mean field with the steric strength. It retains volume dependence.
Exceptions stay at their original strengths, including cross 1–4 terms.
Consequently zero strengths do not disconnect two bonded selections.

Only unswitched NoCutoff, CutoffNonPeriodic and CutoffPeriodic are covered.
Periodic dispersion requires OpenMM CustomVolumeForce. PME, Ewald, LJPME,
custom pair overrides, CHARMM force switching, offsets, implicit solvent
and incomplete particle maps are rejected. Avoid exactly coincident sites.
Validate both energy and forces at full strength on the intended platform
before planning a protocol. The controls do not advance time.

(Tutorial_Verify_parameterized_system)=
### Verifying a model before reuse

Keep the original `model["report"]["identity"]` from a trusted build.
Call {func}`molsysmt.third_party.openmm.verify_parameterized_system` on the
same prepared axis before using the model for energy calculations.

```python
import molsysmt as msm

source = msm.build.build_peptide("AceAlaNme")
model = msm.third_party.openmm.build_parameterized_system(source, {})
check = msm.third_party.openmm.verify_parameterized_system(source, model)
assert check["status"] == "verified"
assert check["expected"] == check["observed"]
```

A `mismatch` lists changed fields. An `unevaluated` result means the
check could not establish identity, for example when an older build has
no construction digests. Rebuild from the trusted prepared structure and
recipe in that case. Avoid attaching newly computed digests to an old model.

For replicas, compare `chemistry_sha256` independently of positions.
It covers ordered native atom and group identity, chain membership, the
selected state's graph and chemical assignments. The actual force parameters,
including mechanical charges, belong
to the serialized OpenMM `system_sha256`. The recipe has its own digest.
The scope binds the selected structure and chemical state, their association,
the reference state and the source box. The exported topology and complete
immediate map are checked separately. Earlier preparation maps remain the
responsibility of their producer.

The separate `check["stored_parameters"]` compares the working atom columns
and particle table at construction with those on the current source.
`changed=True` alone leaves the nine construction checks intact. A missing
comparison gives `None`. This comparison excludes settings, assignment
reports and saved alternatives. The mapped builder uses version 2 of the
identity format. Rebuild a model with version 1 evidence from its trusted
inputs before using the new check.

Source and particle coordinates use distinct SHA-256 digests of contiguous
little-endian float64 values in nm. Compare the observed particle
`coordinates_nm_sha256`, `system_sha256` and `atom_map_sha256` directly
with the partition energy report. These checks are exact. Even rounding
during unit conversion can change a digest. Rebuild after intentional
geometry or System parameter changes. A matching record establishes continuity
with the trusted build. It cannot authenticate a jointly replaced model
and record or decide whether a force field is appropriate.

For {ref}`local minimization <Tutorial_Local_Parameterization_Check>`,
give the operation the prepared carrier to check all nine fields.
A precursor can support only a partial comparison.

(Tutorial_OpenMM_particle_transfer)=
### Transferring a complete potential

For a prepared peptide, you can keep the effective parameters independently
of the OpenMM template files. In this experimental workflow,
`build_parameterized_system` applies force-field templates and returns a
model dictionary. Read its parameters with the original prepared MolSys
before changing the construction pose. Then
`build_system_from_particle_parameters` uses the table directly and
returns an `openmm.System` in **particle order**.

```python
import molsysmt as msm

source = msm.build.build_peptide("AceAlaNme")
model = msm.third_party.openmm.build_parameterized_system(
    source, {1: "ALA"}, constraints="hbonds", remove_cm_motion=False,
)
table = msm.third_party.openmm.get_particle_parameters(source, model)
assert len(table["exceptions"]["particle_pairs"]) == 98
assert len(table["harmonic_bonds"]["length"]) == 9
assert len(table["distance_constraints"]["distance"]) == 12
assert source.molecular_mechanics.n_particles is None

system = msm.third_party.openmm.build_system_from_particle_parameters(
    table, non_bonded_method="no cutoff",
)
assert msm.get_form(system) == "openmm.System"
assert system.getNumParticles() == 22
assert system.getNumConstraints() == 12
assert msm.molecular_mechanics.get_degrees_of_freedom(system) == 54
```

The builder warns about the peptide's existing atom types because it uses
the AMBER14 templates. {func}`molsysmt.third_party.openmm.get_particle_parameters`
checks the original construction and reads the compiled terms. It returns
a detached dictionary. {func}`molsysmt.third_party.openmm.build_system_from_particle_parameters`
uses those values directly. You can supply another pose of the same system
in particle order. Keep the original map for interpreting the forces.

The supported model has one direct `NonbondedForce` with Lorentz-Berthelot
mixing and all exceptions. Each of the harmonic bond, harmonic angle and
periodic torsion families can have at most one force object. All forces
use group zero and nonperiodic spatial distances. A torsion can be periodic
in its angle without using periodic images. The bridge keeps repeated
quartets and their orientation. The compiled force supplies no proper or
improper labels, so the imported kind is `unknown`.

In this AMBER14 example, `hbonds` constrains bonds involving hydrogen.
The same peptide with `constraints="none"` has 21 harmonic stretches,
zero constraints and 66 degrees of freedom. Its chemical bonds are the
same in both models. In `table["distance_constraints"]`, read
`particle_indices` and `distance` together to identify the effective pairs
and target lengths in nm. Keep any harmonic term on the same pair.
A constraint between a mobile particle and a fixed one is invalid in OpenMM.

The prepared atom axis includes an entry for every particle. The reader
uses this axis by default. To keep the original atoms, pass the preparation
maps to the builder as `atom_maps`, then supply the original `MolSys` as
`reference_molecular_system` to the reader. Both systems need a single
chemical state. The reader checks the prepared pose, the composed map and
the retained chemistry. You may move the original atoms. Every original
atom must survive preparation. Only unbonded, elementless virtual sites
may be added.

Each original atom maps to a distinct particle. Keep all charges in the
particle table, including the charges on sites with no atom. The bridge
transfers weighted averages of two or three parents, out-of-plane rules
and local coordinate frames. Keep the order of the parents. Symmetry sites
and independent particles without atoms remain outside this route. Supply
`virtual_sites=[]` and `distance_constraints={}` for verified absences.
A missing family leaves coverage unknown and prevents construction.

The reader also accepts a separate OpenMM XML Lennard-Jones 12–6
table when its exclusions match the standard force exceptions and
Lorentz-Berthelot mixing reproduces every coefficient. Here the standard
force has zero particle well depths. The rebuilt System combines both
contributions in one `NonbondedForce`. For an inactive type the table
leaves σ undetermined. The reader retains the standard force's σ with
ε = 0. Check the {ref}`water pair example <Cookbook_OpenMM_virtual_sites>`
for the corresponding Recorda entries. Compare total energies and forces
across this change in force layout. A query restricted to the standard
nonbonded force would omit the original separate Lennard-Jones term.

The reader skips empty custom and CMAP torsion forces without globals.
It rejects active terms in either family, incompatible type pairs,
other forces including the center-of-mass motion remover, nonbonded
offsets, switching and global parameters. The required nonbonded method
belongs to the calculation. A particle table alone cannot select it.

The result preserves the potential, masses, distance targets and site
rules for this scope. Keep the recipe, labels, force names, box and
dynamics protocol separately. The
{ref}`worked example <Cookbook_OpenMM_particle_transfer>` covers explicit
persistence, atom ordering and Recorda readback.

(Tutorial_CHARMM_Force_Switch)=
### Switching CHARMM Lennard-Jones forces

The optional `lennard_jones_switch="charmm_force"` profile uses
`CHARMM36`, `TIP3P` and `PME` with the bundled XML files. Choose both
lengths explicitly, with `0 < switch_distance < cutoff_distance`.
Omitting both switch arguments keeps the force-field defaults. Extra
parameter files and implicit solvent are outside this profile.

For each contribution $C/r^{2n}$, with $n=6$ or $3$ and the sign in $C$,
let $a$ and $b$ be the onset and cutoff. Below $a$, the energy is
$C(r^{-2n}-(ab)^{-n})$. From $a$ to $b$ it is
$C(r^{-n}-b^{-n})^2/(1-(a/b)^n)$. Energy and force vanish at and beyond
$b$. Inside $a$ the energy shift preserves the original force.

The model keeps the pair tables, including NBFIX, and the special 1–4
parameters. Each force retains its own spatial periodicity. Dispersion
and long-range corrections stay off. The standard OpenMM potential switch
also stays off. Read `model["report"]["lennard_jones_switch"]` for the
custom force prescription, lengths in nm, exclusions and special pairs.
Verify the recipe and System together with
{func}`~molsysmt.third_party.openmm.verify_parameterized_system`.
See {ref}`Cookbook_Permuting_Export_Order` for a small example.

### Setting the reaction field

For a mapped system with one standard OpenMM `NonbondedForce`, use
`reaction_field_dielectric` with `CutoffNonPeriodic` or `CutoffPeriodic`.
Supply a positive finite number. The default `None` leaves the force-field
recipe untouched. An explicit request with implicit solvent, a missing or
ambiguous force, or an incompatible electrostatics method fails.

Inspect `model["report"]["reaction_field_dielectric"]`. The fields
`requested`, `effective` and `applicable` distinguish an omitted argument
from a request equal to the default. An inapplicable setting has
`effective=None` even if OpenMM stores a number on the force. On a
compatible model check the value against the nonbonded entry in
{func}`molsysmt.molecular_mechanics.get_model_recipe` before creating
the Context. See {ref}`Cookbook_Permuting_Export_Order`.

## Export prepared atoms in particle order

Pass the complete native MolSys directly, even when hydrogens appear after
the heavy atoms of every group. The builder exports one selected structure.
It preserves the input, group indices, chain indices and the source order
within each group. An already compatible atom axis uses `particle_order="identity"`.
Otherwise `particle_order="group_index"` records a stable permutation into
declared group order using {func}`molsysmt.basic.permute_atoms`.

Use the returned coordinates with the returned OpenMM System. To process
particle data, read `model["report"]["atom_map"]`.

| Map key | Use |
| --- | --- |
| `source_to_output_atom_indices` | Look up the particle for a prepared atom. Index particle data by this vector to recover the prepared order. |
| `output_to_source_atom_indices` | Look up the prepared atom for a particle. Index prepared data by this vector to obtain particle order. |

The builder verifies the atom labels and membership, coordinates and mapped
bond endpoints of the chosen chemical state. A successful direct export has
one particle per prepared atom, an empty `omitted_atom_indices` and a verified
`n_mapped_bonds`. With `atom_maps`, the separate composed `source_atom_map`
can contain absent correspondences from earlier stages. Check for negative
indices before using a composed map to index an array.

Each prepared group must be nonempty and belong to one chain. Groups must
follow the declared chain order to keep both axes intact. An incompatible
inventory raises `StructuralInconsistencyError`. Repair the designated source
membership before retrying. Matching parameters still requires a compatible
force field. See {ref}`Cookbook_Permuting_Export_Order` for a worked example
and {ref}`Tutorial_Local_energy_minimization` for mapped writeback.

## Using a configured integrator

Pass an unbound OpenMM Integrator to `msm.convert(..., to_form="openmm.Context")`
when you need exact settings such as the random seed. OpenMM binds that
instance to the returned context. Each additional context needs a separate
unbound integrator.

```python
from openmm import LangevinMiddleIntegrator, unit

integrator = LangevinMiddleIntegrator(
    300 * unit.kelvin, 1 / unit.picosecond, 2 * unit.femtosecond
)
integrator.setRandomNumberSeed(7)
context = msm.convert(molsys, to_form="openmm.Context", structure_indices=0,
                      integrator=integrator, platform="Reference")
```

With a configured instance, supply temperature, friction and time step to
the OpenMM constructor. MolSysMT's convenience arguments for those settings
go with the named integrator route.

| Section | Description |
| :--- | :--- |
| [Forces](forces/index.md) | Custom external forces, geometric half-space constraints, and harmonic restraints for OpenMM Systems |
| [Platforms](platforms/index.md) | Hardware acceleration platform discovery, device properties, and loading diagnostics |
| [Reporters](reporters/index.md) | In-memory, binary disk, and progress bar trajectory reporters for OpenMM Simulations |

```{eval-rst}
.. toctree::
   :maxdepth: 2
   :hidden:

   forces/index.md
   platforms/index.md
   reporters/index.md
```
