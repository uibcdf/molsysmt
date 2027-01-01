(user-foundations-native-world-classes-molsysmt-structures)=
# Structures

`molsysmt.native.Structures` stores atomic coordinates, periodic boxes, structure times and physical observables.

---

## Overview and Role

`Structures` holds spatial data and aligned observables for a single structure,
an ensemble or a molecular dynamics trajectory. It does not require topology.

---

## Internal Attributes

Coordinates and boxes use protected internal numeric blocks. Public quantities
retain the shapes below; other series use numeric arrays or metadata lists:

| Attribute | Data Type | Physical Units | Dimensions / Shape | Description |
| :--- | :--- | :--- | :--- | :--- |
| **`coordinates`** | `float64` numeric blocks | `nanometer` (`nm`) | `(n_structures, n_atoms, 3)` | Cartesian coordinates per structure and atom. |
| **`velocities`** | Numeric array | `nm / ps` | `(n_structures, n_atoms, 3)` | Atomic velocities; dtype follows the supplied values. |
| **`box`** | `float64` numeric blocks | `nanometer` (`nm`) | `(n_structures, 3, 3)` | Periodic box vectors as rows. |
| **`time`** | Numeric array | `picosecond` (`ps`) | `(n_structures,)` | Time associated with each structure, when supplied. |
| **`structure_id`** | Array-like labels | N/A | `(n_structures,)` | Structure labels, distinct from positional indices. |
| **`b_factor`** | Numeric array | `nm²` | `(n_structures, n_atoms)` | Isotropic temperature factors (B-factors). |
| **`occupancy`** | Numeric array | Dimensionless | `(n_structures, n_atoms)` | Crystallographic atom occupancy values. |
| **`alternate_location`** | List of Dicts | N/A | `(n_structures,)` | Alternate location indicators mapping atom indices to location keys. |
| **`temperature`** | NumPy `float64` array | `kelvin` (`K`) | `(n_structures,)` | System temperature per structure. |
| **`potential_energy`** | NumPy `float64` array | `kJ / mol` | `(n_structures,)` | Potential energy per structure. |
| **`kinetic_energy`** | NumPy `float64` array | `kJ / mol` | `(n_structures,)` | Kinetic energy per structure. |

---

For trajectories from the {ref}`OpenMM H5MSM reporter <Tutorial_OpenMM_H5MSMReporter>`,
the temperature and energy series refer to the entire simulation even when
only a subset of coordinates was saved. Instantaneous temperatures can
fluctuate around a thermostat target. In H5MSM 1.0 each reported structure
has its actual OpenMM step ID. The first stored structure has index zero
even when a simulation starts at a later step.

Use `structure_indices` to select positions and `structure_id=True` to
read their labels. For example, the bundled 187L GROMACS topology and
trajectory have the labels `["0", "10", "20"]` after conversion to a
native system. Requesting positions `[2, 0, 2]` returns `["20", "0", "20"]`.
Extraction keeps that order and the repeated label. Labels can repeat,
and a missing ID series stays `None`.

Occupancy and B-factor queries return `None` for an absent field. In a present
array, NaN marks an unmeasured atom and a numeric zero remains a value. Both
axes are preserved through H5MSM queries and round trips. B-factor values carry
squared-length units.

A missing periodic box series can be initialized with
`msm.set(molsys, box=...)` or `molsys.structures.set_box(value=...)` using the full
structure axis. Partial box updates require an existing series; they do not
invent periodic boxes for unspecified structures. Box quantities carry length
units and are stored internally in nm. Supply one matrix per addressed
structure: a single cell represents one structure and is not broadcast across
several structures. Repeat constant cells explicitly. A full or selected box
edit must preserve alignment with all stored series, even without a MolSys owner
or analyses. Incompatible cardinalities fail before publication; coordinates,
time, labels and existing analysis coverage remain unchanged. Constructors
assemble and validate a complete new payload rather than temporarily editing
an existing structure axis. See {ref}`Tutorial_Set`.

For a {ref}`PDBFixer source <Tutorial_Form_pdbfixer_PDBFixer>`, converting with
`structure_indices=[0, 0]` gives two coordinate structures and, if the source
is periodic, two matching boxes. Converting that source to `mdtraj.Trajectory`
also repeats the periodic cell. Each copy carries MDTraj's default time for
the sole source structure (0 ps). With native `Structures` and
`structure_indices=[]`, the coordinates have shape `(0, n_atoms, 3)`. An absent
source box stays `None` in both cases. A PDB file exported from the same
PDBFixer pose stores each selected structure as a model when more than one
is requested. Coordinates and cell dimensions then have PDB field precision.

