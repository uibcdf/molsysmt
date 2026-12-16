(user-foundations-support-molecular-mechanics)=
# Molecular Mechanics Data

MolSysMT standardizes molecular mechanics forcefields, implicit solvent models, non-bonded interaction parameters, and constraint options across simulation engines.

An OpenMM System declares particles, constraints and force definitions.
The active Context carries the current positions, box and global parameters.
Two measurements with identical System XML can therefore give different
results. A change to a force definition can also leave an existing Context
using its previous parameters. Keep the model and the state used for the
measurement together. The {ref}`Recorda example <Cookbook_Permuting_Export_Order>`
shows how to compare the available evidence.

Fixed-environment minimization uses a verified physical model and an explicit
mobile atom selection. A harmonic restraint contributes a potential energy
term and permits displacement. Zero mass holds a particle fixed for the
supported unconstrained OpenMM minimization profile.
[Fixed-environment minimization](../../tools/molecular_mechanics/local_energy_minimization.md)

A periodic torsion restraint adds a bounded energy term for each ordered
quartet. Its amplitude has units of kJ/mol and its signed target is an angle.
Periodic spatial images are a separate choice. A temporary restraint changes
the energy being minimized. Evaluate the final geometry in a clean physical
model to measure the original potential.

---

## Saved working values

`msm.get(system, n_parameter_sets=True)` counts all saved sets, including
those whose original chemistry has changed. This count is read-only.
The editable settings remain separate from saved copies. See
{ref}`user-foundations-native-world-classes-molsysmt-molecularmechanics`
for selection, verification and storage.

## Forcefields and Water Models

Recognized forcefield architectures, explicit water models, and atom-level parameter attributes:

| Attribute / Property | Scope / Options | Description | Canonical Unit |
| :--- | :--- | :--- | :--- |
| **`forcefield`** | AMBER14, CHARMM36, OpenFF, GROMOS, OPLS-AA | Force field parameter definition string or object. | N/A |
| **`water_model`** | TIP3P, TIP4P, TIP4P-Ew, TIP5P, SPC, SPC/E, OPC | Explicit solvent model specification. | N/A |
| **`atom_ff_type`** | Atom | Forcefield-assigned atom type name. | N/A |
| **`partial_charge`** | Atom | Fractional atomic point charge. | `elementary_charge` (`e`) |

Model vocabularies do not imply that every engine supports every combination.
Engine-specific resource mappings are metadata: ordered XML or leaprc names,
returned as independent lists. Editing a returned list does not change later
parameterizations or another caller's resources. These names have no physical
units. Inspecting them requires neither an installed engine nor installed
parameter files; construction and scientific model configuration are separate
steps. A stored model request does not certify completed parameterization.

The solute force field, solvation model and execution engine are separate
choices. `OBC1` and `OBC2` identify the two Onufriev-Bashford-Case variants,
corresponding to Amber `igb=2` and `igb=5`. The current OpenMM adapter supports
them for its seven registered AMBER solute fields and uses the engine's
standard model definitions. A future engine translates the same physical
choices within its own adapter or refuses unsupported combinations. OpenMM
resources and force classes are not part of the native mechanics model.

Execution properties belong to a particular engine context. When constructing
an OpenMM Context, use `platform` to choose the engine platform and
`platform_properties` for its per-context settings. Read the effective
properties from the returned platform.

---

## Non-Bonded and Continuum Solvent Settings

Cutoff parameters, electrostatics algorithms, and continuum dielectric properties:

| Attribute / Property | Scope / Options | Description | Canonical Unit |
| :--- | :--- | :--- | :--- |
| **`non_bonded_method`** | `NoCutoff`, `CutoffNonPeriodic`, `CutoffPeriodic`, `PME`, `LJPME` | Non-bonded interaction algorithm. | N/A |
| **`cutoff_distance`** | Real positive quantity | Direct-space non-bonded interaction cutoff. | `nanometer` (`nm`) |
| **`reaction_field_dielectric`** | Positive finite real, mapped OpenMM construction only | Relative permittivity beyond the electrostatic cutoff. Independent of solute dielectric and incompatible with implicit solvent in this builder. | Dimensionless |
| **`switch_distance`** | Real positive quantity | Distance at which non-bonded switching function begins. | `nanometer` (`nm`) |
| **`implicit_solvent`** | `None`, `OBC1`, `OBC2`, subject to engine support | Requested continuum solvent variant; `None` requests no implicit model. | N/A |
| **`salt_concentration`** | Real positive quantity | Ionic strength for Debye-Hückel / Generalized Born screening. | `molar` (`M`) |
| **`solute_dielectric`** | Real positive scalar | Relative dielectric permittivity inside the solute cavity (solute dielectric). | N/A |
| **`solvent_dielectric`** | Real positive scalar | Relative dielectric permittivity of bulk solvent (solvent dielectric). | N/A |
| **`dispersion_correction`** | Boolean | Analytical long-range dispersion correction for energy and pressure. | N/A |
| **`ewald_error_tolerance`** | Real positive scalar | Target relative error tolerance for PME / Ewald direct-space sum. | N/A |

