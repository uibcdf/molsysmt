(user-foundations-molecular-system-definition)=
# The Molecular System

**MolSysMT** (*Molecular Systems Multi-Toolkit*) defines a **molecular system** as an abstract physical and chemical model representing a collection of atoms, groups, molecules, or macromolecular assemblies along with their structural, topological, mechanical, and chemical properties.

Crucially, in MolSysMT a molecular system is **independent of its underlying data representation or file format**. A system can be represented by a PDB file on disk, a BinaryCIF file, an OpenMM `Topology` object in memory, an MDTraj `Trajectory`, a ParmEd `Structure`, a native `molsysmt.MolSys` object or a `molsysmt.MolSysDict` representation. While these forms may carry different levels of detail or subsets of attributes—for instance, an OpenMM `Topology` contains structural connectivity but no atomic coordinates, whereas an MDTraj `Trajectory` contains coordinates but may lack certain force field metadata—MolSysMT treats all of them as representations of molecular systems. A calculation still requires its documented attributes and supported route.

---

## The Form-Agnostic Paradigm

Traditional molecular modeling workflows often tie analysis scripts to specific software libraries or file formats. MolSysMT eliminates format lock-in by placing **form agnosticism** at the core of its architecture:

- **Form-Agnostic Functionality**: Virtually all functions in MolSysMT are form-agnostic. Whether querying, selecting, comparing, or building systems, functions accept any supported input form transparently. Only internal helper functions within the form-specific `molsysmt.form` submodules are form-specific by design.
- **Transparent Interoperability**: Data is read or converted on-the-fly only when necessary, minimizing memory overhead and execution latency while ensuring seamless integration across software ecosystems.
- **Fidelity Verification**: When converting between different representation forms, MolSysMT validates schema compatibility and reports structural or topological omissions explicitly via preflight fidelity reports.

---

PDB serialization requires both atom identity and Cartesian positions. A
topology-only object therefore needs a compatible coordinate quantity supplied
by the caller. Selecting atoms must select their positions on that same source
axis; a representation change cannot establish correspondence between unrelated
arrays. Native PDB writing converts lengths to angstroms and can retain multiple
structures. See {ref}`Tutorial_Convert` for the concrete conversion arguments.

An explicitly tagged molecular string can identify its representation before
its payload is parsed. The corresponding form detector must still confirm the
candidate. Recognizing a form does not establish valid syntax, complete chemistry
or suitability for a calculation; those are separate reading and method contracts.
See {ref}`Tutorial_Get_form` for examples.

## Coordinate transformations

A rigid translation moves every atom in its moving population by the same
vector within a structure. The population defining the source center can be a
subset of those atoms. A destination can be an explicit physical point or the
initial center of another population; that target may overlap the moved atoms.
These populations have distinct roles and do not establish atom-to-atom
correspondence. Coordinate-only forms support index-based positioning without
requiring a topology. See the {ref}`centering tutorial <Tutorial_Center>` and
{ref}`placement recipe <Cookbook_Placing_Selected_Centers>` for concrete choices.

Displacing away from a center has two meanings. An automatic direction adds an
offset to an existing separation; an explicit direction places the source at an
offset from the initial reference center. Both use a fixed snapshot of the
reference. Undefined directions and unsupported structure populations reject
before coordinate publication, preserving the system and its stored analyses.
See {ref}`Tutorial_Move_away` for the supported single-structure scope.

A plane reflection preserves distances within the reflected population and
reverses handedness. The scale or sign of a finite nonzero plane normal does
not change that plane. It edits coordinates while preserving stored chemical
assignments; see {ref}`Tutorial_Flip` for plane points and selected scopes.

Sequence-guided structural alignment also distinguishes atom populations from
group correspondence. Its public selections address atoms on each system's own
axis; the sequence layer projects them to original amino-acid groups. Selected
atoms in identically aligned group pairs are matched by name, and complete query
components move. The original reference structure remains a fixed coordinate
snapshot during in-place self alignment. See
{ref}`Tutorial_Least_rmsd_align` for ownership and selection examples.

## Architectural Layers

A complete molecular system in MolSysMT is composed of four non-exclusive, complementary architectural layers:

### 1. Topology Layer
Defines the stable atom inventory and hierarchy (`atoms`, `groups`, `molecules`, `chains`, `entities`, and `bioassemblies`). Covalent bonds, connected components and chemical assignments belong exclusively to the independent `ChemicalStates` domain; Topology has no chemical facade.

### 2. Structure Layer
Defines spatial geometry, temporal evolution, and structural properties—including 3D atom coordinates with shape `(n_structures, n_atoms, 3)`, periodic box vectors with shape `(n_structures, 3, 3)`, simulation time points, and structure indices or IDs.

### 3. Molecular Mechanics Layer
Defines force field parameters and mechanical attributes required for energy evaluation and simulations (e.g., atomic partial charges, formal masses, force field atom types, non-bonded parameters, and harmonic term constants).

### 4. Chemical State Layer
Defines state-dependent chemical variations, including covalent bonds, bond orders, component membership, protonation states, tautomeric forms, and stereochemical assignments (`R`/`S`, `E`/`Z`). A native `MolSys` exposes the collection as `molsys.chemical_states`; `Topology` does not expose a `chemical_states` property. Each state uses the collection's atom-index domain, aligned with topology when it is present. A standalone `ChemicalStates` collection specifies that domain by atom count alone. Associations between structures and states belong to `MolSys`.

