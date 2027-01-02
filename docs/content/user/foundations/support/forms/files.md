(user-foundations-support-forms-files)=
# Files

MolSysMT supports a comprehensive set of disk file forms spanning native binary files, PDB/mmCIF structures, trajectory binaries, topological definitions, sequence files, and forcefield parameter files.

---

## Native

Use H5MSM for a multidomain archive or a large trajectory. A structure
iterator can stream coordinates. An {ref}`inventory iterator <Tutorial_Iterator>`
holds the selected labels in memory. The three native YAML forms hold
small, human-readable declarations. A YAML query or
iterator reads the whole document into memory. An iterator sees the
snapshot taken when it opens. See {doc}`Native files </content/user/foundations/native_world/files/index>`
for the format specifications.

| Form Name | Extension | Description | Native Handler / Parser | Streaming Support |
| :--- | :--- | :--- | :--- | :--- |
| **`file:h5msm`** | `.h5msm` | Native HDF5 binary container | Modular reader or legacy `H5MSMFileHandler` | Structure chunks, selected inventory snapshots and stored legacy occupancy |

---

## External

MolSysMT supports the following external file forms. Reading, writing and streaming routes vary by adapter:

| Form Name | Extension | Description | Native Handler / Parser | Streaming Support |
| :--- | :--- | :--- | :--- | :--- |
| **`file:pdb`** | `.pdb` | Protein Data Bank file | `PDBFileHandler` | In-Memory Parsing |
| **`file:pdb.gz`** | `.pdb.gz` | Experimental gzip PDB input | `PDBFileHandler` | In-Memory Parsing |
| **`file:cif`** | `.cif` / `.mmcif` | Macromolecular Crystallographic Info | `mmcif.io.IoAdapter` | In-Memory Parsing |
| **`file:cif.gz`** | `.cif.gz` / `.mmcif.gz` | Gzipped mmCIF file | `mmcif.io.IoAdapter` | In-Memory Parsing |
| **`file:bcif`** | `.bcif` | Binary mmCIF file | `mmcif.io.BinaryCifReader` | In-Memory Parsing |
| **`file:bcif.gz`** | `.bcif.gz` | Gzipped Binary mmCIF file | `mmcif.io.BinaryCifReader` | In-Memory Parsing |
| **`file:gro`** | `.gro` | GROMACS structure file | `GROFileHandler` | Iterative Streaming |
| **`file:dcd`** | `.dcd` | CHARMM/NAMD binary trajectory | `mdtraj_DCDTrajectoryFile` | Bounded Chunked Streaming |
| **`file:xtc`** | `.xtc` | GROMACS compressed trajectory | Native Rust | Bounded chunked streaming |
| **`file:trr`** | `.trr` | GROMACS full-precision trajectory | Native Rust | Bounded chunked streaming |
| **`file:tpr`** | `.tpr` | GROMACS compiled run input | Native Rust | Header queries and versioned structural projection |
| **`file:h5`** | `.h5` / `.trj.h5` | MDTraj HDF5 trajectory | `mdtraj_HDF5TrajectoryFile` | Structural chunks and embedded inventory snapshots |
| **`file:h5md`** | `.h5md` | HDF5 Molecular Data trajectory | Native adapter through h5py | Bounded chunked reads of one particle population |
| **`file:mol2`** | `.mol2` | Tripos MOL2 chemical format | Third-Party Adapter | In-Memory Parsing |
| **`file:prmtop`** | `.prmtop` | AMBER topology file | `openmm_AmberPrmtopFile` | Full Topology Parsing |
| **`file:inpcrd`** | `.inpcrd` | AMBER coordinate file | `openmm_AmberInpcrdFile` | Full Coordinate Parsing |
| **`file:mdcrd`** | `.mdcrd` | AMBER coordinates in angstroms | {ref}`MDCRDFileHandler <Tutorial_Form_molsysmt_MDCRDFileHandler>` | Read selected blocks after declaring the atom count and box convention |
| **`file:top`** | `.top` | GROMACS molecule inventory | {ref}`TOP adapter <Tutorial_Form_file_top>` with ParmEd preprocessing | Inventory snapshot with explicit connections |
| **`file:psf`** | `.psf` | CHARMM topology file | `openmm_CharmmPsfFile` | Full Topology Parsing |
| **`file:crd`** | `.crd` | CHARMM coordinate file | `openmm_CharmmCrdFile` | Full Coordinate Parsing |
| **`file:smi`** | `.smi` | SMILES records with optional names | RDKit for graph operations | Atom indices span records in file order |
| **`file:fasta`** | `.fasta` / `.fa` | FASTA sequence records | Biopython | Record and group queries, iteration and conversion |
| **`file:pir`** | `.pir` | PIR sequence records | Biopython | Record and group queries, iteration and conversion |
| **`file:xyz`** | `.xyz` | MolSysMT Cartesian dump in nm with structure and atom counts | Native ASCII reader | Indexed structure blocks |
| **`file:xyznpy`** | `.xyznpy` | NumPy shape record and coordinate array in nm | Native NumPy reader | Memory-mapped structure blocks |
| **`file:sdf`** | `.sdf` | Single-record V2000/V3000, experimental subset | Native CTAB Parser, no RDKit required | One Record |
| **`file:molsys_yaml`** | `.molsys.yaml` | Declarative system YAML specification | Internal YAML Parser | Declarative Parsing |
| **`file:topology_yaml`** | `.topology.yaml` | Declarative topology YAML specification | Internal YAML Parser | Declarative Parsing |
| **`file:structures_yaml`** | `.structures.yaml` | Declarative structures YAML specification | Internal YAML Parser | Declarative Parsing |

