(Tutorial_Local_energy_minimization)=
# Minimize a selection with fixed surroundings

Give {func}`molsysmt.molecular_mechanics.potential_energy_minimization` a
single prepared native structure and declare its mobile atoms. Use a physical
recipe or pass a prepared OpenMM model with its coordinates and atom map.
The first local profile supports unconstrained OpenMM systems without
virtual sites. A known preparation map can connect the native source to a
permuted particle axis. A model prepared after adding hydrogens can also
retain the correspondence to the precursor. The minimizer verifies the
matching map on the supplied source. The context uses the model's box.

```python
import molsysmt as msm

source = msm.convert(
    msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"], structure_indices=0,
)
result = msm.molecular_mechanics.potential_energy_minimization(
    source,
    mobile_selection=[0, 1],
    recipe={"forcefield": "AMBER14", "constraints": None, "rigid_water": False},
    max_iterations=25,
    return_report=True,
)
print(result["report"]["stop_reason"], result["report"]["force_rms"])
```

With a recipe, supported settings on the input apply unless explicitly
overridden. The minimizer raises an error for stored settings it cannot
apply. A named recipe assigns fresh parameters. A supplied model carries
its own parameters. Both choices warn about unused `partial_charge`,
`atom_ff_type` and `particle_parameters` on the current MolSys. The
warning also appears without a report or journal. With `return_report=True`,
inspect `result["report"]["model_selection"]` for the source, control
origins and unused fields. See {ref}`Mechanical_Stored_Assignments`.

Supply a selection expression, explicit source atom indices or a
complete boolean selection. Pass `mobile_selection="all"` with
`prepared_model=model` to minimize all prepared atoms using the mapped
profile. The returned MolSys already uses the original atom order. Apply
the forward map yourself only to data read directly in particle order.
See {ref}`Cookbook_Permuting_Export_Order`.

The unconstrained local report measures force RMS over the mobile Cartesian components
in kJ/(mol·nm). An iteration budget and the force acceptance threshold
describe separate properties. Compare the reported energies, keep the atom
map and measure the geometry again before accepting a reconstructed region.

The lower-level `third_party.openmm.build_system_with_fixed_particles`
copies an OpenMM System and sets the selected masses to zero. For supported
centroid terms it preserves the original mass weights in the copy. A
harmonic pin has finite stiffness and can move under an opposing force.

(Tutorial_Local_Parameterization_Check)=
## Checking a prepared model

A particle mass or charge can change while every atom name and position
stays the same. For a model from
{func}`molsysmt.third_party.openmm.build_parameterized_system`, local
L-BFGS and FIRE compare the available construction evidence before
creating the working System. A changed digest or an invalid identity
record stops the operation before coordinate writeback.

Read `result["report"]["parameterization_check"]` to find the selected
map, the observed SHA-256 values and any unchecked fields.
Its separate `stored_parameters` comparison can report `changed=True`
while the model remains verified. For example, editing a stored partial
charge leaves the template parameters in the supplied System unchanged.
Editing a chemical formal charge changes the state used for verification.
When only a precursor is available, the comparison is `None`.

| Input | Status | What you can establish |
| --- | --- | --- |
| Prepared MolSys on `atom_map` | `verified` | Agreement with all nine construction digests, including native chemistry, source positions and selected scope. |
| Earlier carrier on `source_atom_map` | `partial` | Agreement for the six export digests, including positions of generated particles. The prepared carrier is missing. |
| Legacy builder result without an identity entry | `unevaluated` | The map and coordinate checks still run. Rebuild with the trusted recipe to obtain construction evidence. |

For example, a structure before hydrogen addition cannot establish the
chemical assignments of the hydrogenated source. The local operation
checks the retained atom correspondence and the exported model. Keep the
original hydrogen addition map separately. It lies outside the builder's
immediate identity. For a complete check use the prepared structure as
shown in {ref}`the cookbook <Cookbook_Check_Local_Parameterization>`.

Keep the trusted record separately. A replacement of both a model and
its record can escape comparison. A custom explicitly mapped System
without a builder record has its own correspondence checks and receives
no builder verification claim.

## Minimizing an imported AMBER complex

For a nonperiodic MolSys with one structure, pass the full OBC2/ACE
{ref}`AMBER import <Tutorial_Import_Amber_Model>` directly. Include every
carrier atom exactly once in the particle map and keep the source topology
readable. Select mobile atoms on the carrier. The input coordinates may
change between calls. Each call verifies the parameterization independently.

