(user-foundations-support-third-party-bridges)=
# Third-Party Bridges

MolSysMT acts as a form-agnostic bridge across the Python structural biology ecosystem, enabling transparent conversion, query delegation, and topological synchronization between major computational chemistry packages.

---

## Ecosystem Interoperability Architecture

Soft dependencies in MolSysMT are managed centrally through lazy imports enforced by `@dep_digest` (`molsysmt._depdigest`). Optional third-party packages are never imported at top-level module load time. Instead, adapters dynamically detect package availability when a specific object form or file format is passed into API functions.

---

## Supported Ecosystem Packages

Comprehensive matrix of third-party packages bridged by MolSysMT, their target objects, and integration capabilities:

| Library | Primary Data Objects | Bridge Capabilities | Dependency Tier |
| :--- | :--- | :--- | :--- |
| **MDTraj** | `mdtraj.Trajectory`, `mdtraj.Topology` | Inventory and coordinate iteration, serial edits, trajectory slicing, coordinate, time and cell edits, selection translation and file readers. Segment labels belong to the provider topology. Check the conversion report before projecting them onto a native or OpenMM inventory. See {ref}`the resident example <cookbook-resident-mdtraj>`. | Soft Dependency |
| **OpenMM** | `openmm.Topology`, `openmm.System`, `openmm.Modeller`, `openmm.CharmmCrdFile`, `openmm.GromacsTopFile`, `openmm.GromacsGroFile` | {ref}`Parsed GROMACS inventories and cells <cookbook-parsed-top>`, GRO structure blocks with matching boxes, {ref}`CHARMM card iteration and PSF composition <cookbook-charmm-psf-crd>`, force field system creation, OpenMM state extraction, solvation modeling and simulation context bridge. | Soft Dependency |
| **MDAnalysis** | `MDAnalysis.Universe`, `MDAnalysis.AtomGroup` | Trajectory ensemble digestion, selection expression parsing, Universe extraction and conversion to MDTraj with chain and segment labels. | Soft Dependency |
| **ParmEd** | `parmed.Structure`, `parmed.GromacsTopologyFile` | Force-field editing, MOL2 conversion, {ref}`GROMACS TOP preprocessing <cookbook-top-inventory>` and {ref}`access to parsed copies and assignments <cookbook-parsed-top>`. | Soft Dependency |
| **PyTraj** | `pytraj.Trajectory`, `pytraj.Topology` | CPPTRAJ analysis acceleration, trajectory coordinate extraction. | Soft Dependency |
| **BioPython** | `Bio.PDB.Structure`, `Bio.Seq`, `Bio.SeqRecord` | Structural PDB hierarchy parsing, biological sequence alignment, FASTA/PIR parsing. | Soft Dependency |
| **OpenFF** | `openff.toolkit.topology.Molecule`, `Topology` | Small molecule stereochemistry, SMIRNOFF forcefield assignment. | Soft Dependency |
| **RDKit** | `rdkit.Chem.Mol` | Small molecule 2D/3D conformer generation, SMILES parsing (`string:smiles`, `file:smi`), graph topology and {ref}`conformer access <cookbook-rdkit-conformers>`. | Soft Dependency |
| **PDBFixer** | `pdbfixer.PDBFixer` | Protein structure fixing, missing heavy atom and residue rebuilding, terminal capping. | Soft Dependency |
| **CuPy** | `cupy.ndarray` | GPU-accelerated 3D coordinate array extraction and spatial transformations. | Soft Dependency |
| **NetworkX** | `networkx.Graph` | Graph connectivity and {ref}`atom label edits and iteration <cookbook-graph-labels>` over atom and bond rows in node and edge order. | Hard Dependency |

An {ref}`OpenMM Modeller <Tutorial_Form_openmm_Modeller>` can supply its
topology and pose directly to {ref}`PDBFixer <Tutorial_Form_pdbfixer_PDBFixer>`.
The in-memory conversion preserves atom IDs, declared chemistry and coordinate
precision. With a standalone {ref}`OpenMM Topology <Tutorial_Form_openmm_Topology>`,
supply the positions as a length quantity.

The {ref}`optional PATCHR loop refinement <Tutorial_Model_missing_loop_PATCHR_refinement>`
uses OpenMM for restrained minimization. Install both optional tools in the
Conda environment where you run MolSysMT.

---

## Bridge Operation Modes

Interoperability bridge operations follow three execution patterns:

| Pattern | Description | Primary API Methods |
| :--- | :--- | :--- |
| **Zero-Copy View** | Direct array pointer sharing for heavy 3D coordinate and trajectory arrays without memory duplication. | `msm.get(..., coordinates=True)` |
| **Form Adapter Conversion** | Lossless conversion between native MolSysMT objects and third-party classes. | `msm.convert(source, to_form=...)` |
| **Delegated Querying** | Transparent delegation of structural queries and selection syntax translation to underlying engines. | `msm.select(source, syntax=...)` |

---

## Third-Party Helper Extensions

Beyond data conversion and selection translation, MolSysMT provides dedicated helper extensions in `molsysmt.third_party` designed to simplify and streamline workflows when working directly with external tools. Detailed, function-by-function tutorials for these extensions are provided in the **User Guide > Tools > Third-Party** section.

| Extension Module | Target Software | Primary Helper Capabilities |
| :--- | :--- | :--- |
| **`msm.third_party.openmm`** | OpenMM | Helper functions to construct custom OpenMM forces (`add_harmonic_bond_force`, `pin_atoms`, region restraints) and specialized trajectory reporters (`H5MSMReporter`, `StructuresDictReporter`, `TQDMReporter`). |
| **`msm.third_party.tleap`** | AMBER LEaP | Helper wrappers to streamline system parameterization and LEaP script generation. |

For a parameterized OpenMM System, inspect the
{ref}`water constraints <Tutorial_Get_water_constraints>` with its matching
topology. The requested settings and measured terms are separate. Keep
the particle order and include virtual sites.

In OpenMM, force groups identify energy contributions. Context parameters
can be shared across those groups. Use a different named
{ref}`restraint scale <Tutorial_OpenMM_Restraint_scales>` for each set of
mapped particles or torsions that you need to release independently.

Use `msm.view(molsys)` to open a MolSysViewer scene. See {ref}`user-foundations-support-viewers`.

### Prepared models and live parameters

The {ref}`OpenMM cross-selection control <Tutorial_OpenMM_Softcore>` keeps
a verified source model intact and creates an independent System. The
map connects prepared atoms to particles. A live Context holds the
current parameter values, which can be saved in an OpenMM State.