Reading a local compressed CIF preserves the source and neighboring files.
The standard reader uses independent temporary storage, allowing concurrent
reads from an input directory without write permission. Temporary artifacts
are removed after success or failure. Parsing remains eager. See
{ref}`Tutorial_Form_file_cif_gz`.

For CIF and BinaryCIF, {func}`molsysmt.basic.has_attribute` checks the
first data block. Use `include_none=True` for a check of form support
without opening the file. To edit an observation, convert to a native
system first. The source files are read-only through {func}`molsysmt.basic.set`.

A native MolSys can supply a new CIF or BinaryCIF file, optionally compressed
with gzip. This coordinate exchange profile supports a shared inventory,
one chemical state, typed covalent connections and biological assembly
operations. Each operation identifies its source chains by label asymmetry
ID. Selecting atoms retains only operations whose chains remain present. A named dataset such
as H5MSM can retain native annotations that this profile omits. Check
the conversion report before using an exported copy.

One CIF or BinaryCIF data block can contain several deposited models. To read
a particular block into `molsysmt.Structures`, `molsysmt.Topology` or
`molsysmt.MolSys`, pass its zero-based position as
`cif_block_index` to {func}`molsysmt.basic.convert`. Atom selections and
structure indices refer to that block. Use `cif_block_index="all"` to address
each coordinate block independently. Use `cif_split_models=True` when the
selected models should keep separate atom axes. These options also apply
to gzip-compressed input. An explicit block with numeric atom indices or
the full atom selection uses the Rust reader with a 512 MiB limit after
decompression. A semantic selection, naming override, strict conversion
or conversion report uses the installed mmCIF provider.

Choose `Structures` for coordinates alone. `Topology` keeps the stable
inventory shared by the selected models. Choose `MolSys` to retain
coordinates and chemical states together. Both inventory targets need
entity and component data. Use `get_missing_bonds=False` to limit the
projection to supported deposited declarations.

For `file:prmtop`, the `ATOMS_PER_MOLECULE` section assigns consecutive
source atoms to molecules. A chain can contain a protein, a separate
ligand and many waters. MolSysMT checks the partition before selection
and preserves it in both native Topology and MolSys. If the section is
absent, the usual native hierarchy rules apply.

For local PDB conversion to `molsysmt.MolSys` or `molsysmt.Topology`, use
`get_missing_bonds=False` to retain only connectivity declared in PDB records.
The file and `PDBFileHandler` routes honor the same explicit choice without
invoking OpenMM. Their existing `True` default attempts optional OpenMM inference;
the legacy reader can retain only declared edges if that engine is unavailable
or fails. Reading coordinates does not establish complete connectivity, bond
orders or a protonation state. See {ref}`Tutorial_Form_file_pdb` and
{ref}`cookbook-pdb-connectivity-policy`.

When exporting a native MolSys, both PDB text and files list each selected
bond in both directions. Each CONECT record holds up to four neighbors.
A reader must combine continuation records for sites with more neighbors.
Use a chemical format such as SDF for ligand bond orders.

Some NMR entries have a CRYST1 line with six blank cell fields. In
`.pdb` and `.pdb.gz` files these models have no periodic box, even when
the trailing Z field is present. A partial or invalid cell raises
`FileContentError`. A complete cell supplies box vectors in nm.

The original PDB file and its parsed handler also expose explicit
crystallographic SMTRY records and unit-cell vectors. Keep the original PDB
source when you need these crystal-image operators. The biological assembly
records describe a separate set of transformations.