Coordinate replacement follows the same shared-axis rule. Supplying one
coordinate structure cannot silently replace a three-structure coordinate
series while leaving its time, boxes or labels at length three. Rejections
preserve geometry and named-analysis coverage; use coordinated extraction or
append operations when changing the system's axes.

Attached coordinate edits preserve the `MolSys` atom domain even without named
analyses. A first coordinate series can define an undeclared atom axis on a
time-only system; this creates no topology or chemical states. The native
coordinate and box methods use their typed ArgDigest contracts, including
physical units. `None` clears a full series; other declared series and inventory
remain. Invalid writes preserve geometry and analysis coverage.

Reading metadata does not imply that a form has an editing route. Named
`bioassembly` operations can be supplied explicitly to the `Structures`
constructor and retrieved with `msm.get(..., bioassembly=True)`. They describe
system-level chain operations rather than one value per structure. Currently
`msm.set(..., bioassembly=...)` raises `NotWithThisFormError` without changing
the source, including for `None` and empty mappings.

Box vectors are rows of `B`: Cartesian positions and fractional positions obey
`r = f @ B`. Membership in an origin-zero primary cell means `0 <= f < 1` on
every fractional axis. A complete molecule can have its reference atom inside
while other atoms extend across a face. Water-box construction uses the oxygen
as that reference and preserves its O-H geometry. See
{ref}`Tutorial_Make_water_box` for a checked tilted-cell example. Canonical native
nm storage and the application's quantity-presentation policy are distinct.

Proper active rotations act on row-vector coordinates as `coordinates @ R.T`.
The matrix is dimensionless: a unit-free axis and an explicit degree or radian
angle define its orientation independently of coordinate length units. Public
coordinate rotation preserves stored boxes; periodic reconstruction remains a
separate operation. See the {ref}`axis-angle example <Tutorial_Rotate_axis_angle>`
for construction and application to a molecular system.

## Aligned Observables

Temperature, potential energy and kinetic energy can be supplied directly to
native `Structures` construction and `append()` as unit-bearing series of shape
`(n_structures,)`. Each value belongs to one structure. A scalar becomes a
length-one series; it is not broadcast across a longer coordinate block.
Missing observables remain `None`, and an empty series represents zero structures.

Compatible units are converted on storage (K and kJ/mol); `get()` applies your
active output unit policy. Bare values, Boolean/complex values, matrices and
incompatible units are rejected. Series lengths must match the same coordinate
or metadata structure axis. Invalid append units, ranks or lengths leave the
object unchanged. Existing append policies apply: `intersection` keeps shared
attributes, while `strict` refuses one-sided attributes.

{func}`~molsysmt.basic.concatenate_structures` and
{func}`~molsysmt.basic.append_structures` carry these series along with each
selected structure, even for single-structure inputs. Request
`return_recorda=True` with Recorda installed to inspect the effective policy
and names of the resulting native observables under `structure_join`.

These observables survive supported `StructuresDict` and H5MSM 0.5 round trips.
The current default H5MSM 1.0 writer preserves them as well; see
{ref}`user-tools-form-h5msm-10`. The example in
{ref}`Composing native domains <user-foundations-native-world-classes-molsysmt-molsys>`
constructs coordinates in angstrom and times in femtoseconds before a default
H5MSM round trip, without assigning chemistry to Topology.
MolSysDict 0.1 and the current structures YAML codec do not store these three
thermodynamic series. Converting to those formats does not extend their schema.
Scalar temperatures in simulation settings keep their existing contract.
See the {ref}`native input reference <API Native Structure Inputs>`.

(user-foundations-structures-columns)=
## Named Columns

Use a named column to keep one scalar per structure, such as an imported
score or a label. Set it on `molsys.structures` or on a standalone
`Structures`. Columns accept real numbers, booleans and text. Use a
PyUnitWizard quantity when the values have physical units.

```python
import molsysmt as msm
from molsysmt.native import Structures

structures = Structures(structure_id=["pose_A", "pose_B"])
scores = msm.pyunitwizard.quantity([-0.332, -0.331], "kcal/mol")
structures.set_column(
    "dock_score",
    scores,
    source={"producer": "example", "method": "Vina", "policy": "fixed receptor"},
    depends_on_geometry=True,
)

# Keep the requested order, including repeated structures.
result = structures.get_column("dock_score", structure_indices=[1, 0, 1])
print(result["values"])
```

The values are −0.331, −0.332 and −0.331 kcal/mol. Specify distinct
`structure_indices` when supplying values for only part of the structure
axis. Each call to `set_column` replaces that column's values, coverage and
provenance. Use `column_names` to list the columns and `remove_column` to
delete one. `get_column` returns detached data and provenance. Use its
`covered` mask to interpret zero, false or empty text in the returned values.

