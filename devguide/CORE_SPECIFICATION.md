# MolSysMT Core Technical Specification (v1.0.0)

This document defines the maintained architectural invariants, object models,
and core data structures of MolSysMT. Current code and executable tests remain
the implementation evidence for these rules.

---

## 1. High-Level Layout
The MolSysMT codebase is organized to separate high-level user verbs from low-level performance kernels and form-specific adapters.

```
molsysmt/
  basic/           # Universal Public API (get, set, convert, select, view, info)
  form/            # Adapters for 60+ external forms and files (Lazy Loading)
  native/          # Tier 1 Native Objects (MolSys, Topology, Structures)
  lib/             # Compatibility facade for native Rust kernels
  build/           # System Construction, Repair, and Mutagenesis
  structure/       # Geometric and conformational analysis
  topology/        # Stable inventory and sequence analysis
  chemical_states/ # State-dependent connectivity, components and graph analysis
  physchem/        # Physicochemical property calculators
  pbc/             # Periodic Boundary Condition management
  interactions/    # Chemically classified interaction analyses by family
  hbonds/          # Compatibility path for hydrogen-bond analysis
  third_party/     # Optional bridges to external engines (OpenMM, MDAnalysis)
  element/         # Canonical chemical knowledge and element-level helpers
  data/databases/  # Serialized topology templates and residue libraries
```

---

## 2. Independent Native Domains
`MolSys` coordinates independently optional `Topology`, `ChemicalStates`,
`Structures` and named `Interactions` domains. `MolecularMechanics` remains an
experimental domain with typed H5MSM 1.0 persistence. Explicit 0.5 output
retains its mechanics-free contract.

### 2.1 `molsysmt.native.MolSys`
The top-level orchestrator synchronizes the domains actually supplied.
- **Invariants:** Present domains with declared atom axes agree in cardinality;
  missing domains remain absent. Equality of counts is a shape check, not proof
  of molecular identity. Correspondence is declared by construction or mapping.
- **Coordinated Operations:** Extraction/removal/permutation apply shared maps to
  every represented dependent domain, preserving state associations and analyses.

### 2.2 `molsysmt.native.Topology`
The stable inventory manages atom identities and represented hierarchy. It owns
no chemical states, bonds or components, including when attached to MolSys.
- **Data Model:** Powered by specialized Pandas DataFrames (`Atoms_DataFrame`, `Groups_DataFrame`, etc.).
- **String ID Invariant:** All element IDs (`atom_id`, `group_id`, `molecule_id`, `chain_id`, `entity_id`) are stored as **strings** to ensure cross-format compatibility.
- **Orthogonal Hierarchies:** MolSysMT does not use a single linear hierarchy. It uses three specialized branches:
    1. **Semantic (Biological):** `Atom` $\subset$ `Group` $\rightarrow$ `Molecule` $\rightarrow$ `Entity`.
    2. **Represented chains:** ordered group memberships and/or atom chain indices.
    3. **Group-free molecules:** optional atom-aligned stable molecule membership;
       grouped atoms instead inherit their group's molecule. Neither reads chemistry.

### 2.3 `molsysmt.native.Structures`
The dynamic payload of the system. It manages time-dependent geometric and physical data.
- **Attributes:** Structure IDs, coordinates, velocities, box vectors, time,
  energies, temperature, B-factors, occupancy, alternate locations, and
  bioassembly metadata where available.
- **Centralized Logic:** `Structures` centralizes all low-level property access via methods (`get_coordinates`, `set_coordinates`, etc.).
- **Geometry-edit alignment:** A full/selected box assignment supplies one cell per
  addressed structure; a single cell is not implicitly broadcast. The native
  publication boundary checks all stored structural series before mutation,
  independently of owner/analysis presence. Invalid cardinality preserves
  geometry and named-analysis coverage. Constructors stage a complete new
  payload and validate it separately. Coordinate replacement also preserves
  the structure and atom axes shared with other stored series.
  An attached coordinate edit also preserves the MolSys atom domain. A first
  series may define an undeclared atom axis. Full None clearing retains the
  other declared series/inventory, and typed native methods validate units.

### 2.4 `molsysmt.ChemicalStates`
The collection owns state-local bonds, atom assignments and components on a
shared atom-index axis. A standalone collection begins with zero states; ordinary
MolSys/Builder construction creates one explicitly unknown working state.
Absent chemistry, zero states, unknown connectivity and complete edge-free
connectivity are different conditions. State selection does not mutate the
reference or implicitly assign states to structures.