The native SDF adapter retains all explicitly drawn hydrogens, ordinary and
explicit aromatic bonds, formal charges, supported radical counts, isotopes
and coordinates. V3000 also retains coordination relationships and endpoint
direction through native dative roles. Legacy blank version markers use V2000
syntax. Explicit valence on integer covalent graphs retains virtual H counts in
ChemicalStates without adding atoms or coordinates; undeclared counts remain
unknown. Aromatic/coordination valence declarations remain unsupported.
Ordinary conversion rejects active stereo flags,
queries and multiple records. No chemical perception occurs on the default
native route. Explicit `stereo_engine='rdkit'` enables the optional CIP provider
for supported tetrahedral and double-bond stereo, without removing source
hydrogens. Enhanced and unsupported stereo remain errors. SD property blocks
need explicit authorization to discard when converting into native objects.
Unselected SDF identity copies preserve bytes after checking only the
single-record envelope, including source chemistry outside the native profile.
Their exact conversion reports certify preservation rather than chemical
validity. Native projection and subset output still require supported parsing.
See {ref}`cookbook-native-sdf` for selections, units and conversion reports.

When reading a `.smi` file as `string:smiles`, you get one string for
a single retained record or a list in file order. A dot inside a record
keeps its disconnected components together. An atom selection acts on
the complete file inventory, including written hydrogens. Whole-file
copies retain the original text. Use a graph or a string destination to
extract a subset. Check the conversion report for omitted record names
and atom maps. See {ref}`SMILES comparisons <Cookbook_SMILES_H>`.
Convert the file directly to `molsysmt.MolSys` to keep the origin of each
supported covalent multiplicity. The {ref}`chemical audit <Tutorial_Chemical_Readiness>`
explains how to inspect the result across records.

## Prepared docking records

`file:pdbqt` reads the experimental native AutoDock4 subset: one rigid receptor
or one ligand tree, with explicit charges and types. The explicit string form
is `string:pdbqt_text`, using the prefix `pdbqt_text:`. Input coordinates and B
factors are angstrom and angstrom squared; the native boundary uses PyUnitWizard.
PDBQT does not contain complete connectivity. A ligand's torsion tree must be
retained separately and explicitly omitted when projecting to MolSys. No
chemical preparation is performed. See {ref}`cookbook-native-pdbqt` for writer
requirements, hydrogen policy, selection, strict reports and unsupported dialects.

An AutoDock `W` site is a generated position. Ordinary chemical conversion
rejects it. Use {func}`molsysmt.form.file_pdbqt.read_hydrated_poses` to keep
those records separately and query the physical ligand by its original
serials. See {ref}`Tutorial_Read_PDBQT_Poses` for the maps and limitations.

For `file:inpcrd`, `msm.get(molsys, element="atom", atom_index=True)`
returns positions on the source coordinate-file axis. A selection such as
`[2, 0, 2]` retains that order and repetition without renumbering. An index-only
query uses header metadata without loading coordinates. These positions do not
provide atom IDs, names, groups, bonds or chemical assignments; those require
a compatible topology. Use `msm.Iterator(path, coordinates=True)` for
the single stored structure. Request velocities and the cell only when
present. The iterator reads the record once. See {ref}`Tutorial_Form_file_inpcrd`.

FASTA and PIR record axes use zero-based chain, molecule and entity indices. Source record
IDs are string labels, independent of their positions. Index queries preserve
selection order and repetitions; an empty file or selection has an empty axis.
The existing optional Biopython reader supplies sequence record counts without
constructing atom-level chemistry. A single query shares the parsed records
across attributes. A later call reads the file again. Use `msm.Iterator`
to visit the groups or the records in batches from a single snapshot.
Each empty record keeps its own position on the record axes.

Convert the complete file directly to `biopython.SeqRecord` to keep record
headers. Multiple records produce an ordered list even when two IDs coincide.
The same list convention applies to plain sequences, which drop the headers.
In a native protein topology, FASTA uses alphabetic chain IDs and PIR
retains the record IDs. Both assign local entity IDs. Asking that
inventory for a single sequence joins the contributing groups. Keep
the PIR records if you need the type annotations.
See {ref}`Tutorial_Form_file_fasta` and
{ref}`Tutorial_Form_file_pir`.