For a geometry-dependent column, editing coordinates or the periodic box
sets `current` to false on covered rows of the affected structures. The
original values and provenance stay available as historical data. Extracting
a smaller atom scope also makes those values historical. Appending native
structures keeps one-sided columns with explicit uncovered rows and requires
matching declarations for columns shared by both inputs.

{ref}`H5MSM 1.0 <user-tools-form-h5msm-10>` preserves the columns. You can
also read selected values from a file using
{func}`molsysmt.h5msm.read_structure_column`.

## Assembly Operations

In a native MolSys, {func}`molsysmt.build.make_bioassembly` moves each
alternate position with its primary atom. The observation's occupancy,
label, atom ID and B factor remain attached to it.

`bioassembly` maps assembly names to dictionaries with `chain_indices`,
`rotations` and `translations`. Rotations have shape `(n_operations, 3, 3)`
and must be finite, orthonormal matrices with determinant +1. Translations are
length quantities of shape `(n_operations, 3)`, or a list of unit-bearing
three-component vectors. Compatible length units follow your output unit policy.
These axes count operations, not structures or atoms.

Use a flat nonnegative integer sequence for a chain set shared by every operation,
or one sequence per operation. Operation counts must match. Normal construction
creates independent normalized containers without modifying your input mapping;
constructing again from those containers retains the same shapes. H5MSM 0.5
preserves both chain scopes and stores translations in nm. See
{ref}`the assembly recipe <cookbook-h5msm-assembly-operations>`.

Building an assembly applies each operation to its own chains in every
selected source structure. A chain included in two operations contributes
two distinct copies.
Operations expand the atom axis, while structure indices keep their requested
order and repetitions. Structure IDs and times follow that selected structure
axis; IDs remain labels rather than positional selectors. See
{ref}`Make bioassembly <Tutorial_Make_bioassembly>`.

For a native assembly, `return_report=True` records how each output chain
was constructed. A chain copy references a positional operation with its
rotation and translation. The catalogue has no field for deposited operator
IDs. The report also maps the selected source structures and atoms to the
assembled axes.

CIF/BinaryCIF imports preserve deposited model labels as strings, including
leading zeros. The reader keeps its ascending numeric model order; selecting
structure indices reorders labels and coordinates together, including repeats.
An absent model label remains unknown. Labels are never synthesized from
positions, and incompatible model inventories remain separate systems.
H5MSM preserves these native labels. See
{ref}`the shared CIF reader <Tutorial_Form_mmcif_PdbxContainers_DataContainer>`.

## Invariants and Performance

`repr(structures)` reads stored shape metadata without array conversion, unit
conversion, alignment validation or payload rendering. No atom-aligned series
means `n_atoms=None`; an explicit `(n_structures, 0, 3)` coordinate array means
`n_atoms=0`. This is a brief human summary, not a validity check or interchange
format. `repr(molsys)` can report these dimensions even when topology is absent.

Selected `get()` calls and specialized coordinate/box getters return independent,
editable arrays with quantities. They preserve repeated and nonconsecutive
structure/atom selections. Native iterators use those selected reads rather than
assembling the complete coordinate series. Full `coordinates` and `box`
properties are protected read snapshots; assembling several blocks needs an
output array. A full editable getter likewise needs its complete output memory.

An attached domain's `set_coordinates()` and `set_box()`, and full assignments
to its `coordinates`/`box` properties, notify its owning `MolSys`. Every named
analysis loses occurrences and evaluated coverage on the affected structures;
this includes previously empty results and edits to nonparticipating atoms.
Other structures and earlier snapshots survive. No interactions are recalculated.
Invalid units, selections, shapes or invalidation-allocation failures leave a
direct native edit unpublished. Geometry setters cannot resize axes with attached
analyses; use the owning system's extraction/append tools. ID/time edits do not
invalidate. Raw/private storage writes, whole-domain replacement and direct
domain append/add operations are outside this notification boundary. See
{ref}`Changing coordinates <user-tools-interactions-coordinate-edits>`.

(user-foundations-structures-copying)=
## Independent Copies

`structures.copy()` and `copy.deepcopy(structures)` eagerly copy coordinate and
box bytes. `structures.copy(deep=False)` and `copy.copy(structures)` share
protected blocks and replace affected blocks before editing. Both modes own
independent mutable metadata and other series. Copying invokes no constructor,
legacy restoration or form discovery, and preserves the concrete supported type.
Standalone copies drop their weak owner link; complete `MolSys` copies rebind
their copied structure domain to the copied system. Holding a structure domain
does not keep its former owner alive.