Graph tools live in `molsysmt.chemical_states`. Sequence alignment/identity and
stable represented chains remain in `molsysmt.topology`. Component reconstruction
uses stored edges and participation declarations; optional stable context labels
components without redefining molecules. Controlled edits stage changes and
interaction invalidation before publication. Live pandas tables are not a
validated editing boundary. See [native queries](native_queries.md).

### 2.5 `molsysmt.MolSysBuilder`
Editable staging requires a stable Topology domain. Creating a builder from
a system without structures creates an empty Structures staging container,
without coordinates or observations. Absent chemical information stays absent;
a zero-state collection stays empty. Chemical queries and bond edits require a
declared, resolvable state rather than synthesizing chemistry. Existing state
labels, reference selection and preparation history survive staging/building.
The builder stores no named interactions or molecular-mechanics domain.

### 2.6 `molsysmt.native.MolecularMechanics`

One `MolSys` can carry a chemical domain and a mechanical domain on
the same ordered atom inventory. ChemicalStates owns formal charge for
each chemical state. MolecularMechanics owns partial charges, force-field
types, physical requests and associated assignment reports. Both charge
quantities use elementary charge. They answer different questions.

On `MolSys`, `get` and `set` route each attribute to its owner. The
standalone legacy `formal_charge` mechanics column survives interchange
independently. It provides no evidence of which state was used. Never
promote it to chemical data or synchronize it implicitly.

