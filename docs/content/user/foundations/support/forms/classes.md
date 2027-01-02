(user-foundations-support-forms-classes)=
# Classes

MolSysMT provides a form-agnostic architecture capable of digesting, querying, and converting data across a broad matrix of in-memory object classes from native data structures to major third-party libraries in the Python structural biology ecosystem.

---

## Native

Native MolSysMT objects are engineered for high-performance indexing, zero-loss serialization, and fast spatial queries. For detailed technical specifications, internal schemas, and attributes of each native class, see the [{doc}`Native World Classes Section </content/user/foundations/native_world/classes/index>`].

| Class | Description |
| :--- | :--- |
| **`molsysmt.MolSys`** | Primary unified molecular system container composing topology, structures, and mechanics contracts. |
| **`molsysmt.MolSysBuilder`** | Editable native staging container for incremental system assembly and structural modifications. |
| **`molsysmt.MolSysDict`** | Declarative, serializable dictionary representation of a complete molecular system. |
| **`molsysmt.Topology`** | Native topological graph managing atom inventories, residue groups, and chemical state attributes. |
| **`molsysmt.TopologyDict`** | Declarative, serializable dictionary representation of molecular topology. |
| **`molsysmt.MDCRDFileHandler`** | Read-only {ref}`AMBER trajectory <cookbook-mdcrd-layout>` with a known layout. |
| **`molsysmt.Structures`** | Native 3D coordinate, periodic cell box, and trajectory frame container. |
| **`molsysmt.StructuresDict`** | Declarative, serializable dictionary representation of structural and trajectory data. |
| **`molsysmt.MolecularMechanics`** | Native molecular mechanics object managing force field terms, partial charges, and masses. |
| **`molsysmt.MolecularMechanicsDict`** | Declarative, serializable dictionary representation of molecular mechanics parameters. |
| **`molsysmt.ViewerJSON`** | Lightweight, JSON-serializable graphics schema for 3D visualization. |

---

For native dictionary edits, check the schema as well as the form.
{func}`molsysmt.basic.set` can edit a standalone MolSysDict 0.2 or
TopologyDict 0.2 or 0.3. StructuresDict holds arrays and quantities and
accepts selected observations. To persist an edit, write the result
explicitly with {func}`molsysmt.basic.convert`.

## External

MolSysMT seamlessly digests and converts object instances from major ecosystem packages:

| Class | Library | Description |
| :--- | :--- | :--- |
| **`mdtraj.Trajectory`** | MDTraj | Full 3D coordinate and box trajectory ensemble. |
| **`mdtraj.Topology`** | MDTraj | Topological atom and residue hierarchy. |
| **`mdtraj.DCDTrajectoryFile`** | MDTraj | DCD reader with optional cells. Selected queries and iterator chunks restore the reader position. |
| **`mdtraj.HDF5TrajectoryFile`** | MDTraj | HDF5 trajectory file handle. Inventory iteration reads selected rows from a matching embedded topology and keeps the cursor. A filtered `msm.extract()` call without an output filename returns an in-memory `mdtraj.Trajectory` and preserves the reader cursor. |
| **`mdtraj.XTCTrajectoryFile`** | MDTraj | XTC reader with time, stored step labels and optional cells. Selected queries and iterator chunks restore the reader position. |
| **`mdtraj.PDBTrajectoryFile`** | MDTraj | Loaded PDB models with atom, group, chain and provider bond rows and coordinate blocks. |
| **`mdtraj.GroTrajectoryFile`** | MDTraj | GRO reader with atom and group rows, coordinate blocks and time when present in every title. Convert to `mdtraj.Topology` for an independent inventory copy or to `molsysmt.MolSys` for a shared atom axis with coordinates. |
| **`mdtraj.AmberRestartFile`** | MDTraj | Single restart structure with provider time and an optional cell. |
| **`openmm.Topology`** | OpenMM | Atom and group inventory with one optional box. Read the box separately from inventory rows. |
| **`openmm.System`** | OpenMM | Particle and force model with default box vectors. It has no positions. Full conversions to the same form copy it unless `copy_if_all=False`. |
| **`openmm.State`** | OpenMM | Captured snapshot containing only the requested observations; independent copying is currently unsupported. A snapshot is not a complete live runtime/model. |
| **`openmm.Modeller`** | OpenMM | One editable pose with separate inventory and structure iterators. |
| **`openmm.Simulation`** | OpenMM | Topology and live Context. Use separate iterators for labels and the current pose. Edits update the live positions. Independent runtime copying is unavailable. |
| **`openmm.Context`** | OpenMM | Live particle positions and integrator state. Structural iteration captures one instant. Independent runtime copying is unavailable. |
| **`openmm.app.PDBFile`** | OpenMM | OpenMM PDB file object representation. |
| **`openmm.app.AmberPrmtopFile`** | OpenMM | OpenMM AMBER topology file object. |
| **`openmm.app.AmberInpcrdFile`** | OpenMM | OpenMM AMBER coordinate file object. |
| **`openmm.app.CharmmCrdFile`** | OpenMM | OpenMM CHARMM coordinate file object. |
| **`openmm.app.CharmmPsfFile`** | OpenMM | OpenMM CHARMM topology file object. |
| **`openmm.app.GromacsGroFile`** | OpenMM | OpenMM GROMACS coordinate file object. |
| **`openmm.app.GromacsTopFile`** | OpenMM | OpenMM GROMACS topology file object. |
| **`MDAnalysis.Universe`** | MDAnalysis | Core trajectory and topology container object. |
| **`MDAnalysis.AtomGroup`** | MDAnalysis | Atom selection subset group. |
| **`MDAnalysis.Topology`** | MDAnalysis | MDAnalysis topology object. |
| **`parmed.Structure`** | ParmEd | Unified molecular topology, coordinate, and forcefield structure. |
| **`parmed.gromacs.GromacsTopologyFile`** | ParmEd | GROMACS topology file object representation. |
| **`pytraj.Trajectory`** | PyTraj | Trajectory container object representation. |
| **`pytraj.Topology`** | PyTraj | Topology container object representation. |
| **`openff.toolkit.topology.Molecule`** | OpenFF | Molecular graph with stereochemistry, optional charges and an ordered conformer inventory. |
| **`openff.toolkit.topology.Topology`** | OpenFF | One shared position set at most. Combining first conformers across molecules requires explicit consent. The box is independent. |
| **`pdbfixer.PDBFixer`** | PDBFixer | Protein structure fixing and atom rebuilding tool. |
| **`Bio.PDB.Structure.Structure`** | BioPython | Structural PDB hierarchy object. |
| **`Bio.Seq.Seq`** | BioPython | Biological sequence object. |
| **`Bio.SeqRecord.SeqRecord`** | BioPython | Sequence record with metadata annotations. |
| **`networkx.Graph`** | NetworkX | Covalent graph network topology representation. |
| **`rdkit.Chem.Mol`** | RDKit | Molecular graph with isotope and map labels, stereo and optional conformers. Select conformers by position, independently of their IDs. |
| **`cupy.ndarray`** | CuPy | GPU-accelerated array coordinates. |
| **`mmcif.PdbxContainers.DataContainer`** | mmCIF | Raw mmCIF DataContainer representation. |
| **`molsysviewer.View`** | MolSysViewer | Native 3D WebGL viewer widget object. |
| **`XYZ`** | PyUnitWizard / NumPy | Coordinate quantity with length units. Native exports own their positions in nm and retain both requested axes, including repetitions. Alternate locations require the original system. |

For a parsed {ref}`Bio.PDB structure <Tutorial_Form_biopython_PDBStructure>`
or {ref}`mmCIF block <Tutorial_Form_mmcif_PdbxContainers_DataContainer>`,
use `msm.get` for observations and `msm.Iterator` for chunks of resident
data. Select structures by position and read `structure_id` for the original
model labels. Bio.PDB models are matched to the first model by site identity.
The resulting MolSys has `chemical_states=None`. Group membership is
available, while bond counts and connected components need a graph.
An mmCIF block can yield separate systems if the models have different atom
inventories. Convert to `molsysmt.MolSys` before editing with `msm.set`.

Biopython sequence inputs use the public form names `biopython.Seq` and
`biopython.SeqRecord`. With `msm.get(molsys, element="group", ...)`,
`group_index` identifies positions in the source sequence and `group_name`
returns its characters, preserving case and alphabet. These indices are not
record IDs, and no atomic topology or chemical assignment is inferred. A
defined empty sequence returns empty lists. An undefined or partially defined
sequence retains its positions but returns `None` for names; a record without
a sequence returns `None` for both attributes. These remain Tier 2 forms.

Use `msm.get(molsys, n_groups=True)` for the sequence length. An empty sequence
has length zero. A partially defined sequence still has a known length.
A record with no sequence returns `None`. These inputs have no coordinate
structures.

For these sequence forms, `msm.copy(molsys)` and full conversion to the same
form produce independent objects. `SeqRecord` copies also detach nested
annotations and features. Full extraction or identity conversion can explicitly
reuse the source with `copy_if_all=False`. Converting a `Seq` to its own form
with a group-position selection preserves selection order and repetitions.
Use `msm.select(item, 'group_name == "G"', element="group")` to find
uppercase G in either form. For a read-only traversal use
`msm.Iterator(item, element="group", group_index=True, group_name=True)`.
Extracting a subset of a `SeqRecord` would require remapping annotations
and features, so extraction and conversion require the complete record.
Export to FASTA or PIR requires defined letters throughout the output.

An `openmm.AmberInpcrdFile` exposes coordinates, optional velocities and
a possible cell. Its one structure has position zero. Check
`msm.has_attribute(reader, "velocities")` before requesting velocity
blocks. See {ref}`Tutorial_Form_openmm_AmberInpcrdFile`.