```python
mm = msm.molecular_mechanics
model = mm.import_amber_model(source, "complex.prmtop", complex_map)
result = mm.potential_energy_minimization(
    source, prepared_model=model, method="L-BFGS",
    mobile_selection='atom_type == "H"', platform="CPU",
    platform_properties={"Threads": "1"},
    force_tolerance="10 kJ/(mol*nm)", max_iterations=120,
    return_report=True,
)
report = result["report"]
print(report["stop_reason"], report["force_rms"], report["converged"])
```

Here `source` and `complex_map` belong to the same prepared complex.
The default returns a copy in carrier order. Inspect `mobile_atom_indices`,
`fixed_atom_indices` and the corresponding particle indices separately.
The `parameterization` entry retains the import report. A partner covering
only part of the carrier can supply coordinates for an energy evaluation.
Minimization on this route requires the complete complex.

(Tutorial_Relax_Amber_Solvent)=
## Relaxing only the added solvent

Start from the {ref}`initial periodic model <Tutorial_Build_Solvated_Amber_Model>`.
Keep the original dry carrier `molsys`, its complete AMBER import `dry` and
the readable topology file. Pass the original wet MolSys and the entire
construction result `periodic`. MolSysMT repeats verification before it
creates a working System. A changed pose fails this check.

```python
mm = msm.molecular_mechanics
trial, operation = mm.potential_energy_minimization(
    periodic["molecular_system"],
    prepared_model=periodic,
    model_inputs={"molecular_system": molsys, "prepared_model": dry},
    mobile_selection=periodic["atom_map"]["generated_output_atom_indices"],
    method="L-BFGS", platform="CPU", platform_properties={"Threads": "1"},
    max_iterations=1, return_report=True, return_recorda=True,
)
report = trial["report"]
details = report["solvent_relaxation"]
print(report["stop_reason"], report["iterations"], report["converged"])
print(details["initial_max_fixed_deviation_nm"], details["max_solute_displacement_nm"])
print(report["final_constraint_error"], details["relative_constraint_tolerance"])
```

Select every generated water and chloride particle together. All original
solute atoms, including the ligand, stay fixed. This profile requires a
positive iteration budget, a report and an independent output. One iteration
is a control for the procedure. Check the stopping reason, forces and
geometry before making any decision about the returned pose.

A solute hydrogen distance may already differ from its target. Projecting
that distance could move the solute. The working copy sets solute masses
to zero and omits only fixed–fixed constraints. It retains rigid water
distances, PME, the box and the full set of exceptions. A constraint that
crosses the boundary stops the operation. The general fixed-particle builder
continues to require an unconstrained input.

The last reported objective gradient includes distance penalties. Its
RMS uses all Cartesian components, including zeros at fixed particles.
The effective `force_tolerance` scales the requested threshold by the
square root of the mobile fraction. Without a callback, `force_rms` and
`converged` are both `None`. The final relative constraint error covers
the retained water distances. The separate
`final_mobile_physical_force_rms_kj_mol_nm` in `details` measures the
physical forces after projection, including components along constrained
directions.

The returned MolSys uses wet particle order. The immediate `atom_map`
relates this order to the engine. Use `dry_atom_map` to
{ref}`check the fixed solute <Cookbook_Check_Fixed_Solute>`. Keep the
initial model intact. The derived pose has its own coordinate digest in
the report and Recorda operation.

## Trying experimental FIRE

L-BFGS remains the default. To try the
[FIRE method](https://doi.org/10.1103/PhysRevLett.97.170201), pass a native
MolSys with one structure. MolSysMT runs velocity Verlet and uses OpenMM
to evaluate the energy and forces. It starts with zero velocities and
moves all source atoms unless you supply `mobile_selection`. You can give
a prepared model or a recipe. Without either, FIRE uses supported stored
controls and falls back to the configured force field. The model must
have no constraints or virtual sites.

```python
import molsysmt as msm

source = msm.convert(
    msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"], structure_indices=0,
)
trial = msm.molecular_mechanics.potential_energy_minimization(
    source, method="FIRE", platform="Reference", force_tolerance="10 kJ/(mol*nm)",
    max_iterations=1000, return_report=True, history_stride=10,
)
info = trial["report"]
print(info["stop_reason"], info["force_rms"], info["rejected_steps"])
```

Each attempt counts, including a rejected displacement over 0.005 nm
per atom, an energy increase or a nonfinite trial. A rejected attempt
retains the last accepted coordinates, clears the temporary velocities
and halves the step size. The report gives the settings and the sampled
history of retained energies. A zero budget selects 1000 attempts for
FIRE. Only `force_tolerance` means the mobile force RMS met the target.
An `iteration_budget` or `step_underflow` stop above tolerance returns a
partial endpoint only with `return_report=True`. This includes in-place
updates. Otherwise the call raises before writeback. Use a copy for
comparison and check geometry, stereochemistry and contacts separately.