`particle_parameters` is a whole-system field with a distinct particle
axis. Each atom maps to exactly one distinct particle. Extra particles
have no associated atom. Charge on this axis belongs to the mechanical
model. Never synchronize it with an atom partial charge or a state formal
charge. Particle masses may differ from atom masses. Effective nonbonded
exceptions belong to particle pairs and travel with their combining rule.
They replace mixed parameters independently of the chemical bond inventory.
An undeclared pair model cannot establish an empty exception list.
Harmonic bond and angle terms and periodic torsions belong to the same
particle domain. Their ordered tuples, additive repetitions and spatial
image policies remain independent of chemical bond membership. A mechanical
spring has no authority to edit `ChemicalStates`. Effective distance
targets and ordered virtual site constructions belong to particles.
Zero mass alone cannot establish site membership. Preserve explicit
empty inventories separately from unknown coverage. The
[particle contract](forms_and_conversions.md#mechanical-particle-tables)
defines the typed values, maps and inventory transformations.

`MolSys.save_mechanical_parameters` appends an independent copy of the
working values and assignment reports. `MolSys.get_mechanical_parameters`
returns a detached copy after verifying the specific source state. Each
set belongs to one complete ordered atom inventory. Its index is local
to the collection. `n_parameter_sets` includes stale entries. Saving
and retrieving leave the working fields unchanged. Neither changes the
chemical reference or the state associated with any structure.
The versioned `MolecularMechanicsDict` carries this same mechanical
domain including its bindings. A stored formal-charge vector in a
binding records the source at capture. Only `ChemicalStates` owns
the current chemical assignment. The flat dictionary exports working
values alone.
See the [binding contract](development_plan_0_24_0.md#native-mechanics-interoperation).

#### Parameterization on demand

A new MolSys exposes a writable, empty MolecularMechanics domain. Its
presence in `repr` says nothing about stored values or readiness for a
calculation. Ordinary native H5MSM output omits that domain when empty.
The [presence check](../molsysmt/native/_mechanics_presence.py) includes
assignment evidence and saved sets. The flat dictionary omits some of
these fields. An explicitly declared independent layer has its own
[storage contract](h5msm_format.md).

For a prepared native MolSys, ordinary OpenMM L-BFGS can construct a
temporary model. Coordinate writeback does not install default settings,
effective parameters, or a new saved set. A mapped calculation can also
override a supported setting for one call. The returned coordinates alone
cannot identify the model that produced them. See the [PDB controls](../tests/molecular_mechanics/potential_energy_minimization/test_on_demand.py)
and [Recorda contract](recorda_provenance.md).

For a mapped minimization, an explicit recipe naming a force field
requests freshly assigned parameters. Supported scalar settings on the
MolSys remain defaults for that recipe. A supplied model owns its own
parameters. Both paths warn about unused working `partial_charge`,
`atom_ff_type` and `particle_parameters` fields. Preserve their values
and the saved sets. The direct mapped builder takes its settings from
its arguments. Ordinary OpenMM conversion and automatic minimization
continue to reject ambiguous working parameters. Never treat an explicit
override of a particle field as permission to omit it.

In the mapped builder's version 2 construction identity, chemical state
assignments, including formal charges, enter the chemistry digest. The
serialized System binds the effective model. Compare unused working
atom columns and particle values separately. Editing those values alone
leaves the nine construction checks unchanged. Retain the independent
carrier contract for the periodic AMBER profile. See the
[verification controls](../tests/third_party/openmm/test_verify_parameterized_system.py).

The [explicit OpenMM potential transfer](forms_and_conversions.md#transferring-an-openmm-potential)
reads a detached table from verified construction inputs. It leaves
the native model untouched. Rebuilding from that table requires the
calculation method and complete term coverage. It creates a new engine
System without invoking a template assignment. Preserve effective distance
targets independently of harmonic stretches and chemical bonds. A potential
comparison at fixed positions cannot establish target equality. Check the
ordered pairs, lengths and projected geometry separately.

For `get_potential_energy`, `get_non_bonded_potential_energy` and
`get_forces` on a native MolSys, the caller can select a complete
detached `particle_parameters` table or
a `parameter_set_index` with explicit `non_bonded_method="no cutoff"`.
The [shared source selection](../molsysmt/native/_mechanical_parameter_sets.py)
checks inventory size for a detached table. The caller establishes its
identity and atom order for the reference state. A saved set must match
its binding and selects its own state. Use just the chosen particle
table. Keep working assignments and model requests unchanged and warn
about unused working assignments. Omitting all three arguments preserves
ordinary construction. No path implicitly promotes a working table or
the only saved set to a model for these queries.

The [shared request checks](../molsysmt/_private/particle_evaluation.py)
compare the selected structures with the chosen state. The [OpenMM evaluator](../molsysmt/third_party/openmm/_particle_evaluation.py)
uses the same nonperiodic compiler as explicit OpenMM transfer. Total and decomposed
energies require one complete structure. Force queries reuse a single
private Context across ordered structure blocks. Preserve native atom
order and repetitions when selecting force rows. A reopened H5MSM
parent supplies the same native contract. The explicit route requires
a MolSys and does not resolve an arbitrary file or composite input.
Resolve state-dependent selections against the chosen parameter
source. In particular, a saved set can refer to a nonreference state.

For nonbonded contributions, resolve [atom selections](native_queries.md)
before applying the atom-to-particle map. Keep one complete pose and
one model for all masks. Apply the [membership rule](../molsysmt/molecular_mechanics/_particle_partitions.py)
to each set independently. Include a particle mapped to an atom exactly
when that atom is selected. For a virtual site without its own atom,
include it when all parents are present and omit it when none are
present. Apply this rule through dependent sites. Partial membership
raises `ArgumentConflictError` before evaluation, including when
different rows together cover all the parents. Position weights give
no unique decomposition of the site charge or Lennard-Jones term.
Live OpenMM selections continue to address particles directly.

For `get_non_bonded_partition_energies` on a MolSys, require one
structure, the same explicit table or saved set choice and the same
nonperiodic method. Use disjoint atom sets and the membership rule
above. Evaluate the [native pair potential](forms_and_conversions.md#mechanical-particle-tables)
in blocks without constructing an engine model. The sum requires pair
terms and declared site geometry. Bonded terms and constraint targets
are unnecessary. Preserve atom selections and count crossed particle
pairs. A prepared OpenMM model retains its own contract and report.

The experimental `engine="MolSysMT"` option of
`get_non_bonded_potential_energy` uses the same tiled pair terms on CPU
for explicit native `NoCutoff` models. Its crossed sets can include
empty, repeated or shared sets within either axis. Preserve their order
and the scalar or matrix shape. In an internal sum visit each unordered
pair exactly once. Excluded pairs contribute zero even at coincident
positions. Reject singular evaluated pairs and undefined site geometry.
For shared membership within an axis, the native sum can group particles
by the selections they belong to and reduce the disjoint group energies
into the requested cells. Preserve the original selection axes. Bound the
intermediate and retain separate sums for distinct set pairs as the
fallback. Record the summation strategy.
An OpenMM request retains its selected evaluator and live Context rules.

A temporary prepared inventory can carry elementless sites for the
engine. The original MolSys can keep its chemical atoms and a longer
mechanical particle table. Require the [verified preparation correspondence](forms_and_conversions.md#transferring-an-openmm-potential)
before attaching the table to that axis. Send atom coordinates to the
particles selected by `atom_to_particle` and use the same ordered indices
to gather forces. Each independent particle needs a position. Zero mass
alone does not establish how to construct one.

A dependent site follows its ordered parents. Recompute sites when
evaluating a fresh set of positions for energy or forces. Leave the
parents at the supplied positions, even when a distance constraint is
unsatisfied. A user-owned OpenMM Context or Simulation supplies its
current state, including the current site positions. Reading that state
must leave it unchanged. See the [evaluation controls](../tests/molecular_mechanics/test_virtual_site_evaluation.py).

#### Mechanical evidence and edits

Distinguish five questions when interpreting a model.

| Question | Evidence and owner |
|---|---|
| What was requested? | Working settings or a saved alternative in MolecularMechanics, plus explicit construction arguments. |
| Which parameters were supplied? | Atom assignments and effective particle terms with their units, conventions and declared coverage. Missing term families remain unknown. |
| Which system do they describe? | MolSys inventory, ChemicalStates state, saved binding and atom-to-particle map. The structure-to-state association is a separate choice. |
| What can run? | The engine adapter inspects the constructed model, its immediate particle correspondence and supported physical terms. Keep engine instances outside native transport. |
| What ran? | The public operation owns the result, actual model and pose selection, method, stopping evidence where applicable and optional [Recorda capture](recorda_provenance.md). |

Check integrity, compatibility with the chosen state, completeness for the
requested calculation and independent physical evidence separately. A
`matched` set passed the binding checks. A saved request alone can match.
Even a matching charge sum can hide wrong individual values or assignments.
For physical claims use the [scientific validation contract](scientific_validation.md).

[`check_particle_charge`](../molsysmt/molecular_mechanics/check_particle_charge.py)
requires a convention and validates the whole particle inventory. Sum each
particle once, including unmapped particles. Use the chosen state's complete
formal total or an independent declaration for `formal`. Withhold comparison
when those references conflict. Require a separate declaration for `effective`.
Resolve a saved set against its own binding before using it. A standalone
snapshot cannot verify that binding. The signed residual in elementary charge
is the particle sum minus the reference. Compare its absolute value with the
declared tolerance. Keep this check independent of atom charge assignment,
charge scaling and the choice of engine.

| Operation on a native inventory | What to retain or verify |
|---|---|
| Change coordinates or box | Retain the chemical binding. Recheck pose, periodic geometry and execution evidence for a new calculation. |
| Change the chemical reference | The captured state remains the original one. Resolve a specific set explicitly. |
| Edit formal charges, bonds or other bound chemistry | Recheck the saved set against its captured state. A changed binding withholds the parameters. Existing working values do not establish reparameterization. |
| Replace a working charge or type column | Clear its own assignment report after validation. Keep the other column, particle data and saved alternatives independent. |
| Replace the particle table | Validate a complete replacement and its atom axis. Keep saved snapshots independent. |
| Permute all atoms | Use `permute_atoms` to compose source indices, remap atom columns and transport verified sets. Preserve particle order and term endpoints. |
| Select a proper subset, add or merge atoms | The original complete-system particle table and saved bindings cannot describe the new inventory. Disclose their removal or reject the operation according to its policy. Apply the assignment-specific projection rules separately. |
| Attach terminal atoms, project generated H or expand by native repair | Remove atom parameters, their assignment reports, the working particle table and saved sets on expansion. Keep independent requests. Reject declared losses in strict mode. An empty attachment preserves the model. |
| Rebuild a native MolSys through OpenMM pH placement or PDBFixer repair and mutation | Transfer independent mechanical requests. Warn about every excluded atom table, assignment report, working particle table and saved collection. Equal counts or a retained-atom map do not prove model identity. A request that returns a native copy without rebuilding preserves the model. |
| Solvate with native mechanics | Disclose losses once on the final inventory. Exclude atom-bound data, implicit solvent controls and a conflicting stored water request. Retain independent settings. Distinguish the builder's water template from the effective parameters of the complete system. |
| Rebuild through OpenMM or PDBFixer, or solvate, with complementary native inputs | For the same ordered forms, keep each provider's independent requests on its own output. For a single MolSys, take the last present value per retained setting. Disclose requests omitted on export to a Modeller or Topology. Discard the original mechanical atom tables, particle tables, assignment reports and saved sets from every provider. |
| Merge nonpolar H into a typed parent | Reject working particle models and saved collections. The derived atom charge aggregation supplies no effective potential for a reduced particle inventory. |
| Compose complementary domains | Verify the shared atom axis first. Reject competing particle tables or saved collections. |
| Persist or copy | Keep missing evidence distinct from an explicit empty family. Recheck a retrieved set on its parent. See the [transport limits](forms_and_conversions.md#mechanical-parameters-and-complementary-forms). |

Guard these distinctions with the [expansion](../tests/build/test_mechanical_inventory_expansion.py),
[binding](../tests/native/test_mechanical_parameter_sets.py),
[particle](../tests/native/test_particle_parameters.py) and
[working-column](../tests/native/test_molecular_mechanics_parameters.py) controls.

---

## 3. Data Standards & Invariants

### 3.1 Numeric Tensors
- **Coordinates:** NumPy arrays with shape `(n_structures, n_atoms, 3)`.
- **Simulation Box:** NumPy arrays with shape `(n_structures, 3, 3)`.
- **Precision:** Native coordinates and box vectors are stored as `float64`.
  Native CPU working arrays and Rust arithmetic use `float64`. A single-precision
  request is diagnosed without downcasting working coordinates. Methods that
  explicitly implement single-coordinate publication retain that final lossy
  quantization; native containers still store those values as `float64`.

### 3.2 Standard Units
MolSysMT enforces physical integrity via `molsysmt.pyunitwizard`.
- **Lengths:** Nanometers (nm).
- **Time:** Picoseconds (ps).
- **Energy:** kJ/mol.
- **Temperature:** Kelvin (K).

### 3.3 The "Group" Mandate
MolSysMT uses **"Group"** as the universal term for the first level of atomic aggregation. The term "Residue" is reserved strictly for amino acids and nucleotides in biological contexts. Calling a water molecule or an ion a "residue" is considered a topological error in MolSysMT.

---

## 4. Rebuild & Inference Logic
MolSysMT distinguishes between two layers:
1. **Public Element Layer (`molsysmt.element`):** Form-agnostic query helpers using dispatch and `get()`.
2. **Native Rebuild Layer (`molsysmt.native`):** Internal reconstruction of higher-order structures (molecules, entities) using graph logic over native tables.

### 4.1 Component vs Molecule: Orthogonal Concepts
In MolSysMT, `component` and `molecule` are distinct and orthogonal concepts.
- **Component:** A selected state's stored graph partition under its declared
  bond participation and completeness; owned by ChemicalStates.
- **Molecule:** A stable declared unit in Topology, represented through group
  ownership and/or explicit atom-aligned membership for group-free atoms.
  Group/chain inference is a construction or explicit rebuild policy, not a
  continuously recomputed consequence of chemical-state connectivity.

**Rule:** Participating stored bonds may place several stable molecules in one
component. A stored coordination bond contributes to that partition only when
the selected state's participation policy includes that edge. Later graph edits do not implicitly
change declared molecule membership.

### 4.2 Molecule Inference Algorithm
When group-based inference is requested, `native/_topology_infer.py` partitions
represented groups using their types and chain membership:
- **Polymer types** (`amino acid`, `nucleotide`, etc.) extend the current molecule.
- **Standalone types** (`ion`, `water`, `small molecule`) each start their own molecule.

### 4.3 Canonical Fallback Rules
- `entity_index` is inferred from molecules (molecules with the same name and type map to the same entity).
- Water molecules are always collapsed into a single entity.
- Native rebuild must **never** depend on public dispatchers (`msm.get`, `msm.select`).
- A producer/builder may initially materialize a selected component partition as
  stable molecule membership when no better declaration exists. Subsequent graph
  edits never update that stable membership implicitly.

---

## 5. Persistence & Observability
- **H5MSM:** The canonical high-performance file format for MolSysMT systems.
  New files use modular root version 1.0 defined in
  [h5msm_format.md](h5msm_format.md). Versions 0.3/0.4 remain deprecated readable
  inputs with explicit migration. Topology layers 1/2 remain readable; layer 3
  carries optional stable group-free molecule membership.
- **Dictionary transport:** TopologyDict/MolSysDict writers use schema 0.2 with
  explicit independent domains and typed array/quantity transport. Readers retain
  the separate 0.1 interpretation. Unsupported extensions/metadata are refused
  rather than omitted. Nonempty MolecularMechanics remains outside this schema.
- **SMonitor:** Public and failure-prone boundaries use the structured diagnostic
  catalog. Functions should remain silent on success unless telemetry is part of
  their documented contract; direct `print` calls are not a diagnostic channel.