For the current OpenMM OBC adapters, the executed recipe uses mbondi2 radii,
the ACE surface term, solute/solvent dielectric constants 1/78.5 and zero salt
screening, as supplied by OpenMM's standard XML definitions. The converter does
not expose independent dielectric/screening/cutoff controls; storing such fields
in the experimental mechanics container does not establish support for applying
them. Public model construction now refuses these nonempty unsupported requests
with named-field diagnostics. The model-recipe query distinguishes requested
controls/defaults from compiled settings, without constructing a Context.
Per-atom mechanics overrides, rigid-water/flexible-constraint controls and
hydrogen mass repartitioning also refuse until a supported adapter consumes them. OBC construction admits no cutoff, a nonperiodic cutoff or a periodic
cutoff; it refuses PME, Ewald and LJPME. An absent OBC nonbonded setting uses
no cutoff even when a cell is available.

See the [OpenMM model definitions](https://docs.openmm.org/latest/userguide/application/02_running_sims.html#implicit-solvent)
and [Onufriev, Bashford and Case (2004)](https://doi.org/10.1002/prot.20033).
The scientific variant and the engine actually executing it have distinct
attribution roles. Metadata lookup alone records no scientific execution.

An interaction-energy decomposition describes the configured physical model
at one configuration. Two atom sets must be disjoint between the axes; lists
of sets define ordered matrix rows and columns. Empty sets have zero energy
with units. Repeated partitions and shared atoms within an axis are separate
entries, so adding them may double count contributions. Units follow the active
quantity policy. Standard non-bonded force contributions do not include an
implicit-solvent or arbitrary custom force and are not binding free energies.

---

## Constraints and Integration Parameters

Geometric constraints, rigid water settings, and mass repartitioning:

| Attribute / Property | Scope / Options | Description | Canonical Unit |
| :--- | :--- | :--- | :--- |
| **`constraints`** | `None`, `HBonds`, `AllBonds`, `HAngles` | Geometric distance constraint policy. | N/A |
| **`flexible_constraints`** | Boolean | Policy allowing constrained bonds to vibrate harmonically. | N/A |
| **`rigid_water`** | Boolean | Enforces rigid geometry on tri-atomic water molecules. | N/A |
| **`hydrogen_mass`** | Real positive quantity | Mass repartitioning value assigned to hydrogen atoms for integration stability. | `dalton` (`Da`) |

The execution platform is an engine-owned choice, separate from these physical
parameters. General mechanics validation checks its name format; the selected
adapter resolves supported names and registration. OpenMM admits exact names
such as `Reference`, `CPU`, `CUDA` and `OpenCL`, plus installed plugin names.
Discovery reports registration, which does not certify that a driver/device can
initialize a calculation. Unknown names, known unregistered platforms, missing
engines and subsequent initialization failures have separate diagnostics.

The `platform` argument selects newly constructed contexts. Existing engine
Context/Simulation inputs retain their actual platform; the argument does not
migrate them. A failed explicit request does not choose another platform. The
Reference implementation can be used for small numerical checks against other
platforms, with tolerances reflecting their precision and settings. See the
[engine's platform documentation](https://docs.openmm.org/latest/userguide/library/04_platform_specifics.html).

A live OpenMM Context carries active parameters and periodic box vectors that can
differ from the System defaults. Per-force energy queries on that Context use its
active state and require distinct force groups. A non-bonded force can own both a
direct and a reciprocal group. See the
{ref}`potential energy tutorial <Tutorial_Get_potential_energy>` for details.

Coordinate optimization is distinct from model preparation and dynamics.
It requires appropriate chemistry, spatial assembly and force-field parameters.
An independent native result must be retained for later analysis; an explicit
in-place operation edits the source and returns no replacement system. A local
energy decrease does not establish the nearest/global minimum, equilibrium,
binding free energy or thermodynamic stability. Energy comparisons must retain
the same physical model, constraints and unit convention.

For constrained minimization, optimizer history describes the local penalty
objective and can show when the penalty strength changes. The final distance
error describes the projected output structure and can be much smaller than
the error at the last optimizer callback.

A live dynamics interval uses the integrator, state and parameters of the
existing simulation. A thermal velocity draw changes its initial velocities.
Its seed and the stochastic integrator's seed control separate operations.
An endpoint snapshot retains the engine's particle order. To transfer it to a
native model, carry forward the preparation atom map and the assigned state.

Independent work on a live engine object requires a supported copy operation
before optimization. Existing OpenMM Context/Simulation copy adapters are
currently unsupported, so such requests fail without changing the source; an
explicit output form or composite input does not bypass that check. A captured
State contains selected observations, not the complete runtime/model. Deliberate
engine in-place work retains the original model/platform and its distinct
mutation semantics.

OpenMM can store several initialized forces in one force group. Reading a
selected group gives the combined energy of its assigned terms and uses
the live coordinates, box and parameters.

Atomic potential forces are the negative spatial gradient of the declared
potential, normally expressed in kJ/(mol*nm). Selecting atoms filters the force
result while retaining the complete physical environment. These forces exclude
constraint reactions and do not imply that coordinates were minimized or
integrated. A model request stored in the native domain is not a parameterized
engine model: appropriate chemistry and supported construction settings are
still required. Different chemical states need an explicitly compatible model.
Periodic forces use each structure's row-vector box and the potential's chosen
nonbonded method. Coordinate blocks can be bounded while the full force result
remains resident; engine memory is a separate cost. See the
{ref}`force tutorial <Tutorial_Get_forces>` for supported forms and output axes.