CHARMM CRD supplies positional atom/group metadata through its native topology
conversion, with string atom, group and chain IDs. Atom-index-only queries read
just the header count. A selected native MolSys uses the established sorted atom
order for topology and coordinates together; a coordinate-only Structures subset
retains requested atom order. Empty structure selections remain empty. CRD
coordinates carry units, while absent connectivity, box and time are not inferred.
See {ref}`Tutorial_Form_file_crd`.

Intermediate PDBs used by the `openmm.Simulation` to PDBFixer converter and the
optional PyTraj missing-bond audit are owned by those operations. Managed scratch
is retired after eager reading, on both success and failure; returned in-memory
objects or bond pairs remain usable. Cleanup errors are visible. A separately
requested file output remains a caller-owned result, even in a temporary location.
See {ref}`Tutorial_Form_openmm_Simulation` and {ref}`Tutorial_Get_missing_bonds`.

Simulation PDB export uses its current context pose and box, rather than an older
box stored in the source topology. It converts the single structure box into
OpenMM units before writing; PDB lengths remain in angstroms under other session
unit policies. The source topology is unchanged.

RCSB downloads and PDB-ID/AlphaFold file conversions prepare their data in a
private staging directory beside the destination. They replace the destination
only after download and any requested extraction succeed. An HTTP, streaming or
extraction failure preserves an existing destination; partial staging is retired.
The parent directory must therefore be writable. Cleanup errors remain visible;
an error retiring the staging directory after publication does not roll back the
completed file. These operations do not promise crash durability or rollback after
publication.

The PDB-text and UniProt FASTA adapters can generate output paths when called
without one. They retire those files if writing or closing fails, and transfer
successful results to you. Explicit paths in these two writers remain yours;
a failed direct write can leave partial content for inspection. The high-level
{func}`molsysmt.basic.convert` continues to require an explicit output filename
for file targets. See {ref}`Tutorial_Form_file_pdb` and
{ref}`Tutorial_Form_file_fasta`.

Gzip PDB input uses the same native parser and connectivity policy, with independent
decoded buffers and no decompressed disk file. Source archives and neighbors remain
unchanged. The experimental input adapter supplies native conversions and attribute
queries; it does not advertise compressed writing or streaming. See
{ref}`Tutorial_Form_file_pdb_gz`.

Native PDBQT output can declare a separate presentation (serials, names,
per-atom group/chain labels and optional occupancy/B factors) without modifying
the source inventory or chemistry. Export maps distinguish those written labels
from original source indices and IDs. Caller REMARKs are incorporated before the
final payload hash is calculated; see {ref}`cookbook-native-pdbqt`.


DCD, XTC and TRR whole-file identity conversion uses `output_filename`, just like other
file targets. With all atoms and structures, an omitted destination creates a
private session-owned copy; an explicit destination must differ from the source.
`copy_if_all=False` returns the input only when no destination is supplied.
These byte copies preserve original headers and do not require MDTraj to decode
the payload. They do not validate a trajectory's contents.

DCD, XTC, TRR and H5MD supply positional `atom_index` and
`structure_index` fields. These positions follow the source axes.
Use `structure_id` for stored step labels when available. For TRR and H5MD,
a single numeric query without a mask gathers the selected particle
vectors, times, boxes and step labels together.

For selected atoms or structures, convert DCD, XTC or TRR to
`molsysmt.Structures` or H5MSM. To write a selected XTC, convert the native
structures to a new trajectory path. TRR can write selections directly and
preserve each record's original precision and optional atom vectors. XTC and
TRR paths use native codecs. DCD and the explicit MDTraj reader forms require
MDTraj. Queries of caller-owned MDTraj readers preserve their position. See
{ref}`Cookbook_Copying_Disk_Systems` and {ref}`Tutorial_Form_file_trr`.

A GROMACS TPR holds both the starting structure and the compiled run input.
`msm.convert()` can project its structural inventory. To prepare a runnable
TPR from a parameterized native system, use
`msm.third_party.gromacs.prepare_tpr()` with an explicit MDP. For a supported
compiled potential, `msm.third_party.gromacs.import_tpr_parameters()` attaches
the particle table to a native `MolSys`. Keep the compiled file and its
returned particle map. With `msm.third_party.gromacs.evaluate_tpr()`, you can
reuse that TPR for a selected series of trajectory coordinates and return
forces in the source atom order. See {ref}`Tutorial_Form_file_tpr`.

A deposited polymer sequence can include positions without coordinates. PDB
SEQRES declares the monomer order. PDBx can also declare chain-specific PDB
and author numbering for each position. Retain the source declaration alongside
any extracted native inventory to preserve this distinction.
See {ref}`Tutorial_Get_Deposited_Sequence`.