Blocks are dimensioned by an internal byte budget with at least one complete
structure per block. A small edit copies its affected blocks rather than every
coordinate; that may still include several small structures or one large
structure. Block size is an implementation detail, not a fixed public guarantee.
Copies do not retain a hidden complete base array after local replacements.
Initial storage captures caller values independently without changing the
caller's array flags. Owned query outputs can be edited without changing either
the source or its copy.

The H5MSM 0.5 coordinate/box reader, writer and append path transfer bounded
numeric blocks. Loading a resident object still requires memory for its complete
requested data, but avoids an additional complete coordinate staging array.
File schemas and canonical nm units are unchanged. This is resident storage,
not an object that queries coordinates lazily from disk.

This protocol also underlies {ref}`MolSys copies <user-foundations-molsys-copying>`
and complements {ref}`interaction analyses <user-tools-interactions-copying>`.
Public coordinate/box setters on attached `molsys.structures` notify the owner
as described above. Raw/private writes remain outside that boundary; interactions
are never automatically recalculated. See
{ref}`Changing coordinates <user-tools-interactions-coordinate-edits>`.

---

## API Documentation

Geometry can be evaluated from Structures without topology or chemical-state
metadata. For example, plane fitting produces centroids, unoriented normals and
orthogonal deviations for whole atom selections. Planarity alone does not
establish aromaticity. Coordinate streaming and resident calculated output are
separate memory costs; explicit source atom and structure indices preserve their
meaning in a Structures-only H5MSM 0.5 file. See {ref}`Tutorial_Get_least_squares_plane` for
executed examples and PBC requirements.

See {ref}`API Native Queries` for resident-object queries and
{func}`molsysmt.basic.convert` for form-agnostic conversion.

## Native Queries

Use `structures.get(element="atom", selection=[...], structure_indices=[...], coordinates=True)` for selected quantities. Existing `get_coordinates()`, `get_box()` and `get_time()` remain available. General get/info options and output units follow the basic query contract. Native `info()` supports Styler, DataFrame and dictionary records. See {ref}`Tutorial_Get` and {ref}`Tutorial_Info`.

## Domain Embedding

`msm.convert(structures, to_form='molsysmt.MolSys')` embeds an independent
structural domain without inventing Topology or ChemicalStates. Full-axis
conversion shares protected immutable geometry through separate handles;
mutable metadata remains independent. Explicit atom/structure selections follow
native structural extraction. Units, boxes, times and structural series retain
their native contracts. This route also allows
{func}`molsysmt.basic.permute_atoms` to operate directly on standalone Structures.
An undeclared atom axis remains undeclared; embedding does not infer identities.

Torsion editors publish a validated coordinate update after checking the requested
finite angles and moving blocks. Rejected requests preserve the original system
and named interaction coverage. A successful edit invalidates coverage on edited
structures, including evaluated-empty analyses. Explicit blocks allow the same
coordinate operation on a `Structures` input without topology; automatic blocks
require connectivity. See {ref}`Tutorial_Set_dihedral_angles` and
{ref}`Tutorial_Shift_dihedral_angles`.

Periodic centering and wrapping honor the same edit ownership. An in-place
operation writes the final centered/wrapped coordinates into the original
system; independent mode preserves it. Only selected atoms and structures are
published, and boxes remain unchanged. On a MolSys, the public coordinate setter
invalidates interaction coverage for those structures. See
{ref}`Tutorial_Wrap_to_pbc` and {ref}`Tutorial_Wrap_to_mic`.


## Primary observations

`coordinates`, `occupancy` and `b_factor` describe the current primary atom
observation in each structure. The separate `alternate_location` records retain
all known source sites. Resolving an alternative updates the chosen observations,
including occupancy; missing optional measurements stay unknown. Atom IDs remain
stable labels in Topology. See
{ref}`alternate-location resolution <Tutorial_Solve_atoms_with_alternate_locations>`
for maximum selection, explicit labels and pre-write validation.

A prediction can use a CIF displacement field to store a confidence score.
The {ref}`offline prediction reader <Tutorial_Load_structure_prediction>`
leaves `b_factor` unset in that case. Keep its dimensionless token confidence
and directional error matrix with the candidate's position maps. Those
quantities have different axes and units from an experimental B-factor.

Native selected B-factor/occupancy setters can initialize missing series without
reading or copying coordinates. Unassigned positions are NaN and integer storage
is promoted when fractional observations are assigned. The optional series uses
its ordinary dense `(n_structures, n_atoms)` storage.