An `openmm.AmberPrmtopFile` can carry a molecule partition beyond the
chain labels in `reader.topology`. Pass the reader itself to
{func}`molsysmt.basic.convert` to retain this information.

An `openmm.Topology` has an inventory and an optional periodic box.
Iterate over its selected inventory with {class}`molsysmt.basic.Iterator`.
The topology has no coordinate series. MolSysMT checks group size,
element and isolation when recognizing the CHARMM labels `POT` and `CLA`.
Charge assignment is independent of this classification. See
{ref}`Tutorial_Form_openmm_Topology` and {ref}`Tutorial_Add_ions` for the
distinction between counting existing ions and adding new ones.

An OpenMM Topology, Modeller, Simulation or PDBFixer object supplies a
`chain_id`. It has no separate `chain_name`. MolSysMT derives component,
molecule and entity labels on the whole inventory before selecting rows.
When the source contains no bonds, use `get_missing_bonds=False` in
`msm.get` or in a conversion to native MolSys or Topology to keep the
empty graph. A native Topology stores stable membership. Use a MolSys
to retain the bonds as well.

An OpenMM PDBFile supplies `n_atoms`, `n_groups` and `n_chains` directly from
its topology. You can request all three counts together with `n_structures`.
A {ref}`PDBFile <Tutorial_Form_openmm_PDBFile>` retains coordinate models.
A {ref}`PDBFixer object <Tutorial_Form_pdbfixer_PDBFixer>` has one editable
pose. Neither object retains the original MODEL labels, occupancies or B
factors. Keep the PDB source for these observations. When deposited sequences
matter, read the complete PDB directly into PDBFixer before subsetting.

Local indices in an external topology identify positions rather than source
labels. Extracting a `mdtraj.Topology` atom subset produces dense atom, group
and chain indices while preserving retained parent labels, atom serials, formal
charges and bond types and orders. Empty parents are omitted, unknown formal
charges stay unknown, and the source is unchanged. This MDTraj form has no
coordinate structures. To extract a protein sequence from an MDTraj topology,
select atoms in the groups of interest. Each selected group contributes once
in source order. Water and ions contribute no letters. See
{ref}`Tutorial_Form_mdtraj_Topology`.

On both resident MDTraj forms, derived entity and molecule labels use
the full inventory. Each entity can contain several chains. A query
for `chain_id` at entity level returns one list of chain labels for
each selected entity, in the requested order.

Both resident MDTraj forms support bond and component rows in
`msm.Iterator`. Only a trajectory supplies structure blocks. When editing
several fields of one trajectory, MolSysMT validates the entire request
before updating serials on the shared topology or changing geometry.

MDTraj–ParmEd trajectory conversion preserves the selected coordinate structures
and available periodic cells. Atom subsets retain source order; explicit structure
lists also reorder the cells. A topology-only MDTraj input has no coordinates to
transfer. OpenMM Modeller represents only the first selected structure and its cell.
These bridges do not parameterize the system. See {ref}`Cookbook_Form_Teleportation`
for an executable example and {ref}`Tutorial_Form_parmed_Structure` for the
ParmEd adapter scope.

For an in-memory ParmEd structure, `msm.Iterator` reads selected atom,
group, component, molecule, chain, entity and bond rows. A coordinate
block keeps repeated positions. A native MolSys block retains each atom
once, in source order. The parsed GROMACS topology can also supply
separate molecule occurrences from its templates. See
{ref}`Tutorial_Form_parmed_GromacsTopologyFile`.

Independent copying and subsetting of `MDAnalysis.Universe` and `MDAnalysis.AtomGroup`
preserve represented source data. This includes atom labels and formal charges,
numerical bond orders, long or unknown stored bond type labels and per-bond guessed
flags. External atom selections retain their requested order, with AtomGroup indices
local to that group. Available coordinates, velocities, forces, cells and time follow
selected structures; source data and reader position remain unchanged. Unrestricted
extraction and same-form conversion can explicitly reuse the source with
`copy_if_all=False`. Unsupported selected time axes raise explicitly. These operations
retain declarations without perceiving missing chemistry; provider extensions need their
own preservation contract. See {ref}`Tutorial_Form_MDAnalysis_Universe` and
{ref}`Tutorial_Form_MDAnalysis_AtomGroup`.

An AtomGroup can refer to one atom multiple times. {ref}`Tutorial_Select`,
{ref}`Tutorial_Get` and attribute iteration use positions in that view.
A native MolSys keeps each retained atom once, in parent order. Choose
a single occurrence of each endpoint when reading bond pairs. Without a
bond table, any stored formal charges remain available and connectivity
is unknown. If both are absent, the native chemical domain is absent.

### Configuration in a chemical reference

A native chemical state can hold absolute atom configurations. An absent
field differs from an explicit unassigned value. For a declared peptide
reference use the {ref}`factory contract <Tutorial_Get_Peptide_Chemical_Template>`
and retain the map from its group indices to the observed molecule.