An experimental partial `MolSys` may combine independently optional topology,
chemical states, structures, molecular mechanics and named interaction analyses.
An interactions-only system is valid. Each
analysis declares atom and structure index domains even when both topology and
structures are absent. `MolSys.extract` can use explicit atom and structure
index lists for such a system; when a domain is undeclared, extraction on that
axis raises an error. `msm.get` reports data from the domains
present, while `msm.has_attribute` reports attributes of an absent domain as
unavailable. A topology without chemical states does not claim zero bonds:
its chemistry is unavailable. In development source, public `msm.convert`
and `msm.h5msm.write` default to H5MSM 1.0. Its modular schema preserves
supported partial systems, declared domain associations and original producer
records, including the bounded experimental mechanical domain. Reading stored
assignments does not certify a force-field parameterization. The
{ref}`H5MSM 1.0 guide <user-tools-form-h5msm-10>` distinguishes implemented
source support from the pending stable-format freeze and installed qualification.
Readers also support older implemented versions. Explicit 0.5 output excludes
stored mechanics; explicit experimental 0.6 preserves its bounded mechanical
profile. See {ref}`user-tools-form-h5msm-06` for that version's limits.

---

## Independent Analysis Results

Available chemistry and validated chemistry are different properties of a
model. An experimental read-only assessment with
`msm.physchem.get_chemical_readiness()` reports stored field coverage and limited
consistency checks for one selected state and structure. Missing fields and
ambiguous state associations remain unknown; the assessment does not repair
the system. Its {ref}`chemical readiness guide <Tutorial_Chemical_Readiness>`
explains why stored formal charges, bond orders or H counts alone do not
certify protonation, valence or readiness for a downstream calculation.
Integer bond orders can carry their own explicit or inferred origin on each
state-local bond row. The audit reports unknown order origins as unassessed.

For grouped residues, `msm.build.get_residue_chemical_coverage()` adds a bounded
comparison against exact supported templates. Unsupported groups appear explicitly
as unassessed, and modified residues retain their own chemical identity. Its
{ref}`residue coverage guide <Tutorial_Residue_Chemical_Coverage>` explains why
heavy-atom completeness and candidate H inventories do not establish environmental
protonation, terminal context or repair quality.

An explicit preparation operation can fill
missing chemical assignments on an independent system through a declared
template-to-source atom map. It preserves the source pose and identity, rejects
conflicting assignments and keeps a detached preparation report. It does not
generate missing hydrogens or certify the selected template. See the
{ref}`chemical-template guide <Tutorial_Chemical_Templates>` for this experimental
boundary. Chemical changes invalidate named interaction observations on the
prepared copy; the original input remains unchanged.

Some analyses produce data associated with a molecular system without changing
its topology or structures. The experimental `molsysmt.Interactions` class is
one such result: it records chemically classified observations and the source
atom and structure indices they refer to. A native `MolSys` can hold several
named analyses in `molsys.interactions`; its extraction methods remap their
indices. Each analysis declares which atom relationships and structures were
searched, so an evaluated structure with no matches has a defined scope.
An observed disulfide candidate does not establish a covalent bond.
A temporal summary uses the evaluated structures in its sampling scope.
Evaluated structures with no matches contribute to its denominator, while
unevaluated structures have unknown presence. See the
{ref}`worked example <cookbook-comparing-interaction-presence>`.

Derived directional sites are another kind of analysis. Chemical recognition
identifies candidate atoms; a local geometric model proposes directions, with
explicit multiplicity and unsupported or undefined outcomes. A recognized
acceptor is not itself a measured lone-pair direction. Observed donor-to-hydrogen
directions require indexed hydrogen coordinates. These detached hypotheses
neither change chemical states nor become named interaction analyses automatically.
Hydrogen-bond site recognition, local directions and occurrence detection are
independent tools grouped under `interactions.hbonds`. Candidate sites and
directional hypotheses can be obtained without first detecting any bonds.
See the {ref}`site-direction guide <Tutorial_Get_hbond_site_directions>` for the
experimental bounded models and their source-index correspondence.
See {doc}`Querying interaction results
<../../tools/interactions/result>` for its current query behavior.

---

## Single vs. Multiple-Item Systems

A molecular system in MolSysMT can be instantiated from a single item or built by combining multiple items:

- **Single-Item System**: A system represented by a single container file or Python object (such as a PDB file, an `.h5msm` file, or a `molsysmt.MolSys` object). A single-item system does not need to contain every possible attribute; it may represent a partial model with missing attributes, which is completely valid—it is simply the molecular system as currently defined.
- **Multiple-Item System**: A system constructed by combining multiple complementary items—for example, pairing a topology file (`.prmtop` or `.psf`) with a coordinate or trajectory file (`.inpcrd` or `.dcd`). MolSysMT merges these complementary items into a single unified molecular system.

An AMBER `.prmtop` and `.inpcrd` pair shares an atom axis in source particle
order. A selection on the combined system applies to both domains.
An `openmm.AmberInpcrdFile` conversion represents the complete coordinate
record. Use `molsysmt.Structures` for a coordinate selection.
Topology projections support subsets. A parameterized AMBER OpenMM
`System` requires the complete particle inventory in source order.
