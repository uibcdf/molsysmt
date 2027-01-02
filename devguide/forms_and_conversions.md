# Forms and Conversions

This document defines the current adapter and conversion contract. Historical
adapter implementation notes are archived under `archive/assessments/`.

## Choosing a native route

Check the smallest compatible native domain before adding a new converter.
Use Topology for stable inventory, Structures for coordinate series,
ChemicalStates for chemical assignments with sufficient context and MolSys
for joined domains. Supply additional context explicitly.

For an ordinary single source, [resolve the destinations](../molsysmt/_private/conversion_route.py)
from the live adapter registry. Prefer a registered direct converter. A
fallback through MolSys requires both registrations. Resolve the output
form once and pass the path to the final writer only. Consume explicit
element indices on the adapter that selects the source inventory. The
next adapter receives all retained atoms and structures. Preserve the
dedicated H5MSM writer and its choice of native input, including isolated
domains. Complementary sources and source naming have their own rules.

### Preserving staged builder data

An unselected builder copy uses the native copy contract. For an atom or
structure selection, extract from the borrowed query view and retain the
set of chemical states awaiting reconstruction. A second builder remains
editable. A MolSysDict carries the selected declarations. Only the MolSys
destination finalizes the system before selection. For example, selecting
two atoms from a three-atom builder can give two unknown component
memberships in the editable copy and two known positions in the final
MolSys. Selection is independent of whether construction has taken place.

The [cross-domain tests](../tests/form/molsysmt_MolSysBuilder/test_cross_domain_access.py)
check all three destinations, both traversal axes and the recorded adapter
positions. They also exercise accepted stable label edits and rejection
of component edits through a builder. A mixed read never grants write
access to a temporary view.

### Checking a native route before conversion

The OpenFF and RDKit [preflight checks](../molsysmt/_private/conversion_report.py)
consult the same destinations without running the converters to construct
an intermediate system. Inspect selected atom labels, assignments,
conformer counts and cell presence on the source. Distinguish a label
lost at native import from a charge omitted by the final export. A
selected zero charge is an assignment. An unassigned atom carries no
charge to lose. Keep this coverage partial. Neither the existence of
an adapter nor a complete transfer follows from an empty issue list.
See the [registry and axis tests](../tests/form/rdkit_Mol/test_openff_bridge.py)
and [pre-write checks](../tests/form/rdkit_Mol/test_chemical_metadata.py).

Run `python devtools/scripts/audit_native_conversion_routes.py --routes`
for the graph. It counts nonidentity pairs with neither endpoint in the
`molsysmt.` namespace. A pair can have paths through several domains.
The [combined inventory](conversion_execution.md#reproducing-the-combined-inventory)
shows which legs have assigned cases. Reachability leaves required
arguments, dependencies, loss and runtime behavior untested.

Use `--runtime-bridges --repetitions 5` to check the
[OpenMM runtime routes](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#openmm-runtime-routes-through-native-domains).
Distinguish the periodic cell on a Simulation's declared topology from
the current cell in its Context. A native snapshot has the latter.
The direct Topology export keeps the declared cell and insertion codes.
Converting selected OpenMM inventories to native Topology or MolSys reports
omitted insertion codes. Direct State projections report omitted captured
fields, including forces, energy and the simulation step. XYZ also drops
the cell, time and velocities. Recorda retains the step and the list of
omitted fields on the snapshot leg. Keep the original State when its full
captured contents are needed.

Use `--pilot --repetitions 5` to compare public routes from MDTraj. Each
variant starts from the same original trajectory. Apply the selection on the
first leg only. The second receives the retained axes. For PDBFixer, inspect
`output_options` to distinguish the native default chain name from explicit
`pdb_chain_id="chain_id"`. Keep the default comparison visible. The script measures
median elapsed time after warmup and a separate Python allocation peak.
Backend allocations and process RSS need separate measurements.
See the [execution report](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#resident-atom-axes-and-native-routes).

Use `--resident-bridges --repetitions 5` for [OpenMM, MDTraj and MDAnalysis](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#resident-openmm-mdtraj-and-mdanalysis-routes).
The control compares six registered conversions with explicit native
compositions. It checks source labels, bonds, charges, coordinates and
cells. Compare stored time separately from MDTraj's implicit numbering.
Standalone native Topology requires unique positions and carries stable
inventory only. Joined MolSys projections include the chemical domain.

Use `--pdb-xtc --repetitions 3` for the [selected trajectory comparison](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#reusing-the-pdb-reference-within-one-conversion).
A private PDB reader can serve selection and materialization in the same
conversion. Release it on both success and failure. A later conversion
reads the current contents of the file. A caller who requests a PDB
handler owns its lifetime.

Use `--trajectory-metadata --repetitions 7` for [XTC and DCD metadata](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#selected-xtc-and-dcd-reads).
The control reads the bundled rhodopsin and villin trajectories through
both paths and borrowed handles. It counts structures and coordinate bytes
delivered by MDTraj in a separate instrumented call. Disk traffic depends
on the codec, index construction, seeks and the filesystem cache.

When a query repeats atoms and the intermediate inventory keeps each
atom once, also try selecting on the final leg or projecting the original
query into the retained positions. The [PDB comparison](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#mdtraj-readers-and-compressed-pdb)
checks both alternatives. Apply each structure selection exactly once.
Check the cost of materializing unselected data before adopting late selection.

Prefer a shared native implementation when both legs preserve the contract
and resource costs are acceptable. Direct adapters can delegate to an
existing inventory or engine operation. Keep them for measured cost,
streaming, or information that a native projection cannot retain. Before
retiring a route, compare each path with its source independently. Check
labels and IDs, bond endpoints and metadata, chemical-state assignments,
structure order, time, boxes, precision, units, ownership, inference and
diagnostics. Include serialization, Recorda and dependencies where applicable.

OpenMM and MDTraj resident inventories retain each selected atom once in
source order. A companion array follows that order. Independent structure
indices can still repeat. OpenMM coordinate arguments can describe the full
source or an already gathered population in source order. The MDTraj topology
constructor requires a full input axis, so composition projects its topology
to the already gathered population before construction. Coordinate-only
queries retain their own order and multiplicity contracts.

For resident MDTraj, [inventory tests](../tests/form/mdtraj_Topology/test_inventory_values.py)
check actual labels, assignments, connectivity and counts. A chain ID
can be present without a chain name. Reconstructing chain types during
import preserves chain membership and IDs. The same convention applies
to queries combining several fields. MDTraj has no independent structure
ID. A requested structure position always refers to the original axis.

[Edit and iterator tests](../tests/form/mdtraj_Trajectory/test_resident_access.py)
distinguish serial edits on the shared topology from trajectory edits.
Select distinct destinations for writes. Convert units before assigning
float32 positions or times in ps. Preserve the clock's fractional part.
Check the round trip through lengths and angles before assigning a cell.
Creating or removing cells requires the entire structure axis. On one
trajectory, prepare all fields before publishing any edit. A rejected
cell leaves shared serials, positions, times and RMSD traces intact.
Both forms use the same inventory cursor. It snapshots its selected
fields, including repeated bond pairs and component memberships.
Inventory predicates request an empty structure axis. Coordinate blocks read from the
live trajectory, so keep the input stable until traversal ends. All
implicit structure indices are generated one block at a time. The
`mdtraj.Trajectory` output route converts a fresh object for each block,
including the final partial block.

MDTraj HDF5 paths and readers use the same two contracts. For resident
conversions, read each distinct contiguous run of structures once per
projection, then restore the requested structure order. Query-only
coordinates and velocities also restore the requested atom axis after a
sorted unique provider read. Empty atom selections keep the system fields.
Borrowed handles retain their cursor on success and failure. These eager
projections materialize their result. Use the
[iterator](SCALABILITY.md#mdtraj-hdf5-structure-iteration) for streaming.

For one MDTraj HDF5 path or reader, a flat numeric atom query can combine
atom, group and chain labels with vectors, source positions, time, cell,
temperature and energies. The [query tests](../tests/form/mdtraj_HDF5TrajectoryFile/test_joint_queries.py)
check record reads, cursor restoration, ordering, missing fields and
units. Check the structure axis on the reader before passing only the
atom selection to the embedded topology. A file without topology still
has a particle count and positional indices. Distinguish missing serials
or chain IDs from labels that literally spell `None`.

Field discovery checks the dataset names. A box requires both lengths and
angles, and total energy needs both components. A system-only time or
energy read may fetch one placeholder atom because MDTraj decodes fields
together. Masks, selection expressions and other inventory requests retain
their standard adapter routes. Reading fields leaves the Recorda conversion
boundary unchanged.

Keep the direct trajectory and topology adapters. Topology alone lacks
state-owned bonds. A joined MolSys can supply these bonds, but a series
of boxes cannot be assigned to one OpenMM topology without choosing a
structure. See the [HDF5 comparison](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#mdtraj-hdf5-route-comparison).
The resident `mdtraj.Trajectory` routes support coordinate-only input
with numeric atom and structure selections. The bounded structural audit
inspects stored datasets without reading trajectory rows. It reports
omitted velocities, temperature and energies, and time synthesized from
source positions when no measured time is stored.
The [Tier 1 baseline](../devtools/data/tier1_conversion_fidelity_baseline.json)
records the direct reader-to-trajectory edge with this bounded preflight scope.

### Checking GROMACS topology routes

The [file reader](../molsysmt/form/file_top/_inventory.py) expands
`[ molecules ]` in order. Its ParmEd preprocessor resolves includes and
macros with `FLEXIBLE` defined. Read the main TOP at its original location.
A byte copy does not carry included files. Preserve local atom and group
IDs as string labels. Repeated molecules have distinct indices.

The native inventory accepts unresolved force-field terms. A MolSys
retains working charges where supplied, atom type labels and partial
explicit connectivity. The chemical subset includes bond functions
1–5, 7 and 8, type 1 constraints and the two O–H connections in SETTLE.
Keep special pairs, exclusions and distance restraints out of the graph.
The reader refuses dual-state atom rows and intermolecular sections.
A Topology projection keeps only the stable inventory. Report a lost
edge only when its endpoints survive the selection. The inventory
iterator takes a snapshot. A setter cannot edit the TOP. The
[187L control](../tests/form/file_top/test_inventory.py) compares
occurrences and edges with the compiled TPR, without testing energies.

Reading a `file:top` as `parmed.GromacsTopologyFile` and writing that
form to `file:top` require the complete atom inventory in source order.
Both accept `"all"` or explicit source-order indices and refuse structure
selection. Check the request before opening the destination. The parsed
topology can supply a selected, detached `parmed.Structure` with the
provider's retained interaction terms. Its atom selection keeps each
position once in source order.

The `parmed.GromacsTopologyFile` route through MolSys can carry the
covalent graph and working charge column. Use conversion preflight on the
parsed topology to detect discarded parameter families. In the
[two-copy control](../tests/form/parmed_GromacsTopologyFile/data/two_copies.top),
the native projection omits the selected explicit 1–4 adjustment, bond
coefficients, supplied masses and Lennard-Jones parameters. The native
route also carries ParmEd's missing serial marker `-1` where the direct
OpenMM and MDTraj exports use one-based source positions. Retain direct
routes for these two destinations and for parameter-bearing ParmEd
projections. These checks cover topology and parameter transport.
Run the comparison with
`python devtools/scripts/audit_native_conversion_routes.py --gromacs-bridges --repetitions 5`.

### Querying parsed GROMACS readers

For `openmm.GromacsTopFile`, check the ordered molecule list and atom
count of every copy against the parser's expanded inventory. For
`parmed.GromacsTopologyFile`, compare names, group boundaries, atom types
and bond neighbors with the retained templates. Require a unique match at
each offset. Use native group inference on incomplete or ambiguous evidence.
Record the source rule, effective membership and molecule count under
`gromacs_occurrences` before a native selection. Do not infer molecule
boundaries from a chain label or a connected component alone.

Both adapters support inventory iteration and refuse in-place editing.
OpenMM exposes the optional static cell. Its raw bond labels can be missing
even when the native import interprets a declared link as covalent. Keep
coverage partial and avoid guessing bonds. ParmEd can carry coordinates,
cells, B factors and working atom assignments. Compare
[all declared fields](../tests/form/parmed_GromacsTopologyFile/test_reader_fields.py)
on the two-copy input. Check cell lengths separately from `box_shape`,
which currently classifies mean angles only. The existing
[add-on contract](../tests/molsysviewer_molsysmt/test_pbc_tools.py)
includes this convention. Retain it for 1.0. Three mean right angles yield
`cubic`, including for the 2 × 3 × 4 nm orthogonal cell and for two
structures with compensating deviations from right angles. Inspect the
lengths and angles of each structure to determine its geometry. A change
to the label requires a separate decision with MolSysViewer.

A complete reader copy keeps independent templates where supplied.
Project to a different form for atom subsets. A plain ParmEd Structure
retains selected interactions but loses source templates. Report the loss.
In the [reverse direction](../tests/form/parmed_Structure/test_gromacs_projection.py),
lend ParmEd a detached graph and attach all requested coordinates and
cells after construction. Preserve order and repeats on the structure axis.
An empty structure selection drops both fields. Record original positions
and effective pair defaults. A rebuilt topology cannot recover original
include files, molecule declarations or the original parameterization recipe.

### Reading AMBER INPCRD records

The [restart control](../tests/form/file_inpcrd/test_getters.py)
compares both a path and an OpenMM reader against the original positions,
velocities and box. Position zero is the single stored structure.
The path opens once per cursor. The selected atoms, including repetitions,
apply to both particle arrays. Presence checks distinguish optional fields
from their declarations. An absent velocity array returns None on read.
Keep the restart record separate from its molecular topology.

### Reading AMBER MDCRD records

Use `msm.convert(path, to_form="molsysmt.MDCRDFileHandler", n_atoms=n, box_shape="none")`
for a coordinate-only stream. For records with three trailing lengths,
`"orthorhombic"` requires independent evidence of right angles. A complete
file copy requires neither input. The raw path alone cannot support
position queries. See the [ambiguous one-particle case](../tests/form/file_mdcrd/test_layout.py).

The [reader](../molsysmt/native/mdcrd_file_handler.py) opens an uncompressed
file with one title line, uses the fixed `10F8.3` stride, and checks the
first and requested structures. Each block uses one file handle and a
single-record decoding buffer in addition to the selected output. A
changed file requires a new reader. Query and iterate on the bound
form. The atom and structure selectors preserve request order and
repetitions. There are no groups, atom labels, measured times or stored
structure IDs. Copying a reader retains the same path. Editing requires
a resident projection.

A direct projection to `molsysmt.Structures` accepts the same layout
inputs and positional selections. The bound reader reaches MolSys and
H5MSM through Structures. Preflight flags a discarded nonempty title.
Recorda stores the layout, source unit, counts and omission flag. The
source is in angstroms and the default output unit is nm.

## Form adapter contract

Form adapters live under `molsysmt/form/`. Each adapter module defines:

- `form_name`;
- `form_type`;
- `form_info`;
- `attributes` and `has_attribute`;
- applicable topological, structural, or general piping targets;
- `_convert_to`, mapping supported target form names to converter callables or
  lazy converter-module names.

Detailed file layout and dependency rules are defined in
`form_adapter_implementation.md`.

An adapter that exposes `extract` must accept the dispatcher contract:
`item`, `atom_indices`, `structure_indices`, `copy_if_all`, and
`skip_digestion`. A form that cannot represent one of the requested axes must
raise a MolSysMT catalog error naming the form; it must not leak a Python
signature error or silently ignore a non-`all` index. Sequence-only forms may
map `atom_indices` to their positional residue tokens at this boundary and keep
a `group_indices` alias for converters that operate explicitly at group level.

Extraction must preserve system-level metadata while subsetting every field on
the selected axis. Capability declarations, presence checks, getters, and form
detection must agree on those fields: an adapter cannot advertise per-atom
attributes while its detector rejects an object containing them.

### Four checks per form

Run `python devtools/scripts/audit_form_attributes.py --access` for the
static inventory across the whole registry, including optional engines.
Use `--form molsysmt.StructuresDict` to limit it. A candidate is a place
to test. A callable can delegate to a refusal, depend on an unavailable
engine or implement just one schema. The two iterator columns describe
adapter factories. The common positional iterator can enumerate selected
atoms without a topology factory.

Use the [combined inventory](conversion_execution.md#reproducing-the-combined-inventory)
to review the same access declarations alongside conversion alternatives.
The read, write and iterator owners can differ on a single form.

For each fixture, keep independent evidence for the following operations.

| Operation | Positive control | Failure or preservation control |
| --- | --- | --- |
| Conversion | Execute direct and public routes, check identity, units, selection and readback. Compare against a native route when deciding whether to keep an adapter. | Check the source, losses, exact preflight scope and the existing destination after refusal. |
| Read | Compare availability, individual and grouped getters at the intended element. Use stored values and native domains as independent checks. | Distinguish absent fields, zero, null, empty selections and unsupported element levels. |
| Edit | Write a nontrivial value and read it back at the same and related levels. Reopen a saved copy where supported. | Check untouched axes, invalid edits, read-only forms and state selection. Never edit an unpublished temporary owner. |
| Iterate | Compare concatenated results to explicit selections on each supported axis. Keep old chunks, change stride and use a short final chunk. | Check empty input, unavailable axes, source cursor restoration and resource ownership. Establish whether reading is resident or bounded. |

[ChemicalStates and ChemicalStatesDict](../tests/form/molsysmt_ChemicalStates/test_inventory.py)
convert whole collections in either direction and make independent
copies by default. Use `get` to select rows and `set` to edit a field
in one state. [Recorda](../tests/basic/test_recorda_call_provenance.py)
records the conversion leg and the assignment's element, positions and
state. The [inventory cursor](SCALABILITY.md#native-inventory-iteration)
snapshots the reference state. Read-only projections add no editing or
reconstruction event.

The [H5MSM label controls](../tests/form/file_h5msm/test_selected_atom_columns.py)
check the null mask and text separately. A missing ID, name or type reads
as `None` in full and selected atom queries and inventory cursors.
The nullable column itself preserves its original storage type.

Record skipped providers and unresolved comparisons separately. Keep
single-field checks even when a grouped getter can fall back to native
conversion. A route has to deliver the asserted values to qualify.
See the [YAML routes](../tests/conversion_truth/test_declared_yaml_edges.py),
[declarative access](../tests/basic/test_declarative_access.py) and
[index assignments](../tests/basic/test_native_index_assignments.py).

### Native YAML boundaries

Whole-document identity conversions preserve bytes. A projection applies
the native selection rules before serializing. Stable inventory follows
source order. Standalone structural arrays preserve ordered atom positions.
Both structural routes preserve repeated structure positions. Validate
aligned series before writing. Version 0.2 structural YAML now retains
temperature and both energy terms as physical quantities. The three
native writers share the preflight profiles of their dictionary encoders.
Check for bioassembly loss on the Structures route and stored mechanics
on the MolSys route. An exhaustive profile on these writers does not
certify every external document or arbitrary metadata.

Queries reuse parsed input only within one call. A declarative cursor
decodes each input into its resident native domain at construction.
Chunking bounds the returned observations. Use the file-backed trajectory
readers for bounded input memory. YAML paths are read-only in `msm.set`.

## Discovery and dependencies

Adapters are discovered lazily. Optional dependency ownership is defined by
`molsysmt/_depdigest.py`; adapters must not introduce their own competing
dependency registry. Soft dependencies are imported inside guarded functions,
never unconditionally at module import time.

### How a form is known without importing its adapter

Laziness here is a property that has to be built, not assumed. A form's name used to live
inside its module as `form_name`, so learning it meant importing the adapter -- and the
registry needs every name before it can answer anything. Any question about forms therefore
imported all 89 adapters and the third-party libraries behind them: measured at 3.9 s and
1123 modules for a single `get_form` call on a string.

Each `molsysmt/form/<adapter>/` now carries a **`form.json`** declaring its identity: the
form name, the category (`file`, `string` or `class`), the file extension, and -- for forms
holding an instance of a class -- the `(top-level module, class name)` an item of that form
has. `molsysmt/form/catalogue.py` reads all of them with one `os.scandir`: **2.35 ms, once
per process, importing nothing**.

The form registry uses DepDigest's `DeclaredRegistry` with
`load_policy="adapter"`, requiring published DepDigest >=0.15.1. Declarations
come from the host catalogue. Enumerating names and normalizing known target
names does not import adapters. A module lookup loads the requested adapter;
its own imports and the requested conversion can load further required modules.
Converter submodules remain independently lazy. Iterating registry values or
inspecting every adapter's callable capabilities intentionally loads adapters.

DepDigest owns module/failure caches, dependency visibility, diagnostics,
refresh and explicit discovery. The catalogue delegates module lookup to that
registry and keeps no competing implementation cache. Real import failures
propagate with their original cause; retry is explicit. Current configuration
can hide soft capabilities. All-capability inspection may expose an importable
adapter without its optional engine, but scientific execution still requires
the guarded engine. Case normalization and tolerated native target spellings
are resolved before asking whether a target is a molecular item.

Manual implementations, overrides and removals are respected by catalogue
lookup and dispatch. Uncatalogued identities are considered after built-in
detectors fail to match. Host admission still requires an explicit support tier;
registering an adapter does not certify its scientific criteria or conversions.
Undeclared filesystem plugins require explicit provider discovery.

Concurrent value lookups on the shared registry serialize through initialization
and use the same cached implementation or failure. Mutation, discovery,
retry/refresh and configuration changes require external exclusive coordination.
An initializer must not wait for another thread needing that registry; arbitrary
cycles between registries, imports and threads are outside the provider guarantee.
This loader contract does not make arbitrary molecular edits thread-safe.

The owning provider contracts are uibcdf/depdigest#34, #36 and #39. Consumer
adoption and bounded measurements are recorded under
[uibcdf/molsysmt#382](pending_proposals/first_conversion_triggers_full_form_registry_loading.md).

Three consequences worth knowing before changing anything here:

- **The class key is compared as strings.** Recognising an `openmm.Topology` never imports
  OpenMM; only acting on it does. This is what lets `get_form`, `is_item`, `is_file` and
  `is_string` answer in single-digit microseconds.
- **A form's category is readable in its name**, and `form_type` matches that prefix for all
  89 forms. The indexes rely on it, and
  `tests/basic/test_get_form_battery.py::test_form_type_matches_the_name_prefix` enforces it.
- **`form.json` is generated**, by `devtools/scripts/generate_form_declarations.py --write`,
  which imports the adapters once, offline. Nothing at runtime does, and a declaration that
  stops matching its module fails the suite.

Adapters accepting multiple class names declare `item_class_keys` as string
pairs in their module metadata, including the primary class. The declaration
generator retains these aliases. They must not exist only in a hand-edited
`form.json`, where regeneration would erase them. Runtime catalogue recognition
and regeneration are guarded by
`devtools/tests/test_generate_form_declarations.py`.

`molsysmt/basic/get_form.py` resolves from those indexes and imports **one** adapter to
confirm: the index says which detector is worth asking, the detector still decides. Only
when no index can decide does it sweep, and then only the category that could apply -- an
object that is not a string can never be a file or a string form.

`tests/basic/test_get_form_battery.py` is the safety net: it builds a real item of every
form it can reach, asserts each is detected as exactly itself, and its census fails when a
form declared in `molsysmt/form/` is neither exercised nor recorded as unreachable with a
reason. A new adapter cannot enter the catalogue without someone deciding how it is
detected.

## Conversion resolution

Complementary inputs regenerate positional atom/structure indices. These are not
scientific series copied from an off-axis reference and do not constitute lost
observations. Real off-axis time, velocities or other structural observables
still warn when no on-axis input can supply them. Incompatible trajectory counts
remain errors; this distinction changes no coordinate or atom correspondence.

### UniProt and AlphaFold DB identifiers

Use the [UniProt record reader](../molsysmt/form/string_uniprot_id/_entry.py)
for accessions. A response must contain one FASTA record with the requested
accession in its first token, either alone or in an `sp` or `tr` header.
The FASTA writer preserves the received text, including line endings.
Use the same record for the sequence topology. The first header token
names the chain and molecule. The full header names the entity. The
group inventory has local positions and string IDs. It has no atoms.

A UniProt query can select groups in any order. A conversion consumes the
whole record. The accession adapter owns its inventory cursor and reads
one record per traversal. FASTA, PIR and UniProt expose the same four row
axes through their 21 declarations. Check group, molecule, chain and
entity rows. An atom, bond or component request for record fields must
fail before retrieval. Keep the public missing-field result for absent
attributes such as coordinates. A cursor requires explicit row fields
and rejects coordinates and structure selections.
[Examples and controls](../tests/form/string_uniprot_id/test_offline_access.py)
exercise the native result against the same local FASTA.

Use the [AlphaFold entry reader](../molsysmt/form/string_alphafold_id/_entry.py)
to select the model descriptor by accession, fragment and optional version.
Require a unique match. A version list alone cannot authorize substituting
another version's URL. Accept the provider's [current and legacy fields](https://www.ebi.ac.uk/pdbe/news/breaking-changes-afdb-predictions-api)
when they agree. The amino acid string reports the descriptor sequence
with any declared interval checked against its length. Do not infer a
position-to-group map from that interval. Keep the [model-aware FASTA
proposal](pending_proposals/define_model_aware_alphafold_sequence_and_fasta_export.md)
separate. Its current direct writer refuses before I/O.

Whole PDB and BinaryCIF downloads require a matching advertised resource.
Transport preserves the bytes. Structured reads use BinaryCIF when listed
and CIF otherwise. Require exactly one document and the requested
`_entry.id`. Fail on an inconsistent BinaryCIF rather than silently
switching files. Use the same CIF connectivity policy for selection,
grouped queries and exports. OpenMM PDBFile assigns standard bonds and
refuses disabled inference. Reuse the private projection only within
the current query. Return independent public containers by default.

For explicit atom positions on a structure identifier,
[the CIF reader](../molsysmt/form/mmcif_PdbxContainers_DataContainer/_model_axis.py)
can establish a bound without reconstructing the inventory when a single
model has no alternate sites. Otherwise retain the ordinary selector and
its chemistry policy. Never bound a selection by the summed rows of
multiple models. See the [measured example](conversion_execution.md#cost-of-selected-entry-exports).

The [shared checks](../molsysmt/form/_structure_entry.py) reject subsets
of whole resources before retrieving an entry to count its structures.
Both `get_conversion_report` and `convert` apply this rule. All three
identifier forms reject direct edits. Materialize the appropriate owner
to make a local change. Public iterators hold resident snapshots. The
[replay](conversion_execution.md#uniprot-and-alphafold-identifiers-on-28-december-2026)
separates adapter behavior from live service availability.

### PDB entry identifiers

Treat a PDB accession as a read-only reference. Recognition, copying,
whole-entry extraction and inspecting declarations with `include_none=True`
are local. Check the writable owner before resolving a selection for
`set`. An identifier refuses edits even when the requested attribute
would be writable on a materialized MolSys.

For assigned values, `get_attributes` and `has_attribute` may need entry
data. A grouped query reuses the parsed entry and its private native
projection within the query. Separate queries can retrieve new bytes.
The default public container result is an independent copy. Native
conversion tries `bcif.gz`, `bcif`, `cif.gz` and `cif` in order. Keep
the requested `get_missing_bonds` policy during selection as well as
export. In particular, test component queries with inference disabled.
The [connectivity rules](#cif-connectivity) apply to the parsed entry.

Keep direct file downloads, the identity route and parsed container on
whole entries. Use native projections for selected data, including
H5MSM 1.0. When selecting atoms for a modular H5MSM file, rely on
`MolSys.extract` to project operations onto the retained chains and
filter their rotations and translations together. A single aligned
source with topology must own this projection. A structures-only
source cannot remap chains. See the [round trips and refusal](../tests/form/file_h5msm/test_validated_bioassembly.py).

OpenMM and MDTraj topology exports preserve native atom
names and labels. A PDBFixer conversion needs the deposited PDB file.
OpenMM PDBFile uses generated PDB text. Both PDB parsers can reconstruct
bonds and refuse a request for declared connectivity alone.

Each public `msm.Iterator` resolves one aligned MolSys and uses its
resident inventory or structures for the cursor lifetime. Direct
low-level cursor factories remain unsupported. Chunk size bounds the
delivered block only. The [replay](../tests/form/string_pdb_id/test_offline_access.py)
checks one retrieval per cursor, group order, repeated atom and structure
positions, unavailable values and file preservation on failed retrieval.

### Native PDB connectivity export

The [writer controls](../tests/form/molsysmt_MolSys/test_pdb_connectivity_export.py)
check native MolSys to text and file. The MOL2 route delegates to that
writer. PDBFixer shares the record formatter using OpenMM's serial fields,
including gaps introduced by TER.

Emit one entry per neighbor in each direction using the first serial
of each selected canonical site. Reserve the same serial range in every
model, including when the number of alternate locations differs.
Sort sources and targets. Continue after four neighbors
on another line as specified in [PDB 3.3](https://www.wwpdb.org/documentation/file-format-content/format33/sect10.html).
Recorda keeps edge, record and continuation counts and the omission of bond
order on the conversion leg. When reading, retain both declaration rows in
the chemical history. An exact reverse alone adds no bond-order warning.
Additional repetitions still trigger the adapter limitation. For ligand
parameterization verify order and charge with a chemical format.

A PDB fragment can end after its last complete record, including
`CONECT`, with or without a final newline. Keep the final declaration
and apply the caller's connectivity policy. A record that requires
continuation, such as `DBREF1`, still needs its matching second part.
The [end-of-file check](archive/resolved_bugs/pdb_terminal_conect.md)
compares the original fragment with a copy containing `END`.

PDB ATOM and HETATM readers treat blank occupancy and B-factor fields as
missing observations. A mixed series retains numeric zero and NaN on the
same site axis. Use H5MSM when a selected observation array contains
missing values that native PDB writing refuses to serialize.

### PDB cell fields

Read CRYST1 lengths and angles as one tuple. All six fields blank means
missing, even with a space group or Z. Keep the original record in the
handler. Partial, nonnumeric and physically invalid tuples have distinct
`FileContentError` diagnostics. Keep explicit numeric cells, including
legacy numeric placeholders. Check `has_attribute` with `include_none=False`
for the presence of cell data. A blank cell and identity SCALE give no
periodic lattice for crystal images.

Skip a validated blank CRYST1 record in the private input to OpenMM and
PDBFixer, including optional connectivity inference. Keep the source
unchanged. The [1I6C control](archive/resolved_bugs/blank_cryst1_cell.md)
compares both native readers with the deposited model and atom axes.
The `pdb_cell` entry on the native structure conversion leg in Recorda
distinguishes blank and declared CRYST1 fields before model selection.

### CIF primary observations

For [CIF and BinaryCIF file access](../tests/form/file_cif/test_file_access.py),
bind each grouped query to the first block once. Delegate to the parsed
container with the caller's inference policy. A later query must see a
replaced file. Keep each of the four forms' declarations independent
and aligned with the container. Use `include_none=True` for a capability
check without I/O. Ordinary availability depends on the source values.
Reject assignments through `set` before changing the file. Inventory
and structure iterators retain repeated selections and partial chunks.

For an explicit conversion to `molsysmt.Structures`, `molsysmt.MolSys` or
`molsysmt.Topology` from one CIF or BinaryCIF file, including gzip,
`cif_block_index` addresses the original
zero-based data block. `"all"` returns a dictionary in file order keyed
by block name and skips blocks without atom sites. `structure_indices`
addresses models inside each chosen block. Set `cif_split_models=True`
to return a list per block with independent atom axes, including for
repeated models. When only splitting models, read the first block.

An explicit block or model request with all atoms or integer atom
positions uses the [native readers](pending_proposals/native_cif_and_binarycif.md)
when no naming override, conversion audit or other projection options
are needed. The materialized readers limit decompressed input to 512 MiB.
Topology-dependent selections, strict checks and conversion reports use
the mmCIF provider on the requested inventory. Keep the ordinary file
route unchanged when both arguments have their default values. Recorda
records the effective reader and bounded evidence for selected models.

For the [inventory targets](../tests/form/file_cif/test_native_inventory.py),
read entity, polymer reference, component and connection fields as well
as the structure fields. The reader selects columns in Rust. The common
molecular projection assigns stable identity and chemical states. Choose
`get_missing_bonds=False` to suppress optional inference while retaining
declared bonds. Topology requires a shared inventory on the selected
models. An incompatible set can be split explicitly, keeping each
model's source labels. Without splitting, MolSys can also return a
list for incompatible models. Keep the same choice of axis when
requesting an audit. Do not infer an inventory from coordinates alone.

Inspect supplied fields on one parsed block for a conversion report.
When the inspection needs a molecular projection, suppress missing-bond
inference and conversion events. Keep the actual conversion responsible
for its own warnings, losses and Recorda evidence. The [ModelCIF
checks](../tests/form/mmcif_PdbxContainers_DataContainer/test_modelcif_quality.py)
cover this distinction. A supplied connection with unknown order must
remain distinguishable from an absent connection.

The shared mmCIF DataContainer converter supplies primary dimensionless occupancy
on the same `(n_structures, n_atoms)` axes as native coordinates. CIF/BinaryCIF
file adapters, including compressed forms, declare this attribute.
Unknown `?`/`.` cells remain NaN. An entirely unavailable primary field
remains None. Zero is a measured value.
No occupancy is inferred from geometry or borrowed from another representation.

The same reader converts `_atom_site.B_iso_or_equiv` from square angstroms
to the configured area unit. A present column retains a NaN for each
`.` or `?` cell, including an entirely missing column of observations.
An omitted column yields None. Invalid or nonfinite numeric text raises
`FormatError` with the original site ID. Recorda's `cif_b_factor` entry
counts missing sites after alternate reduction and before output selection.
The [offline checks](../tests/form/mmcif_PdbxContainers_DataContainer/test_primary_occupancy.py)
exercise zero, both missing tokens, selected models and H5MSM reopening.

ModelCIF can declare local pLDDT and also supply that B column. The reader
checks the local metric IDs against the definitions in the same data block.
It retains the conventional B transport for compatibility, emits
`MSM-WARN-IO-003` when both occur, and leaves its physical interpretation
unverified. A numeric range or agreement of values cannot establish that
interpretation. Read confidence on its original axes from the source.
An explicit conversion report for native structures, MolSys or H5MSM flags
the omitted `ma_qa_metric_local` evidence. Strict conversion rejects that
loss. Recorda can retain a block-level count under `modelcif_quality`.
The [controls](../tests/form/mmcif_PdbxContainers_DataContainer/test_modelcif_quality.py)
cover different B values, absent B, unrelated IDs and global scores.

For [#735](https://git.uibcdf.org/MolI/molsysmt/issues/735), the original
P60174 ModelCIF with SHA-256
`9ea41e0ff7221ad77ce8e743e8498edc3e7cbe7e01cc010f4824fa00a4192231`
retained 3,722 atom IDs, names and positions on import and after H5MSM
reopening. The only missing B factors were at indices 3719, 3720 and 3721
(K, K and BR). Reading indices `[0, 3718, 3719, 3720, 3721]` directly
also retained the source values. No source edits were needed.

PDB uses the first deposited variant at each site in each model. The
writer emits stored variants in their recorded order. Reopening a PDB
does not guarantee recovery of a later explicit choice of another variant.
The stable atom ID comes from the first model.
Converting the same variants via mmCIF can yield different primary
coordinates, occupancy, B factor and atom ID. The [model comparison](../tests/form/test_deposited_atom_queries.py)
checks the source observations on both routes. When alternate sites are
present, Recorda's `alternate_sites` on the conversion leg identifies the
policy, site and variant counts across source models, and the number of
nonfirst choices before selection.

mmCIF alternate-site reduction is model-local. Its import policy chooses maximum
known occupancy, then A among tied maxima, then source order. If all values
are unknown, it retains the first variant with unknown occupancy. All raw
variants remain available for explicit resolution; the import rule is distinct
from the half-occupancy tie rule of `build.solve_atoms_with_alternate_location`.
Coordinates, primary occupancy, B factors and model indices share one canonical
atom map. Group occurrences are model-local before extraction, so per-group bond
declarations apply independently. Generated global component-name ordinals do
not prevent matching models from forming one ensemble; inventory and component
membership comparisons still apply.

Conversion retains native sorted atom-extraction order; direct attribute queries
retain requested atom order/repetitions. Structure indices retain order and
repetitions in both. Native Topology extraction requires a flat unique in-range
atom subset, including an explicit full-length list; list length alone does not
establish complete coverage. Invalid lists raise ArgumentError before copying
or returning a source alias. `all` and a valid explicit complete set retain the
method's `copy_if_all` contract; use `permute_atoms` for an explicit atom order.

For `mdtraj.Topology`, explicit atom extraction retains source atom order and
the form's existing coalescing of repeated positions. Retained parents alone
are constructed, so local atom/group/chain indices are dense. Chain labels,
group sequence labels including zero, segment labels, serials, known/unknown
formal charges and bond type/order survive selection. The source is unchanged;
no chemical interpretation or coordinate calculation occurs. This external form
has no structure axis. Unrestricted extraction retains its copy/alias policy.
H5MSM stores the primary array and sparse alternatives
without inventing missing values. The owning regression is
`tests/form/mmcif_PdbxContainers_DataContainer/test_primary_occupancy.py`.

### Native CIF coordinate export

The [writer](../molsysmt/form/molsysmt_MolSys/_cif_export.py) uses one
PDBx inventory for the two Rust document writers with optional gzip. It
writes new files, never edits imported documents. Preserve primary sites,
the first model's atom IDs, representable ordered model labels, one
conventional cell and explicit covalent connections with supported orders.
Generate distinct site IDs for the later models.

The [regular ensemble reader](../molsysmt/form/mmcif_PdbxContainers_DataContainer/_repeated_models.py)
can extract the first inventory once. Require consecutive models in
numeric order, matching chain and molecule references, identical local
group and component axes, matching isotope and state assignments and
an identical rebased graph with all metadata. Use independent model
extraction for alternatives, differences or an inconclusive comparison.
Both routes record the source model-to-state map before selection.

The [assembly checks](../tests/conversion_truth/test_native_cif_assemblies.py)
exercise both shared and per-operation chain sets. Store one operator per
occurrence, with label asymmetry IDs and translations in angstroms.
H5MSM and CIF share validation of the native operations. Author details
and original symbolic expressions cannot be recovered from native affine
maps. Preserve operator order, multiplicity and chain membership. Refuse
ambiguous references, duplicate operator IDs and partial expressions.
Gemmi independently applies a rotation and translation from the text output.

A peptide component
declaration does not establish handedness. Use `get_missing_bonds=False`
to read just the declarations. The [four-route
checks](../tests/conversion_truth/test_native_cif_export.py) cover strict
losses, repeated models, stored measurements, IDs, per-form access and
the Recorda conversion path. Use H5MSM for native fidelity.

### CIF atom identifiers

Native conversion uses each usable author atom or component name and falls back
to the corresponding label in the same atom-site row. Undefined values include
blank fields, `?`, and `.`. If both names are unavailable, `FormatError` names
the source atom ID and the two fields. The native atom axis retains the spelling
of `_atom_site.id` for each kept site, including leading zeros and text IDs.
Residue IDs retain their author spelling with the existing insertion-code suffix.
Chain IDs and names continue to use `label_asym_id` and `auth_asym_id`, respectively.

Polymer classification uses the declared polymer type and sequence rows.
For a non-polymer entity, `pdbx_entity_nonpoly.comp_id` takes precedence over
`pdbx_nonpoly_scheme.mon_id`. The scheme can identify a component when the
entity-level category omits it. An absent or ambiguous component declaration
raises `FormatError`.

Guard: `tests/form/mmcif_PdbxContainers_DataContainer/test_atom_site_identifiers.py`.

### CIF connectivity

CIF and BinaryCIF adapters preserve mapped `chem_comp_bond` and supported
`struct_conn` declarations. Every deposited variant endpoint maps to its
canonical alternate site in the reduced graph. This graph does not
represent alternate-specific chemistry. Native conversion with `get_missing_bonds=True`
also runs optional bond inference. For phosphothreonine (TPO), the adapter
delegates intra-group heavy-atom evidence to
`build.get_covalent_bond_candidates` after alternate-site reduction. It adds
only missing admitted pairs, keeps their evidence inferred and leaves their
bond orders unknown. Source declarations keep their evidence and orders.
Unresolved atom identity or conflicting declarations block template assignment.
The adapter warns about observed distances that differ from the ideal TPO
reference by more than 0.02 nm. The estimate uses the retained Cartesian
coordinates and leaves the template graph and the observations intact.

An active Recorda capture records `cif_connectivity` on the conversion leg.
The declared and inferred bond counts refer to retained source sites, before
output atom/model selection. For TPO, it records the exact reference, group
assessment, inferred source atom-ID pairs and discrepancies. Lists retain
bounded samples with counts for the full input. For an explicit-only
conversion, the record identifies the disabled inference policy.

Guard: `tests/form/mmcif_PdbxContainers_DataContainer/test_tpo_connectivity.py`.

### Static OpenMM particle models

`openmm.System` supplies particle indices and stores no coordinates.
Its `n_atoms` includes virtual sites. Query `atom_index` and the count
together on the atom axis to include requested repetitions. The
three unit-bearing default box vectors form one record, even if all
forces are nonperiodic. Do not infer coordinates or a trajectory from
that record. `msm.Iterator` supports the public particle index path.
Box iteration and edits through `msm.set` are unavailable.

For [copying and creating a context](../tests/form/openmm_System/test_system_snapshot.py),
the complete engine inventory matters. An unrestricted extraction or
same-form conversion makes an independent copy unless the caller asks
for reuse with `copy_if_all=False`. A new Context requires the original
particle order. Supply a single complete structure or set the positions
after construction. Reject a mismatched axis before consuming the
integrator. A partial update on a live Context uses the existing pose
and remains a separate operation. Recorda records ownership for
same-form conversions and the effective platform, engine version,
integrator class, particle count, order and position supply for new
contexts.

### Querying parsed molecular structures

Both `biopython.PDBStructure` and `mmcif.PdbxContainers.DataContainer`
are read-only through `msm.set`. Convert to a native system before editing.
Both support inventory and structure iteration on resident data. The
source and its native projection can coexist in memory. A small chunk
limits the number of structures returned together. These adapters do
not provide file streaming.

* [Bio.PDB checks](../tests/form/biopython_PDBStructure/test_model_axes.py)
  use the first model as the stable inventory. Match selected children by
  chain, residue tuple including the insertion code and hetero flag,
  residue name, atom name and element. Atom serials are labels from the
  reference model. Reordered models must agree on all identities. Reject
  an incompatible model before pairing coordinates. Keep measured zeros,
  sparse occupancy and B factors, including the square in the unit
  conversion. The reverse route needs coordinates, representable group
  IDs and a contiguous hierarchy. It exports independent models.
  A Bio.PDB hierarchy alone supplies no graph. Build a partial MolSys
  from Topology and Structures, as for a CHARMM coordinate card. Keep
  `chemical_states=None` through native conversion, extraction and
  iteration. [Check all three inputs](../tests/form/test_inventory_without_graph.py)
  against the same group rows and missing graph diagnostics. A group
  or chain label carries no evidence for connected components.
  There is no round-trip guarantee for alternate children or cells.
* [Parsed CIF queries](../tests/form/mmcif_PdbxContainers_DataContainer/test_resident_queries.py)
  resolve inventory, observations and chemistry together once per grouped
  request. Cheap model and cell queries can read their own categories.
  The container is mutable outside MolSysMT, so a later call must inspect
  it again. Check the selected model's chain membership and labels before
  combining it with another model.
* [Parsed CIF conversions](../tests/form/mmcif_PdbxContainers_DataContainer/test_resident_routes.py)
  export an OpenMM topology through the common native chemical state of
  the selected models. Preserve mapped bonds, charges and the shared cell.
  A preflight examines deposited chemistry with missing-bond inference
  disabled. A complete same-form copy is independent by default. Subsets
  require a native projection. An entry identifier needs one valid
  `_entry.id`.

A standalone `Structures` projection preserves requested atom positions,
including repeats. Keep alternate observations independent for every
occurrence, restrict assembly operations to retained chains and compare
the [direct CIF reader](../tests/form/file_cif/test_native_structures.py)
against observations in source order and explicitly permuted positions.
A system with a topology keeps its canonical inventory order. Do not infer
atom correspondence from equal row counts.

### Deposited CIF model labels

The shared DataContainer reader and structural getter retain exact
atom_site.pdbx_PDB_model_num spelling as string structure_id values, including
leading zeros. The existing structure axis remains ascending numeric model
order, independently of source row encounter order. Coordinates and labels
receive the same nonconsecutive/repeated structure-index selections. CIF,
BinaryCIF and their gzip routes share this interpretation; native extraction
and H5MSM retain the selected labels without replacing them by indices.
An aligned ensemble retains distinct chemical assignments and bond tables
as native states. The first model on the numeric axis supplies the reference
state. Repeated structures preserve their own state indices, even when the
first requested structure belongs to a different state. Reference formal charge
is available to file and container getters. Explicit zero stays zero and an
unassigned charge stays missing. Query a non-reference state after conversion.

A wholly absent/unknown model column supplies no IDs. Its atom rows describe one
unlabeled structure; model boundaries are not guessed from repeated atom names.
Partly missing labels, noninteger/out-of-range model numbers and conflicting
spellings for one numeric model fail with FormatError before native output.
Different model inventories retain the established warning/separate-system
result in the requested order, including repeated model positions. Use
explicit `atom_indices` to gather an atom subset on each such inventory or
select the atoms from each returned system. A label-only getter does not
certify inventory compatibility or infer a chemical state.
The private adapter helper shares only this declared model-axis interpretation;
ArgDigest public boundaries, units and connectivity policy remain unchanged.

Guard: `tests/form/mmcif_PdbxContainers_DataContainer/test_structure_ids.py`.

### Biological assembly generators

The mmCIF DataContainer converter, including CIF/BinaryCIF routes through it,
accumulates every `pdbx_struct_assembly_gen` row under its own assembly ID.
Source row order, expanded operation order, duplicates and ordered chain sets
are retained. Equal chain sets share a flat `chain_indices` sequence; different
sets use one sequence per operation. Native storage and H5MSM preserve those
scopes. `build.make_bioassembly` extracts each distinct chain set once and
applies the operations to independent copies in catalogue order. Translations
retain length units.

The reader supports individual/list/range factors and products of two factors
with the existing right-to-left composition. Empty factors and products with
more than two factors fail conversion with a catalog `FormatError`; they cannot
silently produce an empty or partial assembly. This correction changes no public
signature or native schema. The regression module is
`tests/form/mmcif_PdbxContainers_DataContainer/test_bioassembly_generators.py`.

#### Assembly construction correspondence

`build.make_bioassembly(..., return_report=True)` reports the exact native
construction axes for the selected structures and each output chain. The
two columns of `atom_correspondence` hold source and assembled atom indices.
Each chain copy references an operation by position in the source catalogue.
Its rotation, translation in nm and identity flag identify the transform.
The operator acts on the primary coordinates and each stored alternate
observation of the selected atoms. Resolving a label on the native copy
must agree with resolving the same source observation before assembly.
Occupancies, atom IDs, labels and B factors travel with the observation.
The catalogue stores expanded operations without deposited operator IDs, so
`operator_ids` is None. Reporting requires a native MolSys output and a
native or file input. Each operation contributes the atoms of its own
chains in source order. Compute the offsets of each copy from the actual
preceding atom and chain counts. The [file controls](../tests/conversion_truth/test_native_cif_assemblies.py)
exercise three operations on two chains with the same author name.

The [Forgejo #726](https://git.uibcdf.org/MolI/molsysmt/issues/726) controls
verified the coordinates of every mapped output atom from the reported
transform. In assembly 1 of archived [3QST](https://www.rcsb.org/structure/3QST)
(`3QST.cif.gz`, SHA-256 `f9b85f4dbcf0437853cc6c49ba8216864cae9bd2c291cca708145bb2a3c58f9a`),
protein chain A maps to assembled A with operation 0 (identity) and D with
operation 1 (symmetry transform). All 4,306 output atoms are covered. The
bundled 1TCD assembly 1 has a single identity operation and covers all 3,983
output atoms, including the proteins in deposited chains A and B. Both
controls matched the coordinate expression `source @ rotation.T + translation`
exactly in nm. The offline guards exercise 1TCD and a synthetic
non-identity transform with reordered, repeated structures.
[Identity control](../tests/build/make_bioassembly/test_make_bioassembly.py) ·
[Transformed control](../tests/build/make_bioassembly/test_structure_selection.py)

The current one-to-one resolver in `molsysmt/basic/convert.py` supports:

1. a direct edge from the source adapter to the target adapter; or
2. a two-edge route through `molsysmt.MolSys` when both edges exist.

It does **not** perform a general shortest-path search over the conversion graph.
Multiple-input conversions use registered shortcuts and attribute-based assembly
logic, with a MolSys route where explicitly supported.

Do not document or rely on arbitrary multi-hop conversion. A broader graph
resolver would be a new architectural feature requiring deterministic routing,
lossiness and cost policies, cycle detection, dependency-aware edge selection,
and dedicated tests.

## Converter registration

Register a converter only when it is callable for the documented source and
target contract. A placeholder that raises `NotImplementedMethodError` must not
be present in `_convert_to`, because registration advertises an executable edge.

Converter values **are** strings naming the converter module and function, not callables.
`molsysmt.form.load_converter` resolves them when an edge is actually traversed, and it is
the single place that does so. Writing the callable instead reintroduces the eager import
the string exists to avoid, and `tests/test_form_plugin_conventions.py` fails on it.

That laziness is only real if the adapter's `__init__` does not import the converter
anyway. It used to: 456 eager imports across 83 adapters, 44 of them already dead -- the
`_convert_to` value had been a lazy string for some time while the import line above it
still loaded the module. The laziness was written down but never happened.

### Two rules that are easy to get wrong

**Import a converter from its own submodule, never as an adapter attribute.**

```python
from molsysmt.form.file_pdb.to_molsysmt_MolSys import to_molsysmt_MolSys   # the function
from molsysmt.form.file_pdb import to_molsysmt_MolSys                      # ambiguous
```

Importing `<adapter>.to_x` binds the *submodule* as an attribute of the adapter package,
shadowing the function of the same name. The second form therefore yields the function or
the module depending on whether some earlier conversion happened to load it -- a bug that
appears far from its cause. Enforced by
`test_converters_are_imported_from_their_own_submodule`.

**Call the sibling in your own directory, not the identically named converter elsewhere.**

A converter in `<adapter>/to_<target>.py` receives an `item` of **its own** form. When it
needs an intermediate form it must call the sibling that converts *from this form*, not the
matching name in the target's adapter, which converts *from that form*:

```python
# in molsysmt_MolSys/to_openmm_System.py
from .to_openmm_Topology import to_openmm_Topology                          # correct
from molsysmt.form.openmm_Topology.to_openmm_Topology import to_openmm_Topology  # wrong here
```

The names are identical, so the mistake reads as correct. One instance made
`molsysmt.MolSys -> openmm.System` and `-> openmm.Simulation` unreachable for a long time,
failing with a bare `TypeError` from inside a form module.
`devtools/scripts/audit_converter_routing.py` searches for it statically; a hit is a
candidate, not a verdict, since compatible forms may share a converter deliberately.

Converters must:

- preserve documented semantics or explicitly document intrinsic loss;
- normalize native element IDs to strings;
- preserve coordinate, box, and time units through PyUnitWizard boundaries;
- accept the standard selection and structure-index arguments that apply to the
  represented data;
- import optional libraries lazily under DepDigest control.

MolSysMT canonical lengths are in nm and time is in ps. Angles derived from box
geometry follow the API's radians convention; converters must not generally
standardize angular data to degrees.

## Attribute declarations and piping

`attributes.py` records the adapter capability contract used by dispatch. A
declared attribute must be deliverable through the public `get()` path for every
documented element scope. Delivery may be direct or may use the adapter's
declared piping target.

This is intentionally a public-delivery definition, not merely a statement that
the source object's Python class stores a field directly. If native presence must
be distinguished from converted delivery in the future, add explicit metadata;
do not overload one boolean with two contradictory meanings.

For attributes available from more than one element scope, every corresponding
getter must exist or the pipe target must provide it. For example, coordinates
declared for both atoms and the system must work for both explicit atom requests
and the default system request.

Known delivery gaps are tracked under `pending_bugs/` and take precedence over
historical claims of complete adapter verification.

## Molecular-system verification failures

Form recognition and consistency evidence distinguish unsupported inputs from
operations whose verification could not finish. A detector returning False may
lead to NotSupportedFormError; ordinary public argument validation maps genuinely
unsupported input to ArgumentError with its original reason/cause. Incompatible
complementary atom axes still raise StructuralInconsistencyError.

An adapter initialization failure, unexpected detector error or failed domain/count
probe is unverified evidence. get_form and processing boundaries report the
existing public MolecularSystemVerificationError and retain the complete Python
__cause__ chain. The internal assessment uses kind=undetermined when form
recognition fails operationally, validation=unverified, only successfully recognized
form identities and the original exception reference. It does not declare the
source invalid or certify chemistry. The boolean is_a_molecular_system predicate
returns False whenever one valid consistent system has not been proved.

The private host _FormRegistry delegates declarations, visibility, loading,
failure caching, overrides, retry and concurrency to DepDigest. It translates a
known-entry KeyError with an original load cause into the domain verification
error; absent/hidden keys retain ordinary mapping behavior. Known failures remain
cached until explicit provider retry/refresh or a new process. There is no implicit
parser fallback, automatic retry or competing cache. The supported provider floor
already retains the cause; no dependency upgrade or provider patch is needed.

The item digester propagates operational errors and retains unsupported-input
causes. Allowed empty append targets avoid a detector probe; recognized cross-form
append targets retain their existing contract. Normal molecular-system digestion
does not duplicate the consistency probe. Public signatures, skip_digestion,
dependency visibility, application diagnostics and unit policy are unchanged.

Guard: `tests/_private/test_adapter_load_diagnostics.py`; existing registry,
classification and complementary-domain controls also remain applicable.

## Composite molecular systems and the structure axis

For a matching PDB and XTC, a static atom-name selection uses the inventory
from the PDB. The XTC supplies its selected structures in the requested order,
including repetitions. The native conversion reads each selected XTC structure
series through the same projected Structures object and closes its own reader
on success or failure. A trajectory read error propagates to the caller.

The AMBER parameter-file reader represents the complete input topology in
source order. A subset, permutation or duplicate particle selection for
`openmm.AmberPrmtopFile` raises `NotImplementedMethodError`. The original
AMBER parameters would need a separate remapping contract for such exports.

For a native target use the [AMBER inventory reader](../molsysmt/form/openmm_AmberPrmtopFile/_inventory.py)
before projecting particles. The OpenMM reader retains the parsed
`ATOMS_PER_MOLECULE` blocks outside its public Topology. Check positive
counts, agreement with the declared molecule count when available, exact
particle coverage and whole groups. Reject an invalid partition even when
the requested selection would hide the discrepancy. With no table the
generic hierarchy applies. Keep the original chain assignment independent
of membership and rebuild chemical components from the graph separately.
Use the same projection for file and in-memory queries and one native
snapshot per inventory iterator. See [#812](archive/resolved_bugs/amber_molecule_partition.md).

A molecular system may be given as several complementary items. Two consistency
contracts govern which item may deliver what, and neither depends on the order the
caller listed them in.

**Atom axis.** Complementary items must agree on `n_atoms`. They otherwise describe
different molecules. Assessment records that invalid evidence, and public
argument validation raises `StructuralInconsistencyError`. At most one item may
provide a primary topology.

For a single native or PDB reference alongside a longer trajectory, keep
the selected inventory in source order. Apply its atom map to every
coordinate, velocity, occupancy and B-factor series. A request for
`molsysmt.Structures` alone retains literal atom order. Check the
[reference and state controls](../tests/conversion_truth/test_reference_and_state_projection.py)
after changing provider order or introducing a shortcut.

When exporting a native MolSys to MDTraj Topology or Trajectory and OpenMM
Topology or Modeller, use the same state for formal charges and bonds.
The reference remains the default. A state index requests that state.
`chemical_state="structure"` requires every selected structure to resolve
to the same known state, even when only the first pose is delivered.
A one-pose reference cannot assign its state link to a longer trajectory.
The conversion report exposes the resolved index and the loss of additional
states. Strict conversion rejects that loss.

When ordering bond endpoints, move stereo references with their respective
endpoints. Donor and acceptor fields identify specific atoms independently
of endpoint order. A selection that cuts a known stereo reference invalidates
the assignment. A pre-existing nullable reference stays independently nullable.
[RDKit controls](../tests/form/rdkit_Mol/test_chemical_metadata.py) compare the
isomeric SMILES for both E and Z after renumbering and H5MSM storage.

**Structure axis.** Items need *not* agree on `n_structures`: a topology file
holding a single reference conformation beside a trajectory file is an ordinary
composition, and `[pdb, xtc]` is the most common one in molecular dynamics. The
axis of the system is therefore defined, not required:

1. The **structure axis** is the largest structure count among the items carrying
   structural data. A form supplying no structures, such as PSF, neither defines
   nor constrains it.
2. A **structural** attribute may only be delivered by an item spanning that axis.
   Among the items that do span it, the ordinary tie-break applies: the last
   matching item wins.
3. An item below the axis holding zero or one structure is a **reference
   conformation**. Its structural series are not delivered, and the omission is
   reported with `StructuralAttributeOffAxisWarning`. Absence with a diagnostic is
   correct here; a series shorter than the system's own structure axis is not.
4. Two items each holding **more than one** structure, of different lengths, give
   no basis for choosing. That raises `StructuralInconsistencyError` naming
   `concatenate_structures`, which is the operation that does join structures on
   purpose.

The asymmetry between raising on the atom axis and reporting on the structure axis
is deliberate, not an exception: different atom counts mean different molecules,
while a reference conformation beside a trajectory is legitimate.

Implementations must not re-derive this rule locally. `_private/structure_axis.py`
owns it; `where_is_attribute` applies it to attribute resolution and `convert`
applies it to its own per-item attribute sets, which it resolves independently.
Operations built on those two, `Iterator` among them, inherit it and must not add a
second policy. The structure count of a single item must be read through
`item_n_structures`, never through the public `get`, which would re-enter attribute
resolution.

The precedence policy for **topological** attributes delivered by more than one
item is still positional and remains open: see open decision 1 of
`pending_proposals/attribute_centric_molecular_system_model.md`.

The user-facing explanation lives in the *Multiple items into one* section of
`docs/content/user/tools/basic/convert.ipynb`, which composes a PSF topology with a
DCD trajectory and states that the multi-structure item dictates the resulting
structure axis. The plan that produced it is
[`archive/resolved_proposals/docs/convert_tutorial_multi_form_structure_axis.md`](archive/resolved_proposals/docs/convert_tutorial_multi_form_structure_axis.md).

### Complementary CHARMM cards

For exactly one PSF and one CRD, `msm.convert([psf, crd])` reads
the same native system in either order. Each input can be a file
or its OpenMM reader. The PSF supplies the inventory, explicit bonds,
partial charges, force-field labels and any supplied box. The CRD
supplies coordinates. Before selection, validate the full atom count,
ordered names after OpenMM name replacements, group boundaries and
increasing CRD serials. Segment labels and numbering can differ between
files. Equal labels cannot prove the origin of coordinate values.
The PSF mass omission remains visible in the conversion report. Inspect
`psf_crd` on the Recorda conversion path for both sources, box source,
checks and number of rows.

A standalone standard or extended card has a single structure at
position zero. A change of segment or group number starts a new group.
Inventory queries and coordinate blocks preserve requested order and
multiplicity. A native MolSys subset uses one ordered inventory for
labels and coordinates. Neither input form permits edits. The file
adapter retains three direct legacy calls returning `None` for box,
time and structure ID. Those attributes are absent from the catalog.
The OpenMM reader can also deliver a MolSys directly. Its report
identifies omitted titles, weights and additional reader properties.
Keep the original for those fields. Use the native file reader for
adjacent fixed-width coordinates without separating whitespace.
See the [pair tests](../tests/basic/convert/mult_to_one/test_charmm_psf_crd.py)
and [card tests](../tests/form/file_crd/test_card_access.py).

### Separate chemical and structural domains

A pair containing native `ChemicalStates` (or `ChemicalStatesDict`) and native
`Structures` converts to a topology-free `MolSys`, in either order. The caller
declares that both atom-index spaces correspond; matching cardinalities validate
the axes but do not independently verify molecular identity. Full source axes
must be compatible before any selection is applied.

The composition reuses native partial-domain assembly and `MolSys.extract`.
Unique atom indices retain their supplied order; nonconsecutive or repeated
structure indices retain theirs. Chemistry, bonds and structural series remap
together. All states and the reference index are preserved. Composition adds
no per-structure state assignment: a single state resolves implicitly, while
multiple states remain unassigned until the user declares an association.
Missing topology is preserved, rather than synthesizing an atom hierarchy.

The default result owns independent native domains. With `copy_if_all=False`
and both axes set to `'all'`, native inputs may be shared through a new MolSys
container. Dictionary chemistry is decoded to native storage. Selections always
produce independent remapped domains. No partial graph shortcut or competing
chemical store is introduced in scientific consumers. Ring tools use the same
public conversion with the full-domain sharing policy for a read-only context.

## Forms with partial source information

### Resident native inventory reads

Native Topology and MolSys count/summary queries read declared molecule and
entity rows, including unused rows and atom-free inventories. Unknown parent
links remain unknown; reading cannot rebuild these tables or discard their
labels. Scalar parent queries preserve `None`, order and repeated positions.
Explicit reconstruction and foreign/dictionary conversion finalization retain
their own contracts; the resident-read guarantee is not a direct serialized
count shortcut. See [the native query contract](native_queries.md).

### H5MSM inventory cursors

The [legacy observation controls](../tests/form/file_h5msm/test_legacy_unit_contract.py)
exercise 0.3 and 0.4 paths and open handlers. Primary occupancy follows
both axes in queries, structure batches and native Structures conversion.
The source supplies its JSON assembly catalogue and count directly.
The dense legacy alternate labels lack the site coordinates required for
the sparse mapping. A path query rejects that representation explicitly.
The handler advertises only fields it can deliver. Keep its lifetime
under caller control.

For a path or a borrowed legacy handler, `msm.Iterator` uses the shared
inventory reader. It snapshots row-valued fields once and then applies
the traversal window to those selected positions. Keep the original order,
repetitions, empty selections and short final batch. The caller owns any
open handler. Request coordinates in a separate structure cursor.

On modular files, an explicit atom selection and a single ID, name or
type column need only the selected values and their null mask. Availability
comes from the stored inventory axis after axis and column validation.
Other fields and expression selections can require the resident topology.
Selected atom IDs, names and types use `None` for a missing label while retaining literal
strings, including `"<NA>"`, `"None"` and `"NaN"`. The
[row checks](../tests/form/file_h5msm/test_selected_atom_columns.py)
reject an unrequested full read and distinguish an existing cursor from a
new one after a file edit. The [group checks](../tests/form/file_h5msm/test_selected_hierarchy.py)
include legacy input, a borrowed handler and the two traversal axes.
These read-only queries produce no new scientific assignment.

For `element="system"`, every stored bond is internal to the full atom
set. The [state selection checks](../tests/form/file_h5msm/test_scoped_state_queries.py)
compare explicit, structure-linked and reference-state positions on
paths. A borrowed legacy reader supplies its reference state and must
stay open. Do not load coordinates to read the bond inventory.

### Whole H5MSM stable inventory

A default whole conversion from one H5MSM 0.5 path to `molsysmt.Topology`
reads only its stored topology through the existing selected-layer reader.
It does not load coordinates, chemical states or interactions and does not infer
cross-layer correspondence. Static tables remain resident. Explicit selection,
structure scopes, reports, naming overrides, converter kwargs and composite
sources retain their existing routes. Requested-layer validation is distinct
from complete-file validation. The exact admission and guard are maintained in
[the scalability contract](SCALABILITY.md#whole-h5msm-topology-conversion).

### Complementary partial native systems

Public conversion composes lists/tuples of complementary partial MolSys objects,
including materialized H5MSM 0.5 or experimental 0.6 files, before selection. The input container is a
declaration of positional atom/structure correspondence; it is not authentication or
an atom-matching procedure. Classification inspects actual native domain presence
and modular H5MSM axis metadata rather than assuming every file provides topology.
Readers still validate each file's own associations. Full-file conversion loads
arrays; metadata-only classification is not a streaming conversion contract.

Require one topology, chemistry and Structures provider, distinct analysis names
and compatible full axes before selection. Native extraction then owns sorted
topology atom indices, ordered/repeated structure selection and interaction remapping.
Preserve declared state/structure assignments; do not synthesize an assignment from
the chemical reference state. Topology is copied for its single-owner binding,
even if full-axis `copy_if_all=False` shares structural arrays. This bounded route
accepts one stored mechanical provider with matching atom rows, preserving
original reports without recalculation. Repeated nonempty providers refuse. Complete-system and legacy-form routes
retain their existing rules. Guard:
`tests/basic/convert/mult_to_one/test_convert_complementary_h5msm_domains.py`.

A source containing coordinates but no topology must not invent semantic
topology. Likewise, a topology-only form must not advertise structures. Where a
format contains only partial labels, a converter may construct only the topology
that can be justified from those labels and must document the inferred fields.

File handlers should accept the documented path-like representation at public
boundaries. Internal reader objects must not be assumed to retain a recoverable
filename after construction unless their actual API guarantees it.

### Contractual reduced trajectory forms

Tier 1 trajectory forms can have a deliberately structural contract. In
particular, DCD and XTC do not supply a molecular topology. Standalone
conversion may create an index-only native topology so that structural arrays
remain usable, but it must leave semantic atom IDs and chemical attributes
missing rather than fabricate them.

The contractual read scope is:

- `file:gro` and `molsysmt.GROFileHandler`: atom and group labels present in the
  first entry, variable fixed-width coordinates, optional velocities, title
  time and step when present, and orthogonal or triclinic box. A missing velocity
  vector is NaN in a partial velocity series. Explicit zeros remain stored;
- `file:dcd` and `mdtraj.DCDTrajectoryFile`: coordinate frames, optional box,
  frame selection, atom selection, and source-frame indices as structure IDs;
- `file:xtc` and `mdtraj.XTCTrajectoryFile`: coordinates, box, time, structure
  selection, atom selection, and the stored XTC step as structure ID. The
  file form reads and writes through the native Rust handler.
- `file:h5` and `mdtraj.HDF5TrajectoryFile`: embedded MDTraj topology,
  coordinates, optional velocities, box, time, temperature, and available
  kinetic and potential energies. This interoperability format is distinct
  from MolSysMT's native H5MSM persistence contract.

MDTraj reader adapters preserve the caller's file cursor during public getters
and native conversion. DCD coordinates cross the MDTraj boundary in angstroms;
XTC coordinates cross it in nanometers. Both are normalized through
PyUnitWizard and delivered in MolSysMT's canonical units.
XTC and DCD projections retain a box series only when every selected structure
has a cell. When a selection mixes structures with and without cells, the
conversion report counts the distinct source positions in both categories and
reports that the target omits the box series. Strict conversion rejects this
projection. A selection containing only structures without cells has no box to
preserve.

The experimental `file:trr` adapter projects coordinates, boxes, velocities,
time, steps, lambda and the precision of each structure. Its native handler
reads optional forces and provides masks for field coverage. Keep precision
and lambda on the structure axis. Use direct TRR-to-TRR selection to retain
stored fields and mixed coverage. Whole-record writes preserve every byte of
the selected records. Atom selection preserves encoded coordinates, velocities
and forces and reports any omitted full-system tensors in the conversion
preflight. Virial and pressure are omitted unless each source atom occurs
exactly once in the output. Each selected axis must be nonempty. Reject a
projection that would leave a record without any real-valued blocks.

The experimental `file:h5md` adapter reads explicit-sample H5MD 1.0 and
the H5MD 1.1 trajectory layout from the GROMACS tests. It reads one fixed
population with HDF5 hyperslabs and uses the shared HDF5 row selection
to retain ordered and repeated atom and structure positions. It projects
positions, fixed or aligned boxes, step IDs, time and aligned velocities.
Absent GROMACS unit attributes use the producer's nm, ps and nm/ps
conventions. Other producers must declare units. Force observations and
connectivity stay in the source. Supply the matching TPR to retain its
inventory and chemical graph when converting to H5MSM.

The experimental `file:tpr` adapter provides header queries and whole-file
copies. For release-tagged TPX 133–140 (generations 28 and 29), it also
projects the original particle axis, group numbers and molecule occurrences,
compiled chemical connectivity, coordinates, velocities and initial box.
Topology and geometry each have their own projection. Topology skips
coordinate and velocity arrays, and Structures skips expanding molecule
occurrences. Explicit `third_party.gromacs.import_tpr_parameters` projects a
verified subset of compiled particle tables onto native MolecularMechanics
and supports H5MSM transport. Compiled molecule blocks expand onto the
original particle axis, with a repeated copy of each local bonded, exclusion
and distance table. Each SETTLE record projects three distance targets.
The structural routes retain their previous
scope. Preserve the compiled TPR for execution and its full simulation settings.

#### Checking a protein-only XTC against a full run

For [the ATLAS 2ppp_A request](https://git.uibcdf.org/MolI/molsysmt/issues/830),
inspect the compiled and trajectory axes separately. These checks need
only the local files supplied by their owner.

```python
compiled_count = msm.get(tpr, n_atoms=True)
can_read_inventory = msm.has_attribute(tpr, "atom_name")
trajectory_count = msm.get(xtc, n_atoms=True)
structure_count = msm.get(xtc, n_structures=True)
deposited = msm.convert(pdb, to_form="molsysmt.MolSys", get_missing_bonds=False)
```

A legacy TPR can expose an atom count while its inventory is unavailable.
The [2019 layout check](../tests/form/file_tpr/test_header.py)
covers TPX 116, generation 26. Native inventory export is unsupported
for that layout. An XTC carries no particle labels. Matching counts
cannot prove order. For a reduced trajectory, require its producer's
ordered mapping from each XTC position to the full run's particle index.
Check its length, uniqueness and bounds and compare atom and group
labels, molecule occurrences, hydrogen names and termini with an
independently decoded full inventory. A structure from both sources at
the same step can test a proposed map after accounting for fitting,
periodic images and XTC precision. Keep the original step and the
zero-based structure position separate.

Audit the projected edges, including links crossing the subset
boundary, bond types and donor chemistry before using graph-based
hydrogen bonds. Preserve the completeness check on an unverified
PDB. `assume_complete_connectivity=True` records a caller assumption.
It supplies neither missing bonds nor correspondence. Retain purely
geometric observations separately while evidence is incomplete.

Converting `file:h5` to `mdtraj.Trajectory` reads just the requested source
structures when a selection is supplied. The result preserves their order
and repetitions. It retains stored times and cell data when available and
uses source positions for MDTraj's implicit time axis when time is absent.
Selected atoms follow the order of the embedded topology and appear once.
HDF5 subset writes use this same atom order in the embedded topology,
coordinates and velocities. They retain optional per-structure fields, write
to a distinct new file, and restore a caller-owned reader's position.
When the input lacks topology, the output preserves that absence.
Conversion to the reader form opens or reuses the complete source. A
requested subset uses a trajectory result or a new file via extraction.
The PDB route retains selected atom identities and ordered coordinates at
PDB precision. Time and velocity series remain available in HDF5.

The inventory iterator uses the embedded MDTraj topology and validates
its width against the coordinate dataset. It supports separate queries of
atom, group, chain, molecule, entity, component and bond rows where the
file supplies the requested fields. It preserves repeated positions and
does not consume a structural block.

The MDTraj HDF5 structural iterator differs from its eager getters: it reads
one selected structure per provider call, decodes stored units through MDTraj,
and applies the active PyUnitWizard output policy. Missing optional series are
None. Coordinates/velocities preserve query atom order and repetitions;
structure_index retains the requested source positions. This positional axis
is not an authenticated structure ID. Its reusable result mapping, explicit
supported fields and cursor/handle ownership are described in
[scalability](SCALABILITY.md#mdtraj-hdf5-structure-iteration). Guard:
`tests/form/mdtraj_HDF5TrajectoryFile/test_iterator_contract.py`.

This reduced contract does not claim that conversion back to an open reader
object can materialize arbitrary subsets without creating a new file. Writing,
append behavior, and reader-object subset materialization require separate
conversion edges and tests before they become contractual.

### Whole readers and selected coordinates

Open an MDTraj PDB, DCD or XTC reader from a path only for the complete
source. Native PDB handlers opened from paths, gzip files or PDB text also
require both axes to be complete. A selection belongs on the conversion to
a data object. PDB text serialization needs at least one atom and one
structure. A same-form conversion of an open MDTraj PDB, AMBER restart,
DCD or XTC reader can share the reader with `copy_if_all=False`. Reopen
the source for independent ownership. The caller closes each reader once.

The MDTraj PDB reader uses the same source positions for the selected
topology and its coordinates in MolSys. It retains each atom once in source
order. Direct conversion to Structures retains the requested positions in
query order, including repeats. The PDB, GRO and AMBER restart readers
support [structure blocks](SCALABILITY.md#mdtraj-pdb-gro-and-amber-restart-iteration).
PDB and GRO expose atom labels and group membership on their provider
topology. The PDB reader additionally exposes chain positions, IDs and
provider bond pairs. A repeated query returns repeated positions. The
GRO reader now carries its inventory into MolSys. DCD and
XTC coordinate queries with an empty
atom list retain the selected structure count and available per-structure
series. The XTC and DCD adapters opt in to a selected system query through
`_get_projected_system_attributes`. A request for metadata alone reads the
native XTC header or projects zero atoms via `slice(0, 0)` at the MDTraj
boundary. The same native Structures
converter supplies all requested fields, with one read per contiguous run of
distinct positions and one gather into output order. Keep the source form's
attribute declarations and source indices when querying the projected object.
The direct count and single-field getters remain available. An atom count can
require a separate one-structure probe because these readers lack a public atom
count. See [streaming and cursor ownership](SCALABILITY.md#xtc-and-dcd-structure-iteration).

The MDTraj AMBER restart reader supplies one structure with an optional
cell. Normalize the cell once and align it with the requested structure
positions. Its time can be an implicit zero and it does not expose stored
velocities. The OpenMM-backed `file:inpcrd` path can recover velocities
but omits time. See the [reader comparison](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#mdtraj-readers-and-compressed-pdb)
before substituting one route for another.

### Group-name and analysis fidelity

Stored group-name declarations are stable-inventory metadata, separate from
labels and ChemicalStates. Native inventory, supported typed dictionaries and
H5MSM carry their versioned registry and group map. Conversion preflight reports
selected declarations that a target cannot retain, including prospective
`from_naming_scheme` supplied by the caller. Strict conversion rejects detected
loss before target creation; ordinary conversion keeps its permissive policy.
Unknown context is never inferred from a format or a native class.

Direct PDB/GRO native readers accept the explicit source convention before
initial group classification and native connectivity inference. PDB file/text/
handler MolSys and Topology routes share that boundary. The generic dispatcher
uses interpreted native inventory before a semantic selection; raw output
indices still retain the reader's established selection route. It never applies
an output atom subset before interpreting those source axes. Existing native
metadata declarations do not implicitly reclassify stored types. PDB history
retains source_naming_scheme as an original operation input. Unsupported external
OpenMM source interpretations use the shared preparation refusal, with the
existing explicit-raise versus optional-warning/history policy; no native
fallback or default convention is introduced. Pure Topology projections retain
stable inventory and naming metadata, not ChemicalStates graphs or histories.
The context-aware name-only projection requests inventory without implicit bond
reconstruction when that reader exposes a connectivity policy; explicit engine/
inference requests retain their normal semantics.

The selected native PDB profile composes the general
`build.infer_covalent_bonds` policy on source structure index 0, before output
extraction. Its `excluded_inference_policies` explicitly retains stored disulfide
and metal-coordination edges without adding proximity-derived ones. Groups
without an exact template have no geometric fallback. The typed selected source
group indices scope that exclusion; other groups' coverage and observed-H
limitations remain in their owning candidate reports. Stored edges keep their
evidence and are not chemically recertified. Missing/ambiguous/symmetry-specific
declarations are not replaced by nearby observed sites. Conflicting declared
sulfur partners remain stored and flagged in the original reader history.
The separate public disulfide detector produces geometric candidates, including
competing partners, without applying bonds. This bounded native policy does not
promise general ligand chemistry, water reconstruction, metal coordination or
oxidation-state assignment. The standalone inference tool retains all source
structures and its independently selected state/structure scope.

Named analyses omitted by a target are reported in the `interactions` scope,
including empty named results. Adding missing naming context uses the existing
invalidation policy on the independent molecular output; the report exposes
lost selected evaluated coverage, including evaluated-empty structures. Matching
context, unevaluated coverage and unselected structures do not invent this
invalidation loss. Source snapshots remain unchanged. Report scope does not
certify scientific methods, schema validity, dependencies or writer availability.
See [the owning #549 record](archive/resolved_bugs/reconcile_legacy_amino_acid_name_mappings_with_native_protonation_labels.md)
and the public conversion/preflight documentation for boundaries and evidence.

### Contractual MDAnalysis forms

`MDAnalysis.Universe`, `MDAnalysis.AtomGroup`, and `MDAnalysis.Topology` are
Tier 1 interoperability forms within an explicit, target-aware scope:

- `MDAnalysis.topology.PDBParser` refers to a complete filename. Copying
  the parser retains the filename. Both topology projections parse only the
  inventory and reject structure requests. MolSys projection closes its
  temporary Universe after gathering the requested models. MDAnalysis and
  ParmEd PDB coordinate routes check ordered model records before reading
  local files. Repeated atom indices collapse in source order for these
  inventory projections. The raw MDAnalysis topology subset requires at
  least one atom.

- `MDAnalysis.Topology` represents topology only. Atom subsets are
  materialized without structures; a structure request is rejected.
- `MDAnalysis.Universe` delivers its available topology together with
  coordinates, optional velocities, time, and orthogonal or triclinic box
  geometry. Random frame access and conversion restore the caller's active
  frame. The [attribute iterator](SCALABILITY.md#mdanalysis-universe-attribute-iteration)
  reads only the requested chunk and restores the reader after each read.
- `MDAnalysis.AtomGroup` is treated as a real subset. Converting or extracting
  it uses only its retained parent atoms. Atom-level queries address local
  positions, including reordered and repeated references. Labels, group
  membership, formal charges and structural vectors use the same local order.
  [Native predicates and inventory cursors](../tests/form/MDAnalysis_AtomGroup/test_local_inventory.py)
  keep these positions. For parent atoms `[3, 1, 3, 2]`, a predicate
  matching only atom 3 returns `[0, 2]`. A native MolSys block keeps unique
  parent positions `[1, 2, 3]` with the corresponding coordinates.
- The bond axis counts retained physical bonds once. `bonded_atoms` lists
  each neighboring occurrence. `bonded_atom_pairs` preserves the provider's
  endpoint order on the retained graph. A repeated endpoint makes that
  pair ambiguous. Request it on a unique view or select unambiguous bonds.
  `inner_bond_index` includes bonds with both endpoints selected.
- Native `atom_id`, `group_id`, and `chain_id` values retain source identity as
  strings; duplicate source IDs are not renumbered merely to make them unique.
- MDAnalysis residues map to groups. Within each segment, a nonblank
  `chainIDs` entry supplies the chain ID. A missing chain label falls
  back to the segment label. The native chain name keeps the segment
  label. MDTraj stores that label on each retained group and requires
  one chain per group. Use explicit `elements` before `types`. Preflight
  checks retained insertion codes, distinct residue numbers and separate
  atom types. Components, molecules and entities follow the available
  evidence after import.
- A source bond table supplies partial connectivity even with zero rows.
  Formal charges alone retain a chemical state with unavailable connectivity
  and unassigned components. With neither source of evidence, conversion
  leaves the chemical domain absent. Attribute availability checks consider
  only the selected view. Reports identify opaque MDAnalysis bond labels only when both bond
  endpoints are retained. AtomGroup reports resolve local positions to the
  parent Universe before checking bonds.

Self-conversion to a Universe or AtomGroup materializes the requested atom and
frame subset in memory. Independent inventories require unique parent atoms
so that retained connectivity can be assigned unambiguously. Coordinate
queries can gather repeated atoms. Editing atom names or coordinates through
`msm.set` is unsupported on the provider. Edit a native copy instead.
`MemoryReader` requires a uniform time
axis. Use `molsysmt.MolSys` to retain irregular time arrays.

Conversion preflight inspects optional metadata on distinct selected source
structures without requesting their vector arrays. For native structures it
reports forces and incomplete series with observed values. MDTraj also omits
velocities. The resident targets report when numbering changes or when a
missing time series becomes positional time. The reader returns to its
active structure after both preflight and conversion. Recorda captures
the source indices and the observed field counts in the executed projection.

This contract does not promise preservation of arbitrary user-added MDAnalysis
topology attributes, transformations, auxiliary readers, analysis caches, or
custom trajectory-reader state. Those features require separate evidence before
they can be advertised as contractual.

### Read-only chemical coverage assessment

`physchem.get_chemical_readiness` is an experimental form-agnostic stored-field
audit for one state and at most one structure. It accepts incomplete native
domains rather than invoking the complete-graph guard used for CIP and rings.
The versioned detached dictionary reports source indices, per-field coverage,
unsupported encodings, limited integrity conflicts and declared edge evidence.
Selections include incident bonds and report their crossing boundary. Native
state resolution remains authoritative; an ambiguous reference or absent
structure-state association leaves chemistry unassessed rather than selecting
the first state.

The audit creates no chemical store and performs no repair or perception.
Stored availability, connectivity completeness and edge evidence do not certify
valence, protonation, aromaticity, stereogenicity or docking readiness. Unknown
property origins stay unassessed. Explicit H atoms and stored virtual/implicit
H counts are separate observations. Coordinate finiteness uses explicit nm
conversion through PyUnitWizard, not a conformer-quality or periodicity test.
H5MSM 0.5 numeric selections reuse the bounded form iterator and read only the
selected coordinate frame/atom rows; independently combined layers need declared
identity atom-axis links. Rich string selection retains existing public
selection behavior. Native inspection adds no optional engine or attribution
boundary. See the [user contract](../docs/content/user/tools/physchem/get_chemical_readiness.md)
and `tests/physchem/test_get_chemical_readiness.py`.

Rule version 2 of `molsysmt.chemical_readiness@1` adds `basis` to
`fields["covalent_multiplicity"]`. Use the field's own state-local bond
indices. The field excludes dative rows. An independently supported
integer gives basis `bond_order` only where an aromatic flag has not
superseded it. An aromatic multiplicity can have a known origin without
an integer order. Unknown origins stay unassessed through conversion.

For SMILES and SMI, `MolFromSmiles` supplies the graph. Only the direct
native route also compares each token with RDKit query syntax. The query
retains the distinction between `-` and adjacency, including ring closures.
Require the same ordered atomic numbers, bond count and every endpoint
pair before using any syntax from that record. Attach evidence by graph
bond index before sorting, projecting and renumbering. Keep arbitrary
RDKit graphs, CXSMILES extensions and unsupported expressions outside
this inference. The [source tests](../tests/form/string_smiles/test_multiplicity_evidence.py)
compare two spellings of benzene, inspect the ibuprofen graph and
reject mismatched query axes. See [native storage](h5msm_format.md#covalent-multiplicity-basis).

### Exact residue template coverage

`build.get_residue_chemical_coverage` adds a read-only group report to the shared
stored-field audit. Numeric selections are source group indices; rich selections
resolve atoms and inspect their whole groups. Required atom-to-group membership
is validated without synthesizing hierarchy for coordinate-only or ungrouped
sources. Each selected group remains represented, including unsupported cofactors.

Exact amino-acid database names and curated MSE/SEP/TPO/MLY heavy templates define
the supported comparison scope. Sequence aliases never justify parent templates.
Unique atom names provide correspondence. Candidate H inventories are retained
without choosing protonation from a missing-H score. Missing terminal OXT, chemical
valence, environmental protonation, inter-group chemistry and repair placement
remain unassessed. Curated modified templates support declared order comparison;
legacy amino-acid variants do not provide reference orders. Unknown source edges
and orders cannot become covalent relationships or fabricated values.

Template provenance records packaged hashes and available upstream evidence;
property origins remain unknown unless declared. The nested chemical-readiness
report preserves its state, frame, units and bounded H5MSM access contract.
Template resources and bond-field lookups are reused within one assessment;
connectivity compares each group's partitioned records without repeatedly scanning
the whole selected bond table. No new optional provider or attribution boundary
is introduced. See the [user contract](../docs/content/user/tools/build/get_residue_chemical_coverage.md)
and `tests/build/test_get_residue_chemical_coverage.py`.

### Explicit chemical-template preparation

The experimental `physchem.assess_chemical_template` and
`physchem.apply_chemical_template` accept supported forms through the existing
chemical-domain conversion routes. Assessment reads no coordinates; native and
H5MSM 0.5 inputs reuse the shared chemistry reader. Explicit state selection is
independent for source and template. The exhaustive `(n_selected_atoms, 2)` map
contains full-input template indices then source indices, including explicit H.

Without a context map, the scope is one closed selected component, or fragments
of that component when explicitly completing its graph. The default
`connectivity_policy='require_same_graph'` requires the same stored covalent
edges and complete declared template assignments. Explicit
`complete_from_template` adds missing mapped covalent edges to an incomplete
source; unexpected edges and known conflicts still fail. A disjoint explicit
`context_atom_correspondence` allows a selection with external neighbors,
including a polymer group. It must cover all required neighbors and incident
stereo references; context mode supports only the same-graph policy.

Only absent supported assignments are filled. Context atoms and outside-only
bonds remain unchanged; without context, boundary relationships remain unassessed.
Aromatic/stereo encodings requiring normalization remain unassessed. No atom or
coordinate is generated, no protonation state chosen, and no template authenticated.
Whole-input connectivity completeness is justified by the exhaustive declared
template map, not by conversion success. Proper subsets and context applications
preserve global completeness and retain their scoped evidence in the report.

Application creates an independent MolSys, retaining stable atom identity,
structures/units/box and structure-state associations. Only the selected state is
replaced. Chemical changes conservatively invalidate named interactions on the
returned copy through its native lifecycle; an identical repeat preserves them.
Failed preflight changes neither input and carries a detached assessment in the
catalog-backed error. Chemical-state assignments remain in `ChemicalStates`.

The detached `molsysmt.chemical_template@1` report retains indexed assignments,
source/template states, correspondence, declared identity/version/checksum,
hydrogen policy, original producer version and elementary-charge units. Existing
edge evidence remains unchanged. Successful application also stores an independent
report envelope in the selected `ChemicalStates` preparation history. H5MSM 0.5
and `ChemicalStatesDict` preserve that history, including unchanged applications.
Extraction and later edits retain the original operation indices and producer;
historical indices do not describe the current atom/bond table. Successful
application credits executed MolSysMT through optional Ackredit; inspection and
failed application do not. Absence/provider failure cannot alter the science.

See the [public contract](../docs/content/user/tools/physchem/chemical_templates.md)
and `tests/physchem/test_chemical_template.py`. Declared aromatic-order normalization
and fixed-state H placement are separate implemented tools; neither runs implicitly
during template application. Broader chemistry and environment-dependent refinement
remain outside the frozen profile.

### Explicit CCD references and stable label correspondence

`physchem.get_chemical_template` constructs a coordinate-free native reference
from caller CCD bytes, a selected local file/catalogue/cache directory, or explicit
individual `source='rcsb'` acquisition. An offline miss never becomes a network
request. The streaming selector retains the selected decompressed block and
hashes the complete original resource. It respects CIF text fields, compression,
duplicate blocks and source replacement. Physical-line and retained-definition
buffers have separate estimated quarter-memory budgets; these do not bound the
parser, native object or process RSS.

The named `ccd_tables` projection requires no RDKit and retains unknown radical,
conjugation and interpretation scope. The default `ccd_canonical_descriptor`
selects an exact descriptor program, uses optional RDKit and reuses accurate CIP
primitives. Assignment requires graph/charge/aromatic/H compatibility and agreement
across every admissible mapping. Missing descriptors, incomplete declarations,
unsupported models and conflicts remain explicit. Truncated enumeration cannot
certify consensus. Aromatic triples/quadruples are outside this interpretation
profile, without a general claim that the source chemistry is impossible.
CCD case-insensitive order/aromatic/stereo codes are normalized according to the
dictionary; original source bytes retain the exact declarations.

Ordinary indexed H can be projected to stored heavy-atom counts, retaining both
atom/bond source maps. Lossy isotopic, charged, unknown-charge, isolated or
multiply linked H projections are refused; explicit atoms remain available.
Formal charges use the existing integer elementary-charge schema. The result
retains exact source bytes, revision/digests, descriptor choices/disagreements,
producer software and detached bibliography in the existing ChemicalStates
preparation-history envelope. H5MSM/typed dictionaries preserve original operation
axes; historical maps do not certify current indices after editing/extraction.
No ideal/model coordinates, protonation prediction or observed-system edits enter
construction. Optional attribution credits only executed software and consulted
definitions; descriptor program metadata is not runtime software credit.

`topology.get_atom_name_correspondence` reads stable names/elements through public
form-agnostic queries. It requires exact unique names and compatible elements in
explicit scopes, returning query/reference full source-index pairs. Repeated or
invalid indices and absent/ambiguous/incompatible names are refused; empty pairs
retain shape `(0, 2)` and int64 dtype. This is a label map, not graph matching or
chemical identity. Template application still performs its complete chemical
assessment. No chemical-state or coordinate context is required for this stable
inventory operation.

Both surfaces remain experimental. Their source contracts and deposited MK1/BTN
application controls do not establish bound-state correctness, docking acceptance,
an installed consumer pair or a new addon facade. See the
[reference tutorial](../docs/content/user/tools/physchem/chemical_templates.md),
[label contract](../docs/content/user/tools/topology/get_atom_name_correspondence.md)
and `tests/physchem/test_ccd_template_application.py`.

### Hierarchy selection delivery

After resolving atom selections, `basic.select` projects group/component/chain/
molecule/entity indices through public `basic.get`, including empty and nested
selections. A declared attribute can be delivered through conversion rather than
a direct form getter. Projection must honor that route instead of assuming a
`get_X_index_from_atom` callable exists. This reuses the existing source-axis
contract without inferring hierarchy. See `tests/basic/select/test_hierarchy_fallback.py`.

### Contractual chemical interoperability forms

`rdkit.Mol`, `openff.Molecule`, `openff.Topology`, `parmed.Structure`,
`string:smiles`, `file:smi`, `file:mol2`, and `file:psf` are Tier 1 within target-aware
chemical contracts:

- RDKit preserves supported native graph fields, atom and bond stereo,
  aromaticity, isotope, formal charge, conformers, namespaced identity, and
  supported partial-charge properties. Read `_MolSysMTPartialCharge` in e
  on the source axis before selection. If any entry exists, the native
  column is authoritative. Keep gaps, refuse nonfinite values and avoid
  filling gaps from other charge models. Without that column retain the
  first complete finite external property. The [shared importer](../molsysmt/form/_charge_import.py)
  gives OpenFF and RDKit the same nullable storage and evidence semantics.
  Native export rejects changes
  to explicitly declared radical electron counts during RDKit sanitation. This
  includes open fragments whose covalent cut changes the perceived valence.
  On export to RDKit, both MolSys and OpenFF Molecule accept unique atom
  indices in request order. MolSys extracts the induced graph in source
  order and applies the requested permutation to the final RDKit graph
  and conformers. RDKit atom map numbers pass directly between OpenFF
  and RDKit. They are separate from native atom IDs. Native imports report
  map numbers omitted on the selected atoms. For RDKit, inspect
  `return_report=True` for `atom_map` under `source_metadata` or use
  `strict=True` to refuse the loss before importing. Recorda can retain the
  selected and omitted counts under `rdkit_atom_maps`. A native H5MSM
  round trip preserves the resulting IDs and cannot recover the original
  map numbers. See the [round-trip control](../tests/form/rdkit_Mol/test_chemical_metadata.py).
  A full RDKit permutation preserves the title, public scalar properties
  and conformer metadata. Selecting conformers by position preserves their
  IDs even on repeated requests. Sanitize an extracted fragment again.
  Implicit hydrogen counts can change at cut bonds. Check the projected
  graph before exporting charges to OpenFF. Refuse partial coverage or
  a charged graph that would gain uncharged hydrogens on expansion.
  See the [metadata controls](../tests/form/rdkit_Mol/test_graph_metadata.py).
  The [RDKit reader](../molsysmt/form/rdkit_Mol/_annotations.py) checks the
  OpenFF double property `fractional_bond_order` independently of the graph
  order. Where present it supplies the native fractional value. A native
  fractional value alongside an integer order, or different from the
  graph order, is exported as this property. A graph-only aromatic bond
  still supplies 1.5 on import. Without a nominal integer order, an explicit
  1.5 and this graph default are indistinguishable on native readback.
  Avoid inferring a calculated order from that value.
- OpenFF Molecule preserves conformers, atom and bond chemistry and E/Z
  reference atoms on native import. [OpenFF atom data](../molsysmt/form/openff_Molecule/_atom_data.py)
  uses the global molecule order for both OpenFF forms. Each molecule can
  supply a complete finite vector of partial charges in e or leave it absent.
  Presence means at least one molecule supplies values. Queries return a
  detached quantity in request order with NaN on missing molecules, or
  None if the source has no values. MolSys stores the retained values as
  nullable atom assignments. If none survive selection, the field is absent.
  Reading charges implies no method, force field or particle table.
  Formal charges must be integer counts in the native Int16 range. Keep
  fractional bond orders finite and separate from integer orders.
  Atom IDs use local source indices and can repeat. OpenFF
  `properties["atom_map"]` labels have different semantics. The preflight
  reports selected labels omitted by native import, H5MSM, OpenMM Topology
  or SMILES as source metadata. For native Topology, Structures, OpenMM
  Topology and SMILES it also reports selected partial charge loss in
  the molecular mechanics scope. See the [reordered and mixed cases](../tests/form/openff_Topology/test_chemical_contract.py).
  OpenFF Topology combines graphs independently of conformer counts.
  Conversion from OpenFF Topology to RDKit goes through MolSys. Its report
  includes selected map labels, omitted group and chain labels, omitted
  conformers and a dropped periodic box where present. A direct OpenFF
  Molecule export retains the full selected ensemble and map labels.
  Native import preserves the source molecule as one owner, even with
  multiple groups or atoms missing group labels. A contiguous run of
  matching `residue_name`, `residue_number`, `chain_id` and `insertion_code`
  within one molecule defines a group if the name and number are present.
  Chains use contiguous declared IDs and restart on each molecule.
  Missing parents stay unknown. Native import reports incomplete group
  labels and omitted insertion codes. Direct OpenMM export retains the
  insertion codes and uses Toolkit defaults for missing parents. Native
  OpenMM export requires groups for every selected atom. OpenFF hydrogen
  atoms are explicit. Its native chemical state forbids implicit hydrogen
  addition on export to RDKit.
  Its native MolSys and Structures adapters transport a periodic box independently of
  positions. A single molecule supplies the first pose. With multiple
  molecules, require `use_first_conformers=True` before calling OpenFF
  `get_positions()`. The caller vouches for shared placement. No pose is
  available if any molecule lacks a conformer. Both cases and any omitted
  extra conformers appear in the conversion report. Topology-only exports
  report dropped positions and native Topology also reports dropped boxes.
  Convert a Molecule to preserve its entire ensemble.
  Structures accepts repeated atoms in request order. MolSys and Topology
  select unique atoms in source order. Each available position set or box
  supplies row zero. Selecting it twice repeats the row. An empty structure
  selection skips reading positions. No provider structure label is inferred.
  Count the available structures directly from OpenFF conformer counts
  and the presence of a box. A count query must avoid reading coordinates.
  Both preflight and conversion reject an unavailable structure index,
  even for graph-only input. Passing `structure_indices=None` to conversion
  explicitly drops positions. Validate the requested row against the
  effective geometry policy when opting into a shared pose. See the
  [conformer controls](../tests/form/openff_Molecule/test_conformer_axis.py).
  The OpenMM adapter restores formal charges after OpenFF supplies the
  hierarchy. It retains selected atoms once in source order with global IDs.
  Direct conversions between OpenFF Molecule and Topology keep the complete
  atom inventory in source order. An atom subset or permutation fails
  explicitly. Converting a Molecule to Topology preserves the selected
  conformers in its contained molecule, with the first one supplying the
  topology position set. The reverse conversion requires a single OpenFF
  Molecule. It copies the embedded ensemble by default, while an explicit
  structure selection addresses the topology's one exposed pose. Use
  `copy_if_all=False` to borrow the contained molecule when retaining the
  whole ensemble. The conversion report and Recorda identify the loss of
  the topology's periodic box. See the
  [public controls](../tests/form/openff_Topology/test_geometry.py) and
  [Forgejo #769](https://git.uibcdf.org/MolI/molsysmt/issues/769).
  RDKit to OpenFF accepts unique atoms in request order and repeated
  conformers. Relative double-bond tags require verified E/Z labels on a
  private copy. Use explicit hydrogen atoms with per-atom charge arrays.
  OpenFF expands implicit hydrogens and a charge series cannot cover
  additional atoms. The report identifies implied hydrogen expansion and
  omitted nonpositional RDKit conformer IDs. Explicit isotope labels on
  selected atoms are refused because OpenFF cannot represent them.
  Whole-inventory OpenFF Molecule copies and conformer selections retain
  typed properties and per-atom metadata without converting the graph.
  When the atom selection changes that inventory, the RDKit projection
  reports structured molecule properties converted to text and omitted
  atom metadata on retained atoms.
- Direct RDKit SMILES text and `.smi` writers serialize the selected graph
  from a private copy and keep its atom map numbers. The OpenFF SMILES
  writer produces unmapped text and uses RDKit only for a changed atom
  inventory. Reports identify conformers, assigned partial charges, atom
  labels and independent fractional bond orders omitted by SMILES.
- ParmEd Structure preserves coordinate frames, unit cells, B factors, source
  atom types, chemical bond fields, formal charge, and mechanical partial
  charge. Per-atom mechanics follow atom extraction.
  [Engine exports](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#chemical-bridges-through-molsys)
  rebuild the selected hierarchy without editing ParmEd's cached topology.
  They retain each atom once in source order and use the one-based source
  position for an absent serial. Direct OpenMM Topology and Modeller
  exports keep insertion codes. Native inventory keeps each group boundary
  and number and omits the code. Identify contiguous runs of the same
  chain label before atom selection. Two runs separated by an omitted
  chain remain distinct. Both the direct and native routes to OpenMM and
  MDTraj omit dative edges. Native ChemicalStates can retain them.
  See [ParmEd structural projections](#parmed-structural-projections).
- SMILES strings and SMI files are reduced graph forms without partial charges
  or structures. Invalid SMI records fail with their source line, and multiple
  records become disconnected components in one requested `rdkit.Mol` target.
  Each written atom, including an explicit hydrogen, owns a position in the
  input graph. Counts such as the three H in `[CH3]` do not add positions.
  Read isotope, aromaticity, radicals, hydrogen policy and stereo on this
  axis. Reuse a parse only within one operation and isolate edits on copies.
  For `rdkit.Mol`, `remove_hs=True` applies RDKit hydrogen removal after
  selection while protecting mapped or isotopic H, hydrides, H₂, isolated
  H and double-bond stereo references. Report any reduction as `n_atoms`.
  Ask `convert` for the report when supplying reader options.
  `get_conversion_report` describes the default policy.
  Direct SMI to SMILES projection returns retained records in file order
  and drops record names. SMI file copying requires complete input.
  Native import reports omitted atom maps. OpenFF rejects a selected
  explicit isotope. The [graph controls](../tests/form/string_smiles/test_graph_projection.py)
  exercise loss reporting, selection, strict refusal and Recorda replay.
- MOL2 uses ParmEd as an encapsulated parser while MolSysMT validates Tripos
  source tokens. It preserves serials, names, Tripos atom types, groups,
  coordinates, optional box, partial charges, bond IDs, aromatic `ar`, and
  fractional amide `am` order. Unsupported bond tokens and multi-record files
  fail explicitly. A zero bond count yields a complete empty graph. The
  MOL2 reader takes the atom inventory from ParmEd and resolves the graph
  once from the file records.
- For MOL2 input, the PDB, MDTraj and OpenMM adapters select the native
  inventory once. Endpoints refer to source atom IDs, which must be unique
  and may be sparse. Selections keep distinct positions in file order.
  Tripos types such as `C.ar` supply their element prefix. An inventory
  entirely in the supported lowercase GAFF vocabulary uses that convention
  (`ca` is carbon, `na` is nitrogen). Explicit `Ca` and `Na` remain calcium
  and sodium. Unresolved elements fail at the MOL2 export boundary.
  Keep the native result to retain the original atom types, bond IDs
  and partial charges.
- MDTraj and OpenMM preserve atom IDs and represent `ar` and `am` as named
  bond types. The native amide convention requires an explicit covalent
  bond with fractional order 1.25, a false aromatic flag and no integer
  order. A fractional value alone is insufficient. MDTraj rejects order 4.
  Its topology accepts only the default structure selection and omits
  the cell. OpenMM Topology and Modeller take a single cell or pose
  (`'all'` or `[0]`). Trajectory and PDB accept repeated positions.
  A new PDB requires nonempty axes and stores new serials and CONECT
  endpoints. See the [source-based controls](../tests/form/file_mol2/test_external_exports.py).
- A whole-file MOL2 copy preserves source bytes. With `copy_if_all=False`,
  omitting the destination or supplying the exact source path borrows that
  path. An independent copy rejects aliases of the source. Selected MOL2 output
  through ParmEd writes one pose to a new path. The default selects pose
  zero. Explicit multi-pose exports fail. Atoms and groups are numbered
  from one. Untyped atoms use element labels and all-zero charges yield
  `NO_CHARGES`. Bond orders come from ParmEd, including possible inference
  for PDB inputs. A numeric order outside 1–4, 1.25 and 1.5 is rejected.
  On read, the periodic cell has an explicit structure axis. Coordinate
  projections preserve repeated positions, inventories use file order.

- A PSF path and a parsed OpenMM CharmmPsfFile use the same
  [reader](../molsysmt/form/openmm_CharmmPsfFile/_projection.py).
  Preserve the parser's string IDs, elements, hierarchy and explicit
  covalent connectivity, including an empty edge list. Do not infer
  missing bonds or assign chemical orders. Read current partial charges
  in elementary charge units and type labels from the parsed atom list.
  Store these working assignments in MolecularMechanics. OpenMM 8.6.1
  uppercases PSF atom records and parses integer types as numbers.
  The returned labels reflect the parser, including `N.PL3` for `N.pl3`
  and `7` for `007`. A whole-file copy preserves the exact tokens.
  Coordinates supplied separately are composition input. Preserve
  the original PSF for particle masses and higher-order term lists.
- For [PSF queries](../tests/form/file_psf/test_contract.py), keep repeated
  atom positions in query order. Read a file once for a joint assignment
  query and release that snapshot at the end of the call. A native
  conversion keeps each retained atom once in inventory order. A
  projection to either topology omits both working assignments. Only
  OpenMM Topology also carries the retained edges. See the
  [writing contract](#writing-parmed-files) and
  [Recorda fields](recorda_provenance.md#reading-pdb-and-mol2-projections).

These contracts do not imply arbitrary property-block preservation or a
multi-record SDF/MOL2 model. Those require a separate post-1.0 schema decision.

### Experimental native SDF interoperability

`file:sdf` is Tier 3 and reads/writes one V2000 or V3000 connection table with
no RDKit runtime dependency. Source atom and bond serials become string IDs;
all explicitly drawn hydrogens remain atoms. Coordinates are interpreted as
angstroms and converted through PyUnitWizard into native nanometers. Writing
extracts values explicitly in angstroms even under a different application unit
policy. Reading records explicit charge, isotope, supported radical counts,
ordinary covalent orders and aromatic type 4; it does not assign implicit
hydrogens, sanitize valence, perceive aromaticity from Kekule orders or assign
CIP labels from coordinates by default. An explicit keyword-only
`stereo_engine='rdkit'` opts into the optional scientific provider for supported
tetrahedral and double-bond stereo; the native parser still validates the graph
and retains the atom axis. `physchem.get_cip_stereochemistry` owns accurate
Hanson 2018 CIP analysis, including pseudoasymmetry. It is form-agnostic and
read-only, with full-graph ranking before output selection.

V3000 coordination type 9 maps to `bond_type='dative'`, with the first source
endpoint as donor and the second as acceptor. This is the adapter's explicit
orientation convention, consistent with RDKit; it is not chemical donor
perception. Native dative bonds default to `joins_components=False`. No covalent
order is invented for type 9. Writing requires V3000 and both roles, then orders
the serialized endpoints by those roles rather than by native sorted storage.
V2000 type 9 is rejected as an unsupported extension. The reader accepts the
COORD/DATIVE display options, but native conversion reports losing `DISP` style;
identity copies retain the original bytes. Type 10 hydrogen relationships and
multi-endpoint coordination remain unsupported.

The default subset rejects active stereo flags. Both routes reject queries, valence overrides,
reaction maps, Sgroups, singlet spin, unsupported bond types and unknown CTAB
extensions. The chemical state owns explicit chemistry; the format reader does
not create an alternative chemical store. Unsupported data never becomes a
fabricated default. The optional provider supports 2D wedges and supported 3D
representations, stores R/S or r/s in ChemicalStates, and preserves cis/trans
with source reference atoms on double bonds. Absolute E/Z is a separate CIP
analysis output, not a claim about the reference pair. Unsupported enhanced,
non-tetrahedral and uninterpretable parity-only stereo remain errors. The writer
verifies serialized configurations before touching the destination. A verified
stereo route is accounted for in `convert(..., return_report=True)`;
`get_conversion_report` has no converter-option arguments and describes the
ordinary default route. These bounded limits keep uibcdf/molsysmt#215 open
pending the broader representative-source validation.
Documented inactive zero values of V3000 atom/bond flags are accepted, without
creating query, stereo or hydrogen assignments. Unknown and repeated fields
still fail, even with zero values.

An SDF writer needs a complete graph, explicit formal-charge and radical-count
vectors, one chemical state and exactly one selected structure. It validates
the full payload before opening the destination. `ctfile_version='V3000'`
removes the V2000 limit of 999 atoms or bonds and fixed coordinate widths.
Native atom aromaticity must agree with the explicit aromatic bond types that
the format can carry; unencodable or contradictory assignments fail explicitly.
Atom selections follow native MolSys extraction order (ascending source atom
indices when topology is present); bonds and coordinates follow that same map.
Writing assigns sequential one-based serials and cannot preserve arbitrary
native IDs/names, hierarchy, interactions, mechanics or extra structural fields.
Reports identify non-default component-joining assignments and separate numeric
dative orders that cannot survive SDF serialization; strict mode rejects them.

SD property blocks have no general native schema yet. Conversion into native
objects rejects them unless `discard_properties=True` explicitly authorizes
their loss. `return_report=True` identifies this loss; `strict=True` rejects it
even when discarding was requested. Full-axis SDF identity conversion and
`copy(..., output_filename=...)` preserve the original bytes and properties.
For literal `selection='all'` and `structure_indices='all'`, the identity route
checks only the single-record envelope (header/count fields, `M  END`, `$$$$`),
not CTAB chemistry or property grammar. Source valence overrides, legacy
versionless records and other unsupported chemical encodings can therefore be
copied unchanged without an optional provider. Its exhaustive `exact` report
certifies byte preservation, not chemical validity or native readability.
Malformed envelopes fail before destination mutation. Explicit index lists
and native/attribute routes remain subject to native interpretation.
Subset file output requires an explicit path and the native supported subset.
SDF reports remain non-exhaustive for cross-form conversion. Multi-record files
and unselected multi-frame output fail instead of taking the first entry.

Contract and optional differential evidence:
`tests/form/file_sdf/test_native_contract.py`, `test_coordination.py` and
`test_reference_corpus.py` in that directory. The committed synthetic corpus
tests 17 molecular graphs in 46 supported source encodings without a runtime
toolkit; three valence-override records exercise required rejection. Generation
instructions and producer version are stored with the corpus. This is bounded
compatibility evidence rather than chemical perception or stereo coverage.
BIOVIA's
[CTFile Formats 2020](https://discover.3ds.com/sites/default/files/2020-08/biovia_ctfileformats_2020.pdf)
defines the syntax and precedence. RDKit's reader is a reference implementation,
not an additional required dependency or a claim of full compatibility.

## OpenMM coordinate projections and runtime snapshots

### Constructing OpenMM models and reading a live pose

The [constructor checks](../tests/form/openmm_Topology/test_engine_construction.py)
compare a selected TIP3P group against known masses, charges, Lennard-Jones
parameters, constraints, positions and a triclinic cell. The registered
adapter and `msm.convert` each receive independent inputs. Select whole
groups recognized by the force field. Each selected atom appears once in
source order. With an OpenMM topology supply positions on the original
axis or the retained axis in that order. The low-level topology builder
uses NoCutoff for an unspecified method. The public dispatcher resolves
stored settings and library defaults first. A periodic box alone does
not authorize a periodic force calculation.

A System carries the default box and parameters. A Context may await
positions or receive one pose. A Simulation owns an independent topology
and takes the first selected pose, including its cell. Establish a common
chemical state across the whole selection before reading just that pose.
The choices of a named integrator are independent of stored observations.
Give the temperature and step explicitly to compare low-level and public
calls. The default public configuration sets a bath of 0 K and a step
of 1 fs for Context or 2 fs for Simulation. A supplied Context integrator
keeps its own settings. See the [configured controls](../tests/form/openmm_Topology/test_configured_integrator.py).

When reviewing `return_report=True`, distinguish the selected atom labels
omitted from System and Context, the coordinates omitted from System,
the extra poses omitted from Simulation, and native observation fields
such as velocities and times. The report covers specific losses. A strict
refusal precedes force-field construction. See [Recorda](recorda_provenance.md#inspecting-openmm-conversions)
for the actual selection and settings.

The [live access checks](../tests/form/openmm_Simulation/test_runtime_exports.py)
compare getters, ordered writes and both iterator axes with a Reference
Context. Structural field iteration reads the requested buffers once at
cursor creation. Repeating structure zero yields repeated observations
of that instant, even after the live positions change. For inventory
labels use a separate cursor on the Simulation. A bare Context exposes
particle indices. Its System has no structure traversal. A standalone
Topology supports inventory traversal and a separately addressable box.
Use `get` for that box, including repeated or empty reads. An edit
requires the full record or row zero.

Position edits through Simulation or Context require distinct selected
indices and one length vector per particle. They leave time, velocities,
unselected positions and box unchanged. No constraint projection or
dynamics is performed. A Simulation with unequal topology and particle
counts rejects vector reads, edits and structure exports. Equal counts
alone cannot identify an external reordering.

### Traversing an OpenMM inventory

Use the provider's own selected getters to build a resident inventory
cursor. `openmm.Topology` and native topology share the row traversal in
[`_inventory_iterator.py`](../molsysmt/form/_inventory_iterator.py).
Keep validation and selection in each provider. Apply the iteration
window to the returned rows. Only the selected values need to be kept.
Preserve repeated positions, ragged membership and independent output
dictionaries. A topology with a periodic box still has no trajectory.
Exercise the box setter and the [inventory tests](../tests/form/openmm_Topology/test_inventory_ions.py)
together.

The OpenMM group getter and native reader check CHARMM `POT` and `CLA`
on the full source. Require a single atom of the matching element (K or Cl)
without any incident bond. A subset cannot turn part of a larger group
into an ion. Keep the generic name catalog independent of these contextual
labels. Preserve the source names, elements and any supplied formal charges.
PSF partial charges and force-field types stay on the mechanical atom axis.
When the PSF reader selects only after attaching assignments, pass the
final positions to the inventory evidence collector.

### Explicit periodic basis reduction

Native `MolSys` exports to OpenMM Topology, Modeller, System, Context and
Simulation accept `box_basis='reduce'`. Standalone native Topology
accepts the same option with an explicit `box`. The default forwards
the supplied basis to OpenMM. The explicit option delegates to
`pbc.reduce_triclinic_box` for the selected cell. A right-handed,
already aligned lower-triangular box retains its lattice and Cartesian
axes, and the independent source retains its native geometry and analyses.

The reduction report gives integer maps for fractional positions and image
coefficients. Changing a stored box through a native editing operation still
uses the normal interaction invalidation policy. A rotated box requires
coordinated alignment of the system and cell before export. The engine
forms retain their existing one-box convention.

Native coordinate-carrying exports read their positions in the canonical
source atom order used for the receiving topology. The
[resolved basis record](archive/resolved_proposals/support_explicit_periodic_cell_basis_conversion_for_openmm_export.md)
contains validation for both the lattice and atom correspondences. [Forgejo
#81](https://git.uibcdf.org/MolI/molsysmt/issues/81) and
[#680](https://git.uibcdf.org/MolI/molsysmt/issues/680).

### Reading PDB poses and editing PDBFixer

When reading a `file:pdb` path or `string:pdb_text`, OpenMM associates later
model coordinates with its first topology by position. For explicit MODEL blocks, the
adapters compare ordered ATOM/HETATM identity columns, including serials,
alternate location markers, chain breaks, element and formal charge. The
OpenMM PDB reader checks the ensemble during loading. PDBFixer receives
only the requested model and checks its records against the first model.
These checks cannot detect two coordinate triples exchanged under unchanged
labels. For reordered sites, use the native reader with the complete source
and verify site identity before exporting. An existing OpenMM PDBFile has
already discarded the later atom labels.

A PDB path or text to PDBFixer accepts one explicit zero-based model position or
defaults to model zero. Retain the original header and trailing CONECT data
without serializing the selected coordinates. The complete result keeps
deposited sequence and modification records. An atom subset clears the source
reference and records tied to the old inventory. The native PDBFixer export
cannot reconstruct all deposited records. It restores the first selected
native cell, subject to OpenMM's reduced basis requirement. For a single
location per atom, verify parser serials and rounded positions before
restoring native coordinates, IDs, known formal charges (including zero)
and representable bond type and order. Retain additional parser edges.
Recorda reports the original cell index under `companion_box` and the
state index, position source and chemistry counts under `pdbfixer_pose`.

For PDB paths and text, requesting calculated connectivity alongside
stable molecule membership must preserve the membership obtained in
isolation. Inferred bonds can affect a component query. An existing
OpenMM PDBFile or PDBFixer object cannot supply deposited model IDs or
times. Consult the original PDB for deposited observations.

PDB text and OpenMM PDBFile are read-only through `set`. PDBFixer accepts
finite coordinates for unique source atoms on its single pose. Reject an
invalid assignment before writing. An iterator created before a subsequent
edit retains its own position snapshot. The [access controls](../tests/form/string_pdb_text/test_pose_exports.py)
cover repeated and reordered reads, structure chunks, atom inventory
chunks and mixed-axis refusals for all three forms.

PDB text also exposes entity labels, component labels and internal
bond relations through [the selected inventory](../tests/form/string_pdb_text/test_get_topological_attributes.py).
An empty edge list and a zero count describe an isolated represented group.
Keep these separate from unavailable bond orders and times.

PDB and OpenMM Modeller conversions to System share a parameterization
path. Public dispatch resolves the configured water model or implicit
solvent and the nonbonded settings. The low-level adapters take the solvent
model explicitly. Their `non_bonded_cutoff` is a positive length for methods
using a cutoff. The additional options `rigid_water`, `hydrogen_mass` and
`flexible_constraints` apply to these two System routes. A System stores
no coordinates. A Simulation takes the first selected pose and requires
at least one particle. See the [path controls](../tests/form/file_pdb/test_openmm_exports.py).

`openmm.PDBFile` exposes all loaded coordinate models on the structure axis.
Direct coordinate queries retain requested atom/model order and repetitions;
the count query counts those selected entries. Its one topology box is repeated
for the selected models, not interpreted as independently measured model boxes.
Coordinates and boxes carry quantities and follow standard length policy.

Same-form PDB extraction retains source-sorted unique atoms and aligns every
selected model with that inventory. Model order/repetitions survive. Full
copies are independent; `copy_if_all=False` permits unrestricted source reuse.
Projection updates the reader's known position stores and numpy cache together
without PDB serialization, coordinate rounding or new bond inference. This
bounded OpenMM adapter coupling requires receiving when provider layout changes.
It does not deep-copy unselected coordinate models. At least one model is
required for a PDBFile projection; direct empty structure queries remain shaped.

Modeller extraction also uses source-sorted unique atoms, a separate topology
and two-dimensional positions for its single pose. It admits only `all` or `[0]`
on that structure axis. Copies do not share topology or coordinate data. A
PDBFile-to-Modeller conversion deliberately takes the first selected model
(model 0 by default), not a trajectory. PDB-to-MDTraj trajectory conversion
instead retains all requested models and the box, with MDTraj's nm/float32
coordinate representation. Native MolSys projections deduplicate inventory
and coordinates together; native Structures-only queries retain positional
request order. These projections do not establish heterogeneous-model identity.

For PDBFile input, an empty structure list yields native coordinates shaped
`(0, n_atoms, 3)` and, for periodic input, box vectors shaped `(0, 3, 3)`.
Use the native `Structures` constructor to represent that selection. Appending
zero structures to an empty object leaves it without the selected atom axis.
The separate native `Topology` conversion follows the unique-index requirement
of native extraction. MDTraj topology conversion uses the shared OpenMM
hierarchy after public selection resolves the atom indices. Its legacy
`syntax` argument is optional metadata at dispatch.
[OpenMM PDBFile controls](../tests/form/openmm_PDBFile/test_conversion_axes.py)

OpenMM Modeller and PDBFile share the selected Structures reader contract
and MDTraj topology export. Restore atom IDs as serials and group IDs as
`resSeq` after MDTraj builds the hierarchy. Retain exact label spelling in
memory where integer conversion changes it. The MDTraj PDB writer requires
integer fields. The adapter converts decimal text on a private topology,
rejects nonnumeric required fields before writing, and follows the provider's
field widths and multi-chain serial numbering. PDB output loses leading zeros.
An OpenMM pose repeated in MDTraj keeps the same zero time for every copy.
PDB models receive output indices. Both conventions are synthetic.

MDAnalysis Universe to Structures reads each requested occurrence once,
including repeated positions. Copy optional fields before the next reader
visit, omit any series missing a requested row and restore the original
frame on success or failure. The same reader supplies the joined MolSys
and the registered Universe to MDTraj route.

An OpenMM Context is live and mutable; public coordinate assignment accepts
the shared single-structure selector and converts lengths explicitly to engine
nm. A captured State has no coordinate mutator: both public and direct setter
hooks refuse with `NotImplementedMethodError` and preserve the snapshot. Use a
Context or native Structures for editing. Neither coordinate access nor a
captured iterator supplies independent live-runtime copying; #592 retains that
separate contract. Source topology/chemistry transport still follows the native
domain rules above, without preparation, minimization or force-field inference.

### Reading sequence positions and records

Use the source group axis when projecting sequence text. Count caps in
three-letter text and apply selections before omitting caps in a one-letter
projection. Check complete three-letter tokens before slicing. Native
construction checks the complete alphabet even for an empty selection.
Report incompatible input separately from the replacement of a selected
name by its parent or unknown code. A known Biopython sequence length
remains meaningful when the letters are undefined. A record with no
sequence has no length. Sequence inputs have no coordinate structures.

Biopython group queries preserve case and positions. Inventory cursors
snapshot selected rows, including repeated indices and a last partial
chunk. Restrict a partially defined Seq to known positions before writing
FASTA or PIR. The [writer](../molsysmt/_private/sequence_writer.py)
validates every selected letter, stages in the target directory and
replaces the requested path only after serialization and close. Keep
in-memory undefined regions on a Seq projection. SeqRecord subsets and
in-place changes to sequence inputs remain unsupported.

Read FASTA and PIR records in occurrence order. Share decoded records
only during one public read or conversion. Each mutable SeqRecord output
must be independent. Whole-record conversion must reject subsets until the
adapter supports remapping features and boundaries. A scalar projection
of an entire native inventory concatenates the contributing groups.
Direct file queries, selectors and inventory iterators share the
[sequence record rules](../molsysmt/form/_sequence_records.py) with
one slot per record on the molecule, chain and entity axes. The record
token is the direct entity ID. Native entity IDs are local string indices.
PIR retains the record ID as the chain ID. FASTA assigns alphabetic chain
IDs. Empty records contribute no group and keep their record positions.
Preserve the file or the Biopython records to retain PIR annotations.
Check every record type, terminator and amino-acid code before molecular
projection. Reject a declared nucleic acid even when the letters overlap.
For query cost and coverage, see the [paired file tests](conversion_execution.md#fasta-and-pir-files-on-28-december-2026).
The [route comparison](pending_proposals/execute_every_declared_conversion_edge_in_the_test_suite_not_only_audit_it_stati.md#comparing-direct-and-native-sequence-routes)
also checks file record boundaries and the mixed 181L group inventory.

### Querying live and resident forms

The [getter inventory](development_plan_0_24_0.md#getter-and-attribute-review-by-form)
distinguishes declared fields, element-specific routes and values on an
object. Use `msm.form.get_attributes(form_name, output_type="list")` for
declared support and `msm.get_attributes(item)` for reported presence.
Inspect a specific field with `msm.has_attribute(item, attribute)`. A
successful read can still contain missing values for particular atoms.

For one Context or Simulation, a joint query for positions, velocities,
time and box fields uses one State, including when mixed with a particle
count or topology labels. Keep particle inventory on its original
provider. A State can provide a cell and time even without any particle
buffers. In that case it cannot establish a particle count. On a known
axis, `n_atoms` counts requested positions including repeats. A mask
intersects the selection before counting.

Resolve MolSysMT atom expressions on a Simulation using its topology.
For spatial expressions include the captured State so the selection,
cell and returned vectors share one instant. For numeric queries request
only the needed vector buffers. Verify matching particle counts before
combining a Simulation inventory with vectors. Each new call observes
the current runtime. This scope excludes external selection languages
and multiple live providers. See the [Reference tests](../tests/form/openmm_Simulation/test_runtime_exports.py).

A structure index of zero is independent of the simulation step
and a missing structure ID. A thermostat setting is available only if the
integrator supplies it. The recognized integrator name remains Langevin.

A declared `structure_index` can be read from a trustworthy structure
count. Preserve positions, order and repetitions. Keep an absent axis
distinct from an empty selection. TopologyDict and topology YAML carry
no structure-to-state assignment. Their legacy chemistry declarations
do not establish a structure axis.

System coordinate requests can reuse the atom reader on OpenMM Modeller,
PDBFile, PDBFixer, MDTraj Trajectory and MDTraj HDF5 paths. This also
applies to HDF5 velocities. Adapters opt in through
`_system_vector_attributes` after testing both scopes. Preserve the
[XYZ boundary](../tests/form/XYZ/test_public_coordinate_delivery.py).

For [Modeller pose access](../tests/form/openmm_Modeller/test_pose_access.py),
open separate iterators for inventory and structure fields. Repeated
structure zero refers to the pose captured at opening. Reopen the
iterator to observe an edit. Modeller and PDBFixer share the position
assignment boundary. Validate both axes, the source count and finite
lengths before replacing positions in the source unit. Reject repeated
destinations and preserve the topology, cell and unselected positions.

Both native inventory targets accept the same `get_missing_bonds`
policy from OpenMM Topology, Modeller, Simulation and PDBFixer. The
default permits template inference on an empty graph. Existing edges
remain explicit. A disabled search also governs the selection probe.
The stable Topology keeps membership and the MolSys carries the graph
in ChemicalStates. Check [joint queries](native_queries.md#selection-and-counts-on-foreign-inventories)
and the [executed conversion](recorda_provenance.md#reading-pdb-and-mol2-projections)
independently.

Simulation, Modeller and PDBFixer delegate individual topology queries
to their current OpenMM topology without building a copy. Explicit
conversions and mutable exports keep their own ownership rules. The
[owner checks](../tests/form/openmm_Simulation/test_runtime_exports.py)
verify signatures, targets and argument forwarding for 445, 445 and 346
getters respectively. They reject attempts to construct another topology
during individual reads and check bond orders and paired endpoints
under repeated, reordered selections.

On Linux with Python 3.14.10 and OpenMM 8.6.1, a 4,096-atom topology
contained one chain of 1,024 four-carbon groups with atom IDs starting
at 11. We report the median of five calls after warmup and measure
peak Python allocations separately. The table compares `97b45c939`
and the shared implementation.
The ID request selects `[4095, 1, 0, 1]` on the atom axis and must return
`["4106", "12", "11", "12"]`.

| Owner | Atom count before / after (ms) | Selected IDs before / after (ms) | Count peak before / after (bytes) |
| --- | ---: | ---: | ---: |
| Simulation | 5.602 / 0.386 | 14.457 / 0.889 | 1,010,550 / 9,142 |
| Modeller | 5.783 / 0.402 | 10.892 / 0.934 | 1,014,002 / 9,114 |
| PDBFixer | 5.931 / 0.456 | 15.658 / 0.938 | 1,018,142 / 9,118 |

These measurements describe single-attribute reads in this fixture.
Profile multi-attribute pipes and provider allocations independently.
Direct getters access existing evidence. The query takes no scientific
decision and writes no new Recorda operation. Explicit snapshot conversions
retain their [capture and ownership contract](#openmm-snapshots-and-runtime-ownership).

The [shared hierarchy projection](../molsysmt/form/_engine_inventory.py)
uses the complete OpenMM or MDTraj topology for derived labels. Single
fields, grouped queries and iterator batches preserve repetitions on
six axes. On MDAnalysis, check [the chemical controls](../tests/form/MDAnalysis_Topology/test_chemical_state_fidelity.py)
for the topology, universe and a reversed AtomGroup. Reading the
inventory and graph requires no trajectory visits.

### Bond queries on resident topologies

The [parent projection](../molsysmt/form/_bond_projection.py) uses the
provider's atom membership for groups, chains, components, molecules and
entities. Each requested parent has a row, including empty or repeated
positions. Its incident bonds have at least one endpoint in the row.
Internal bonds have both endpoints in it. A bond between selected parents
is incident on both and internal to neither. The whole system contains
both endpoints of every stored edge. Empty input does not establish
connectivity completeness.

Keep the bond order of the source table when projecting indices, pairs
and annotations. A joint engine query projects those fields before an
ordinary conversion can sort the table. Check a conversion by matching
atom endpoints through the atom map. The native and external molecule and
entity partitions can differ, so inspect `atom_index` on both systems
before comparing their grouped rows. The OpenMM and MDTraj adapters
derive stable molecule membership on the full inventory. A crossing bond
can join two molecules in the same component.
A chain is a declared label and may cross component boundaries.

The OpenMM and MDTraj topology getters deliver the providers' bond labels,
including missing labels. An aromatic label can coexist with an unknown
order. Native `bond_type` describes a chemical relationship. Treat the
[conversion rules](../molsysmt/form/_engine_bonds.py) separately from
reading the original label. For direct atom counts the OpenMM adapter
retains the scalar number of distinct incident or internal bonds and
MDTraj retains a list of counts. Request a parent or system count for
the same output shape across these adapters.

The [PDBFixer audit](../tests/conversion_truth/test_native_bond_seam_adapters.py)
checks selected native edges. PDB parsing can introduce or reorder edges.
Verified atom correspondence allows recovery of supported individual
orders. Strict preflight still flags the original bond axis and relationship
annotations when supplied. The [conversion receipt](../tests/form/openmm_Simulation/test_runtime_exports.py)
in Recorda reports the actual number of recovered annotations and
parser-only bonds. Reading existing fields adds no scientific assignment.

### Formal charges and missing labels

The [atom controls](../tests/form/test_atom_annotation_queries.py) check
OpenMM and MDTraj topologies, Modeller, PDBFixer and MDTraj trajectories.
[Simulation](../tests/form/openmm_Simulation/test_runtime_exports.py)
and [PDBFile](../tests/form/openmm_PDBFile/test_ensemble_axes.py)
also read the live topology. PDBFile can only report what its reader
retained. The provider owns the value for each atom, including a known
zero. A missing entry is `None`. The system query returns the whole
column. The atom query preserves the requested positions and duplicates.
Keep `has_attribute(..., include_none=True)` as a capability check. The
instance test requires a known entry for that field, even if that entry
is zero or false.

An unlabelled bond has unknown aromaticity on these topologies and on
native import. Read an explicit aromatic label independently of the
integer order. Never populate atom aromaticity from these labels.
Direct reads record no new assignment in Recorda. Explicit conversion
remains responsible for its projection evidence.

### Neighbors and legacy H5MSM

On the atom axis, `inner_bonded_atoms` contains one row per requested
position. Include only neighbors in the selection and keep isolated
atoms as empty rows. Repeating a selected atom repeats its row.
`inner_bonded_atom_pairs` lists each selected edge once in source order.
Use row lengths of `bond_index` or `inner_bond_index` for portable
per-atom counts across engines.

H5MSM 0.3 and 0.4 support a path and an open legacy handler. Read parent
positions from the declared axis. Skip missing memberships when following
links to a molecule or entity. Use both endpoints when filtering internal
edges. Keep the indices aligned with the stored bond table, including
repeated and reordered selections. For modular files use the file path.
The legacy handler deliberately rejects 1.0.

For explicit chemical states use the path. One public query scopes each
reader and its decoded inventory. Both 0.4 and modular paths resolve
integer and structure-associated states before reading assignments or
evaluating predicates. State selection does not replace the reference or
change the stable inventory. Keep the legacy handler's direct reference
tables separate from a selected state's edges. Reject missing or mixed
associations when the caller requests one structure-derived state.

Attribute discovery shares the same scoped reader. A stored dataset with
zero rows in a legacy template does not establish that a series exists.
Check derived box fields against the box rows and legacy structure labels
against `structures/id`. Validate legacy units and preserve the migration
warning. Close all handles on both success and failure. Never carry a file
reader or chemical selection from one top-level call into the next.

On one modular path, explicit positions can project atom labels, isotope
mass numbers and unique parent links together with coordinates. Follow
atom to group or chain, group to molecule and molecule to entity. Only
ungrouped atoms may have a separate direct molecule assignment. Validate
the shared axis, topology layout, requested columns and traversed links.
Read each referenced value and mask row once per column and restore the
requested order and repetitions. Check only the selected values. The
[projection regressions](../tests/form/file_h5msm/test_selected_hierarchy.py)
also cover negative legacy sentinels and conflicts on the two molecule
routes.

Use the resident decoder for reverse memberships, a group-free legacy
inventory requiring component migration, or mixed state-dependent fields.
Reuse an already decoded topology when a selector has required it.
These read-only projections introduce no new chemical decision in Recorda.

The [independent checks](../tests/form/_h5msm_bonds.py) read the HDF5
datasets for 2NZT and 1BRS directly and check every neighbor row and
every internal group edge in 0.4 and 1.0. The former protein system
has 125 isolated atoms out of 13,546. The latter has 513 out of 5,151.
These counts describe stored connectivity.

Use `read_rows` on legacy HDF5 columns. h5py requires increasing
positions. Read unique positions once and restore caller order, including
repetitions. This applies to atom and parent labels, isotope mass numbers,
membership and bond endpoints. The stable native isotope column keeps
its nullable integer dtype. Query results contain Python integers or
`None` and retain a slot for each unknown mass number.

### OpenMM snapshots and runtime ownership

A Simulation or Context supplies native Structures from one call to
`getState(getPositions=True, getVelocities=True)`. The arrays own their data.
A previously captured State supplies its time and box and only the vectors
present in `getDataTypes()`. Inspect these flags before asking OpenMM for
NumPy buffers. Positions, velocities or forces can establish particle count.
Force values have no Structures field. XYZ requires positions.

Structures and XYZ keep the requested particle order and repetitions.
Structure zero can be repeated or omitted. A Simulation converted to MolSys
keeps each atom once in topology order and uses those indices for both
vectors. A topology-only projection uses the declared inventory and leaves
the Context alone. Modeller, PDBFixer and PDB receive a single pose with the
current Context box on the selected topology. Check particle counts before
pairing topology and coordinates. Only the explicit PDB writer serializes
the pose at PDB precision.

Simulation to Context and Context to System expose borrowed objects.
They reject atom subsets. The three same-form conversions return the
original object only with both axes unrestricted and `copy_if_all=False`.
Independent copies remain tracked by
[Forgejo #71](https://git.uibcdf.org/MolI/molsysmt/issues/71).
The [runtime controls](../tests/form/openmm_Simulation/test_runtime_exports.py)
exercise the direct adapters and public dispatch.

## Validation obligations

For every supported conversion edge, tests should cover:

- direct execution through `msm.convert`;
- representative selection and structure slicing;
- ID, shape, dtype, and unit invariants;
- lossless round-trip parity where the formats can represent equivalent data;
- explicit expectations for intentionally lossy formats;
- missing optional dependency behavior;
- lazy-import behavior for soft dependencies.

The adapter linter checks structural conformance. It is not evidence of semantic
parity or scientific correctness.

## Native AutoDock4 PDBQT subset

The experimental `file:pdbqt` and explicit `string:pdbqt_text` forms support a
rigid receptor and a single balanced ligand torsion tree. Prefix strings with
`pdbqt_text:`. No third-party parser or preparation package is required.
The adapters retain every source hydrogen, explicit mechanical labels/charges,
stable atom names/IDs and supported hierarchy/structural fields. Length and
area boundaries explicitly use angstrom and angstrom squared through PyUnitWizard.
AutoDock labels decode to chemical element `atom_type`; they remain separate
`atom_ff_type` data. Formal charges and aromaticity are not inferred.

For a path, text or open handler, a system query returns one stored charge
and AutoDock label per source atom. Coordinates and B factors follow the
requested structure positions. The [controls](../tests/form/file_pdbqt/test_native_contract.py)
use nonconsecutive serials to distinguish file order from label order.

Only the explicit `read_hydrated_poses` file and text readers accept
generated `W` rows. Validate the original ligand grammar and unique
serials before removing any row. Check the complete physical ensemble
through the ordinary parser before serializing a nonempty, unique subset.
Preserve prepared serials, physical order, MODEL labels, HD atoms and branch
endpoints. Report W rows, positions in nm and enclosing fragments separately.
Reject nonzero or missing W charges and site identity or branch drift.
The report maps prepared rows only. There is no hydrated writer, chemical
source inference or implicit projection of site coordinates. See the
[row and pose contract](../docs/content/user/tools/form/read_pdbqt_poses.md).

Only BRANCH edges are declared covalent evidence, with unknown order.
Connectivity is always partial. Native domains have no general torsion store;
public format `get_torsion_tree` returns a detached typed/indexed dictionary
(`molsysmt.pdbqt-torsion-tree@1`), separate from native molecular data. Full
MolSys conversion requires explicit `discard_torsion_tree=True` for ROOT inputs.
Reduced domains project their own supported fields and omit format metadata.
General attribute queries use reduced-domain routes and direct mechanics getters.

Native writing requires one selected structure, supported explicit charges and
labels, by default canonical positive integer string IDs within field width, and explicit
`typing_scheme='autodock4'`. A tree writes ligand layout; None requests rigid
layout. Validate exact selected atom-ID correspondence, a rooted partition and
branch roles before writing. Complete native graphs additionally validate cuts
and fragments through the public `chemical_states.get_rigid_fragments` tool. Tree
traversal may reorder atom lines; export maps preserve source correspondence.
`output_presentation` optionally changes output serials/names, per-atom group
and chain labels, and occupancy/B factors without changing the native inventory,
chemical assignments or hierarchy. Scalar values broadcast; vectors follow the
original input atom axis before extraction. Consecutive serials follow actual
written traversal. Explicit serial presentation permits arbitrary source IDs.
B-factor overrides require squared-length quantities. Only presentation fields
are accepted; charge/type overrides and field truncation are not supported.

Caller `remarks` are printable ASCII complete REMARK lines, limited to 4096
characters each and 64 KiB total; control/newline injection and the reserved
MOLSYSMT_ namespace are rejected. Provider provenance remains intact. Final
UTF-8 bytes, after both remark sets and presentation, determine the completed
`molsysmt.atom_export@1` hash and written labels. The inverse atom map comes from
actual serialization indices, never a lookup of output serials in source IDs.
Known-source pose reading validates original-source bindings separately from
the declared written axis; renamed/renumbered poses restore source labels.
Guard: `tests/form/file_pdbqt/test_output_presentation.py`.
Serialization uses the format's fixed precision; preparation and hydrogen
merging never occur implicitly. All validation precedes destination mutation.

File/string identity bridges preserve the original payload and support strict
mode. Native conversions report known tree/remark/kind losses; native writers
report loss of full chemistry and other unsupported domains. Reports remain
conservative, not exhaustive for native output. Explicitly authorizing tree
omission does not waive strict loss checks. Rigid atom subsets are supported;
tree projection requires explicit remapping. Extended dialects, flexible
receptors and multi-model ensembles remain separate proposals. These adapters do
not implicitly assign AutoDock labels, merge hydrogen atoms or classify rotatable
bonds. Explicit general tools provide named charge/type assignment and graph-based
torsion candidates; hydrogen merging/maps remain separately tracked in #223.
MolecularMechanics stays excluded from H5MSM 0.5: its public MolSys writer rejects
nonempty mechanics before creating a file. Labels/charges are not silently omitted.

User contract: [prepared PDBQT recipe](../docs/content/user/cookbook/native_pdbqt.md).
Implementation and acceptance debt: uibcdf/molsysmt#214.

### Prepared coordinate projection

`PDBQTFileHandler.project_coordinates`, `form.file_pdbqt.project_coordinates`
and `form.string_pdbqt_text.project_coordinates` share one experimental
format-owned kernel. Require explicit length quantities, complete bijective
coordinate-input/source atom pairs and one full coordinate block for each unique
selected source structure. No positional/name guess, stale omitted-H coordinate,
complete-graph requirement or chemical reassignment is permitted. Native copy,
atom-level set and canonical writing remain a supported alternative when their
documented formatting losses are acceptable.

Projection changes only the original atom coordinate columns. It retains charge
precision, typing, record kinds, serials, grouping, occupancy/B factors and tree
meaning. All source MODEL records are validated before selection. Original model
label lexemes are retained as string IDs; numerically duplicate labels remain
invalid. Coordinate fields are 8.3 angstrom, with measured per-structure rounding
error in the same unit. Application unit policy is never replaced.

Default remark policy refuses any source REMARK; explicit discard_remarks=True
removes every remark, including stale scores and global/inter-model annotations.
MODEL wrapper whitespace is canonical; extra inter-model blank lines and terminal
END may be omitted. The JSON-compatible molsysmt.pdbqt_coordinate_projection@1
report retains exact UTF-8 input/output SHA-256 and byte counts (without form
prefix), both atom-axis directions, source/output structure correspondence and
labels, converted coordinate-input digest encoding, units/precision, metadata
disposition, producing software version and optional caller-declared state
provenance. Neither hashes nor declarations authenticate molecular identity.

Indexed file output streams one model through PDBQTDocument.write_chunks and
commits only after successful generation and source revalidation. Source aliases
are refused for resident/indexed handlers and their copies. Coordinate input,
model buffers, reference/index data, report maps and full text output have
separate costs; configured estimates are buffer safeguards, not total RSS bounds.
No optional engine, new graph store, scoring workflow or compiled backend is
needed. Source grammar/field references remain those of the existing PDBQT
parser; no third-party algorithm is executed by this format edit.

User contract: [projection tutorial](../docs/content/user/tools/form/project_pdbqt_coordinates.md).
Guard: `tests/form/file_pdbqt/test_coordinate_projection.py`.

Mixed public queries preserve requested mechanical fields alongside topology
and structures. Reduced-domain pipes cover their own fields; the dispatcher
queries other requested domains on the original source, retaining the same
selected source atom-index order. It does not silently omit those result keys
or force charge/type data into Topology. Guard:
`tests/basic/get/test_mixed_mechanical_pipes.py`; resolved defect:
uibcdf/molsysmt#301.

## GRO bridge ownership and selected axes

When reconstructing missing molecule indices from the native inventory,
each group typed as a lipid and named POPC, DOPC, DSPC or DMPC forms a
boundary on both sides. Other lipid groups may represent fragments.
Keep explicit owners when completing a partial assignment. The first
native GRO entry supplies group and chain context even when
`get_missing_bonds=False`. Bond inference is a separate, partial estimate.
Use an explicit topology when available. See the [POPC comparison](pending_proposals/gro_lipid_molecule_membership.md).

For `file:gro` and `molsysmt.GROFileHandler`, public `msm.get` and
`msm.Iterator` can read owner indices by group. Both iterator axes use
a resident first-entry snapshot per cursor, including repeated positions.
Simple indexed inventory and coordinate requests can skip bond inference.
Selection expressions and whole structure objects can require conversion.
Use an independent MolSys for editing. Both GRO forms reject `msm.set`.
The [access controls](../tests/form/file_gro/test_lipid_membership.py)
also cover absent time, step and velocities and caller-owned buffers.

The native GRO handler loads the first coordinate entry into a resident buffer.
Its whole-handler copy isolates mutable parsed arrays and stream ownership;
subsets or output-file serialization remain explicitly unsupported. Native
file-to-OpenMM bridges reuse native first-entry connectivity and extraction,
keeping labels, coordinates and box correspondence together. These bounds
are distinct from provider readers that expose concatenated structures.

On the OpenMM GRO and CHARMM CRD readers, use group positions to obtain
the source atom lists or counts. GRO uses consecutive residue number
and name pairs. CRD uses segment and residue number pairs. Repeated
positions repeat rows. Selecting atoms counts distinct group positions,
including groups that share a label. Both readers expose a read-only
snapshot of the requested inventory fields. See the
[CRD membership controls](../tests/form/file_crd/test_card_access.py).

The OpenMM GRO coordinate cursor reads the requested positions and
boxes in the same structure order. It can traverse multiple entries
already held by the provider. It supplies source positions through
`structure_index`. Time and source structure IDs remain unavailable.
An empty structure selection retains both trailing dimensions in
coordinate and box queries. The
[GRO controls](../tests/form/file_gro/test_provider_selection_contract.py)
compare literal positions and triclinic boxes under two unit policies.

OpenMM GRO-to-MolSys conversion assembles topology and geometry before one
native atom extraction, so selected coordinates follow native sorted source
atom order. Structure ordering/repetitions retain matching periodic boxes.

For MDTraj to OpenMM, use the provider topology directly to retain
categorical bond types independently of integer orders. A bare MDTraj
topology needs companion coordinates for Modeller. Resolve the atom
selection on the MDTraj inventory and gather the coordinates once in
the OpenMM builder. A trajectory supplies only the first selected pose
and its box to Modeller. An empty structure selection cannot supply a
pose. OpenMM Topology omits geometry and time. Both targets omit
nonblank segment IDs. Count repeated structure positions separately.

For MDTraj inventories, inspect segment IDs on groups containing a retained
atom. Blank labels carry no segment identity. Native Topology omits the
selected graph and formal charges, including explicit zero charges. Native
MolSys retains the integer order separately from the provider label. A
Single, Double or Triple label requires a matching order for reconstruction.
The aromatic flag and the explicit amide convention preserve Aromatic and
Amide without an integer order. Report a loss when the label cannot be
recovered. Do not fill an absent order from the label. Apply the same check
before writing H5MSM through MolSys and use the companion inventory if one
accompanies a GRO reader.

MDTraj PDB, GRO and HDF5 projections report the loss of a supplied
inventory when targeting Structures. A selected bond contributes a loss
only when both endpoints are retained. Topology targets report the
structural fields available on the requested rows. Strict conversion
rejects these losses. The report covers the named scopes and remains
non-exhaustive.

An open MDTraj GRO reader can export an independent `mdtraj.Topology`.
The selected inventory retains each atom once in source order. The
provider graph retains edges with both endpoints selected. The caller's
reader stays at its original position. For coordinates including repeated
atoms use the separate Structures conversion.

A GRO reader converted to MolSys uses the same unique source order for
inventory and coordinates. Its provider graph has partial coverage and
unknown bond evidence. For an explicit MDTraj topology supplied with
the reader in either order, check the entire atom axis before selection.
The companion supplies the inventory and graph. The reader supplies
the selected structures.

MDTraj GRO attribute queries leave the caller's stream untouched. A time
series requires a time in every title. Repeated atom positions gather
from one read of the distinct positions. Conversion to Structures gathers
coordinates, time and boxes together. Independent
read cursors share provider topology read-only; public copy owns a distinct
mutable topology and starts at the beginning of the same backing file. Copy
does not duplicate disk bytes or clone the original cursor. Reader cleanup
covers success, exceptions and interruption. Existing atom-count metadata is
read without trajectory allocation. Reaching the declared form is not a claim
that every attribute survives a conversion. Implementation/guards are owned by
uibcdf/molsysmt#476, uibcdf/molsysmt#477 and the execution scope in
[conversion execution](conversion_execution.md).

## Coordinate streams and the two-particle trajectory

Use `msm.systems["two LJ particles"]["traj_two_lj_particles.h5msm"]`.
The [H5MSM demo](h5msm_format.md) holds the original 20,000 structures
without topology, state or ID synthesis. The registry has retired
`file:trjpk` and its three directions. Keep existing legacy inputs intact.
Only the [pinned demo](../tests/form/file_h5msm/test_lj_trajectory.py)
was migrated. Never pass an arbitrary pickle to a conversion reader.

For MolSys or H5MSM to StructuresDict, follow the native Structures
projection. `strict=True` can reject the discarded topology on a full
molecular system. A single `(1, 3, 3)` periodic cell in a structural
dictionary can serve the whole structure axis. Selected reads and
edits resolve it against the other series. The
[shared cell checks](../tests/form/molsysmt_StructuresDict/test_shared_box.py)
also protect strict length agreement for other fields.

The [coordinate tests](../tests/form/test_coordinate_access.py) exercise five
queries per form for `XYZ`, `file:xyz` and `file:xyznpy`. The files are
read-only for `set`. Write a selected trajectory to a distinct path.
The text stream starts with two counts, structures then atoms, followed
by rows of Cartesian triples in nm. The binary stream stores the shape
and the numerical array as two NumPy records. A cursor retains a text
offset index or the binary payload description and releases the open
file between reads. Positional atom iteration supplies indices without
claiming names, groups or bonds.

Keep repetitions and request order in coordinate getters, attribute
chunks and same-format file subsets. The text-to-XYZ conversion and
the XYZ conversions to native Structures, MolSys or binary files sort
atom positions by source index. Binary reads to XYZ retain request order.
Each file-to-native bridge selects once on its first leg. Inspect
`coordinate_document` in the recorded conversion for the method and
effective ordering when supplied. [The route tests](../tests/conversion_truth/test_declared_coordinate_edges.py)
use independent text, NumPy and quantity inputs.

## Resident graphics forms

The [graphics tests](../tests/form/molsysmt_ViewerJSON/test_graphics_routes.py)
exercise the following boundaries independently.

* **Conversion.** MolSys with topology, Topology and a loaded
  `molsysviewer.View` use native inventory order for atom subsets.
  Standalone Structures retains requested atom order and labels atoms
  with source positions as strings. A `molsysmt.ViewerJSON` subset
  preserves requested atom order, rejects duplicate atom positions and
  remaps both endpoints of every surviving bond. Preserve structure
  order and repetitions. A ViewerJSON projection carries one chemical
  state. Check the [scoped report](recorda_provenance.md#graphics-conversions-and-ccd-disagreements)
  for omitted observations and state coverage.
* **Reading.** Check grouped atom labels and memberships against the
  source as well as coordinates, time and box. An absent time or box
  yields `None`. A stored zero time is meaningful. Native recovery rejects
  inconsistent atom columns, malformed coordinate rows and a time or
  box series covering only some selected structures. A request for
  zero rows of a populated field retains its trailing dimensions.
  A ViewerJSON system query for `partial_charge` returns a detached list
  in atom order, preserving zeros and missing entries.
* **Editing.** On standalone ViewerJSON, `msm.set` validates all requested
  changes to atom IDs, names, coordinates, time and box before committing
  any. Require distinct destinations. Create or clear optional series
  over the entire structure axis. A live view refuses `msm.set`. Use
  `msm.convert(view)` to obtain a detached, editable MolSys. Same-form
  conversion with both axes set to `"all"` returns the original view.
  A subset creates a new molecular view without copying the presentation.
* **Iteration.** Each cursor uses one resident MolSys snapshot. Inventory
  chunks follow requested positions. Structure chunks preserve repeated
  indices and the short final block. Later edits leave the snapshot
  unchanged. Budget for a resident system even with a small chunk size.

## XYZ coordinate edits

Both `molsysmt.MolSys` and `molsysmt.Structures` supply independent XYZ
coordinates in nm. Preserve the requested order, repetitions and empty
axes. An empty selection over stored coordinates is valid. Missing
coordinates or `structure_indices=None` give a `missing_input` issue and
raise `NotCompatibleConversionError` on conversion. A selected alternate
site loses its additional observations. Report `alternate_location` only
when the chosen atoms and structures intersect such a site. The
[native projection checks](../tests/form/molsysmt_Structures/test_xyz_export.py)
include strict refusal and edits in a different unit.

An XYZ quantity retains the selected atoms and structures as coordinates.
For a native MolSys source, the scoped report identifies populated selected
atom IDs, names and types, and supplied sampling metadata (step IDs, times,
boxes and named structure columns). These losses trigger strict refusal.
Other native domains retain their existing preflight coverage. Inspect
`report.is_exhaustive` when determining which properties have been audited.

XYZ coordinate queries require `element='atom'`. `basic.get` defaults to
`element='system'`; XYZ has no system-coordinate getter and that request raises
`NotWithThisFormError`. This is an explicit supported-level boundary, not a
missing unit or an instruction to reshape values downstream. The direct public
route `msm.set(molsys, structure_indices=0, coordinates=quantity)` needs no
intermediate getter. The caller declares matching atom positions and chooses
the destination structures; neither route infers molecular correspondence.
See the [coordinate-delivery recipe](../docs/content/user/cookbook/delivering_coordinates.md)
and its public regression controls in
`tests/form/XYZ/test_public_coordinate_delivery.py`.

XYZ accepts length quantities of shape `(3,)`, `(n_atoms, 3)` and
`(n_structures, n_atoms, 3)`. Queries normalize the coordinate axis to rank three;
coordinate assignment and independent rigid transforms preserve the source's
original storage rank, unit and quantity library. A different application unit
policy does not reinterpret the destination's magnitude.

Rotation and translation compute on owned selected-coordinate values. Independent
results promote integer XYZ storage to float64 so fractional results survive;
existing floating storage retains its dtype. In-place floating or narrowing
updates to integer XYZ reject before publication. Construct floating coordinate
storage or request an independent transform. Ordinary `basic.copy()` retains the
original dtype and does not perform this geometric promotion. These guarantees
also cover complementary native-inventory/XYZ compositions. Floating computation
retains the limitations of its representable numerical precision.


## Two-domain native inventory and coordinate assembly

Public `convert([topology, structures])` admits explicit boolean `copy_if_all`
in either item order. The default/True path returns independent domains; Topology
always detaches. False can adopt unowned Structures for the all-axis request,
while the native Structures setter still detaches a domain with a live owner.
Selections return an independent subset. Inventory extraction sorts source atom
positions, so this shortcut canonicalizes the same atom population before both
native extractors. Structure order and repetitions remain separate and unchanged.
The pair declares index correspondence, not authenticated origin or chemistry;
missing ChemicalStates stays absent. Full-axis conflicts and malformed copy
options retain the existing public rejection. No whole-system intermediate
snapshot or new reconstruction algorithm is required.

## Geometry-only merge

`basic.merge` with `to_form='molsysmt.Structures'` combines geometry from
inputs that provide coordinates, including mixtures of chemistry-bearing
systems and coordinate-only nodes. Resolve the source atom indices first and
convert the full atom axes to `Structures` before applying an ordered atom
selection. A converter can canonicalize a requested atom subset, as the XYZ
adapter does. The native `Structures` merge then retains input order and the
selected atom order within each input block. Converting the result to `MolSys`
preserves geometry with both topology and chemistry absent.

A native `MolSys` merge of sources that all omit `ChemicalStates` now leaves
that domain absent. Topology is merged when every input provides it. An assembly
of structures-only systems keeps topology absent. Mixed topology availability
requires an explicit geometry projection. A represented chemical domain still
requires one state per source with full topology availability. A present
zero-state collection and a multistate collection require an alignment policy.

The [source guard](../tests/basic/merge/test_merge_extended.py) checks reordered
atom and structure axes, absence and alignment, and a H5MSM 1.0 round trip of
162 lysozyme Cα nodes plus two points. The
[User Guide example](../docs/content/user/tools/basic/merge.ipynb) gives the
source-index mapping recipe. [Forgejo #677](https://git.uibcdf.org/MolI/molsysmt/issues/677).

## Trusted native object checkpoints

Native `MolSys` objects support Python's ordinary `pickle.dump`/`pickle.load`
object protocol. This is not a registered MolSysMT file form, a new API, or a
versioned molecular interchange schema. It is a bounded trusted checkpoint
route in a compatible Python/package/backend environment; keep exact source,
build and dependency identities. Only trusted files may be unpickled. Python
object serialization does not establish molecular-source authentication.

`tests/native/test_prepared_system_checkpoint.py` guards the prepared single-state
native scope: full, selected and nonpolar-H-merged methanol, multiple structures,
typed chemical history, explicit structure associations, mechanical parameters,
named charge/type provenance and sparse analyses. Fresh readers use another unit
policy, block RDKit/OpenMM/Ackredit, forbid assignment recalculation and reproduce
public one-structure-at-a-time PDBQT exports. Coordinate edits still invalidate
the restored analysis; stale charge/type/chemistry/association bindings remain
refused. These are data-fidelity controls, not validation of chemical models.

The checkpoint uses the existing native restoration/ownership hooks. It does
not reconstruct named assignments from a parameter projection or diagnostic
snapshot. Restoring a valid report does not rerun or recredit its calculation.
Stored model requests remain requests rather than certified parameterization.
Custom extension/engine objects and cross-release/platform compatibility are
not qualified by this scope. Serialization is whole-object/resident and does
not use the chunk executor or configure.max_ram_usage preflight.

H5MSM 0.5 and MolSysDict 0.2 refuse stored mechanics, including reports
without parameter values, present-empty tables/reports and unknown extensions.
One native presence helper inspects stored references without copying or scanning
per-atom values. The parameter projection cannot prove absence. The flat
MolecularMechanicsDict omits complete named reports. Native pickle does not
replace a client's explicitly required H5MSM round trip or accept its entire
workflow. Public H5MSM writers now default to 1.0 and preserve the supported
experimental mechanical domain. Versions 0.5 and experimental 0.6 remain
explicitly selectable through `format_version`; the parameter-only dictionary
contract is unchanged. Stable-format freeze and installed-candidate receiving
remain under uibcdf/molsysmt#256 and #334. See the
[checkpoint guide](../docs/content/user/foundations/native_world/classes/molsysmt_MolSysDict.md#native-checkpoints).

## Mechanical parameters and complementary forms

`n_parameter_sets` counts the saved sets on native objects, typed dictionaries and modular
H5MSM with a mechanical layer. A plain MolecularMechanicsDict contains
working values only. Conversion reports identify omitted parameter sets
and strict projection refuses them. A complete atom permutation transports
verified sets and composes maps. A proper subset or a merge changes the
inventory and drops these sets with a warning. A stale set cannot be
certified through a permutation. See the [mechanical layer](h5msm_format.md#saved-parameter-sets).

The constructor, column properties and validated mechanical updates use
the existing atom count, including an axis defined solely by particles or
saved sets. Charge quantities are converted to elementary charge before
pandas storage. Bare numbers use that unit. Series order is positional.
An invalid column replacement preserves its previous assignment evidence.
The public `set` call still applies multiple fields sequentially. Use
`set_parameters` for a jointly validated working update.

Audit the actual selected inventory before writing. A proper subset can
lose `particle_parameters`, `parameter_sets` or both even when converting
MolSys to MolSys or to H5MSM 1.0. Strict mode rejects these losses before
creating or replacing the target. The default conversion warns and
discards the incompatible fields. A complete selection on a parent with
topology retains inventory order. A standalone positional gather follows
the requested order. MolSysDict 0.2 has no mechanical domain. Its writer
rejects stored mechanics, including a working particle table without
saved sets. Test [preflight and delivery](../tests/native/test_particle_parameters.py)
on the same inputs, including complementary native domains.

Request `format_version="1.0"` when converting native mechanics to
`molsysmt.MolecularMechanicsDict` to use the experimental wrapper. Its
`data` mapping has schema `molsysmt.molecular_mechanics_dict`, integer
version `1`, `n_atoms`, `settings`, `atoms_ff`, `partial_charge_assignment`,
`atom_type_assignment` and an ordered `parameter_sets` list. Each entry
holds a binding and a snapshot without nested sets. The count is absent
(`None`) only when neither atom rows nor saved sets define the axis.
Physical settings retain quantities. Atom columns declare units, dtype,
values and null codes. Keep the wrapper around the data for form discovery.
Conversion to the native domain checks the entire payload. Reading working
settings does not traverse saved snapshots. Raw changes to `data` bypass
the checks applied by `set`. Use the parent to establish compatibility
with its current chemistry.

Use the [shared mechanics payload](../molsysmt/_private/mechanics_payload.py)
for working and saved reports. The [metadata encoder](../molsysmt/_private/declarative_metadata.py)
checks declarative values without an HDF5 dependency. It prepares a
JSON manifest and separate arrays. The [H5MSM layer](../molsysmt/_private/h5msm_storage/metadata.py)
owns dataset creation, reading and storage checks. Keep the
[paired acceptance tests](../tests/form/molsysmt_MolecularMechanicsDict/test_versioned.py)
for typed dictionaries and files aligned.

Identity conversion preserves the representation by default. The explicit
version upgrades compatible flat values. Restoring the native domain before
requesting a flat projection makes the associated losses visible. Standalone
positional gathers drop saved sets on a changed atom axis. Use
`permute_atoms` on the parent for a complete remapping. The
[controls](../tests/form/molsysmt_MolecularMechanicsDict/test_versioned.py)
check both directions, including stale evidence and malformed inputs.

Check all supplied atom counts before subsetting. Standalone parameter
vectors use positional gathers in caller order, including repeats.
The [system assessment](../molsysmt/_private/molecular_system_validation.py)
counts native mechanics rows, flat vectors and typed dictionary headers.
A settings-only input contributes no axis. A particle table contributes
the length of its atom map. The first write on a separate mechanical
provider can use the shared atom count. A subset initializes the remaining
positions as missing. No identifier matching is inferred. Attach data
on the known original axis before permuting the combined system.

For a composite with a chemical formal-charge provider, discovery,
lookup and editing exclude mechanical formal-charge annotations. Query
or edit a standalone annotation directly. The OpenMM constructor still
rejects an unsupported mechanical override. See the
[read and write controls](../tests/basic/test_mechanics_read_write.py).

Selections through a MolSys use its inventory order and the parent's
assignment projection. Require the parent to project named evidence.
Converting to a flat MolecularMechanicsDict drops assignment reports. List those
omissions with `return_report=True` and reject them with `strict=True`.

When attaching settings to a MolSys, the last populated field wins.
Carry the evidence with its column. With one eligible OpenMM constructor,
apply supported settings during construction. Explicit options take
precedence, including an explicit `None`. Reject unsupported fields
and ambiguous inputs. The [interoperation plan](development_plan_0_24_0.md#native-mechanics-interoperation)
defines what remains to be verified for full parameter interchange.

### Mechanical particle tables

`particle_parameters` is an optional whole-system value on MolecularMechanics,
MolSys and the typed MolecularMechanicsDict. Its four quantity vectors share
a nonempty particle axis. Store finite float64 mass (Da), charge (elementary
charge), Lennard-Jones sigma (nm) and epsilon (kJ/mol). Mass, sigma and
epsilon must be nonnegative. Require a nonempty, one-dimensional integer
`atom_to_particle` map covering each atom once with distinct particle
indices. The inverse is derived with `-1` for extra particles. Check any
supplied inverse. Derive `n_particles` from the working table. Absence
returns None even if saved sets include particles.

Admit `combining_rule` and `exceptions` together as the optional pair
extension. Require `lorentz-berthelot` (arithmetic sigma) or `geometric`
(geometric sigma). Both multiply charges and mix epsilon geometrically.
The complete exception table uses zero-based int64 `particle_pairs` of
shape `(n_exceptions, 2)`. Endpoints must differ and be in range. Reject
repeated unordered pairs. Retain input orientation and row order. Require
finite float64 quantity vectors for `charge_product` (squared elementary
charge), `sigma` (nm) and `epsilon` (kJ/mol). The latter two must be
nonnegative. Each exception replaces the three values. Accept `{}` as
explicitly empty and normalize it to a zero-row table.

`get_non_bonded_pair_parameters` inspects working values and explicit
retrieved snapshots. It never infers missing exceptions from bonds.
`molsysmt.native_non_bonded_pair_parameters@1` retains ordered requests
on one axis with both sets of indices. Keep all excluded and modified
particle pairs, project only fully mapped pairs onto atoms and count
the rest. An explicit exception is excluded exactly when its charge
product and epsilon are both zero. A zero ordinary pair stays normal.
Missing data yield `unevaluated` and null inventories. Keep the mapped
OpenMM report compatible for prepared-atom requests.

For [partition energies](../molsysmt/molecular_mechanics/get_non_bonded_partition_energies.py),
`molsysmt.native_non_bonded_partition_energies@1` uses `axis="atom_index"`
and `pair_axis="particle_index"`. Keep the requested sets and `n_atom_pairs`
separate from `particle_selection`, `particle_selection_2` and their
coverage. Orient `excluded_particle_pairs` and `exception_particle_pairs`
from row to column. Every pair in the expanded product counts once.
Modified exceptions contribute to the evaluated count. An unsupported
or singular calculation leaves the full product unassessed.

Require an explicit nonperiodic method without cutoff. Require
`virtual_sites` even when empty and a position source for every particle.
[Place sites](../molsysmt/molecular_mechanics/_particle_positions.py)
in dependency order on a private pose, including sites mapped to atoms.
Use the ordered cross product for out-of-plane displacement. For local
coordinates require a transverse direction only for a transverse offset.
Reject a normal with length at most eight float64 machine epsilons
after normalizing both arms. Fractional symmetry needs a box and stays
unevaluated here. Preserve the prepared OpenMM force and cutoff checks
independently. Neither route assigns reciprocal-space energy to pairs.

Treat a replacement as one validated edit. Reject partial edits. Copies
and saved sets detach vectors, maps, exceptions and bonded terms. Complete atom
permutations compose the forward map while preserving particle order
and every exception endpoint and bonded tuple.
Subset, merge and atom addition invalidate this whole-inventory field.
Reject two competing working particle tables during composition. The
flat dictionary omits the field and strict conversion rejects this loss.
Reject unsupported particle data in the ParmEd structural exporter and
OpenMM settings constructor. The [receiving controls](../tests/native/test_particle_parameters.py)
include an isolated energy and force comparison with OpenMM Reference.

### Matching a nonperiodic AmberParm

The experimental [public operation](../molsysmt/third_party/parmed/get_particle_parameters.py)
requires a native MolSys. Resolve one state before reading the supplied
parameters. A tagged ASCII prmtop uses a single snapshot and ParmEd's
AMBER parser. A live AmberParm supplies its effective values even when
they differ from the file. Preserve stored atom identities, term membership,
coefficient references, exclusions and multiplicities on this route.
Require explicit 1–4 scaling columns for active pairs and reject unknown
flags. Keep implicit-solvent data and execution choices outside the table.

Before reducing the packed AMBER type matrix to ordinary particle
parameters, [check both coefficients](../molsysmt/form/file_prmtop/_lj.py)
against Lorentz–Berthelot mixing, including unused types and exact
zeros. Check live atom edits separately. A provider's NBFIX flag alone
cannot establish agreement at the file's writing precision. For the
mapped dry OpenMM OBC2/ACE import, check the compiled standard parameters
or verify the explicit tables and type assignments directly. Only the
latter route can preserve pair-specific changes beyond writing precision.
See [precision and limitations](development_plan_0_24_0.md#checking-amber-pair-precision).

The [reader](../molsysmt/form/parmed_Structure/_amber_parameters.py)
uses ParmEd particle order for all numerical columns and interaction
indices. Preserve group order and require exact
group labels, unique atom names within each group, equivalent elements
and the same bond endpoints in the selected state. Check formal charges
where both sources supply them. Reject declared isotopes, dative edges,
subsets, extra particles and ambiguous matches. Leave unknown chemical
assignments unknown. A successful comparison does not verify
stereochemistry, bond order or protonation.

The optional cap rule only translates between complete ACE and NME
layouts in the [local catalogue](../molsysmt/_private/terminal_cap_templates.py).
Use methyl numbers and require matching local bonds. Preserve original
names in both inventories. Keep both maps on the returned table. For a
saved alternative, choose the same state when saving. The [mapping
controls](development_plan_0_24_0.md#mapping-amber-particles-to-a-chemical-state)
exercise the two directions. The public ParmEd Structure and prmtop
conversions retain their existing scope.

### ParmEd structural projections

Both ParmEd forms expose element symbols as `atom_type` and assigned
force-field labels as `atom_ff_type`. The [inventory and structure iterators](SCALABILITY.md#parmed-inventory-and-structure-iteration)
use the same retained graph as the native projection. Use
`element="bond", bonded_atom_pairs=True` to inspect both endpoints.
Component and entity rows follow the reconstructed hierarchy. A declared
component name or type can be absent. The GROMACS reader can recover
multiple molecule occurrences from its templates. A plain Structure
uses the available group inventory.

An atom query preserves repeated positions. A native MolSys keeps
each retained atom once in source order and gathers the requested
structures directly. A shared cell is broadcast. Distinct cells require
one row per coordinate structure. A system B-factor query returns the
atomic column on the selected structure axis. Both providers reject
edits of names, partial charges and coordinates through `set`.

The direct MDTraj and ParmEd bridges transfer selected group segment
labels between `segment_id` and `segid`. Keep these labels independent of
chain IDs. Use the stored six cell parameters on both sides, scaling
lengths between nm and angstroms and retaining angles in degrees.
Promote coordinates to float64 before scaling into ParmEd. Gather
shared and per-structure cells on the same axis as coordinates.
The report flags generated serials and chain labels and missing time.
An absent numeric order or an unsupported qualitative type on a retained
bond prevents construction. Inspect bonds only when both endpoints survive.

Ordinary `parmed.Structure` to MolSys conversion carries working partial
charges and atom force-field labels. It imports no effective particle
table. The [provider inspection](../molsysmt/form/parmed_Structure/_projection.py)
serves both [preflight](../molsysmt/_private/conversion_report.py) and
[Recorda](recorda_provenance.md). Use the selected source positions,
including when the first step of a composed export builds a MolSys.
Inspect the original assignments before any projection. Check all endpoints
of each interaction against the retained inventory. Do not infer parameter
losses from unused types, a chemical bond order or a numeric getter alone.

- ParmEd supplies a zero fallback for an absent charge, radius or well
  depth. Inspect assignments on both atoms and their types. A stored zero
  counts. A zero mass alone is ambiguous because ParmEd defaults to zero.
- Count typed bonds, angles, torsion objects, separate improper terms,
  Urey–Bradley terms and CMAPs. A torsion object can hold several Fourier
  terms. A zero amplitude does not remove its pair role.
- Keep explicit adjustments, additional exclusion partners and NBFIX
  type pairs separate. Use ParmEd's filtered exclusion partners, counting
  an unordered pair once. A selected NBFIX type pair requires two retained
  atoms. Report nondefault mixing and exclusion rules for selections of
  at least two atoms. These counts describe assignments and settings.
  They do not reconstruct the complete effective pair list.
- Direct engine topologies omit the working charges and force-field labels.
  Use the molecular mechanics scope for these losses on both the direct
  and staged route. Check [source labels and selections](../tests/form/parmed_Structure/test_projection.py)
  and [parameter counts](../tests/form/parmed_Structure/test_parameterized_structure.py).

Automatic OpenMM construction checks the source before selection,
as it does for native working columns. Reuse the provider inspection
to reject detected force-field labels, typed terms, nonbonded parameters
and pair overrides. The generic charge check already covers assigned
zero. Masses alone remain compatible with untyped structure readers.
This policy cannot distinguish an edited mass from an elemental mass.
Leave deliberate parameterization of a prepared MolSys to the explicit
builder. Keep the source and inspect both reports.

The audit is partial. It covers native structural projections, the four
direct OpenMM and MDTraj projections and identified losses in conversions
through MolSys. See the [direct file checks](#writing-parmed-files)
for the file-specific scope. Custom potentials and virtual-site geometry
need independent checks. Use the explicit mapped AMBER reader for its
supported potential.

### Writing ParmEd files

Use the [shared selection](../molsysmt/form/parmed_Structure/_file_export.py)
and a detached Structure. The three direct writers accept new text
paths and publish a complete file without replacing an existing path.
Keep distinct atom positions in source order and index bonds on that
axis. Verify the [reopened contents](../tests/form/parmed_Structure/test_file_projections.py)
and the [capped peptide](../tests/form/parmed_Structure/test_parameterized_structure.py).
File writing can require a consistent ParmEd interaction type table even
when the output omits the associated coefficients.

- PDB renumbers sites, preserves group numbers and insertion codes and
  emits reciprocal CONECT edges for the covalent graph. Link alternate
  sites through their primary serial. Write the requested structures
  in order with a single shared cell. Read formal charge from the PDB
  field using the native sign convention. PDB supplies no partial charge.
  Clear the parser fallback where the source is known. Do not reinterpret
  a zero on a user-supplied Structure.
- MOL2 writes one pose. Report additional stored poses on the default
  selection. A charge-bearing input needs one value per atom. Clear the
  parser's zero fallback for NO_CHARGES. Report the loss when an assigned
  all-zero column would produce that header. Retained labels enter
  Tripos atom-type fields. Do not infer that these labels are valid types
  in a different force field.
- PSF requires assigned charges and type labels and omits coordinates and
  bond orders. Direct output uses the supplied masses. Report zero masses
  because the OpenMM reader uses mass to infer elements. Preserve a
  supplied segment ID, then prefer the chain label to SYS. The writer
  drops insertion codes. Reject adjacent group collisions. The first
  group number can shift the numbering when it is nonpositive.
- A native Topology or OpenMM Topology alone cannot supply working
  charges or force-field labels. Keep both routes out of the direct
  registry and the automatic MolSys fallback. Preflight returns
  `rejected` with the two missing inputs. A formal charge or atom
  name cannot substitute for either assignment.
- Native MolSys output supplies the reference covalent graph and working
  atom assignments, with element reference masses. Use the same
  [selected inventory](../molsysmt/form/file_psf/_projection.py) for
  preflight and writing. Require an element for each retained atom.
  Only the PSF writer consumes the transient endpoints.
  Keep the public ParmEd export's
  numeric bond-order check intact. Retain the original PSF for custom
  masses and higher-order interaction lists. Neither PSF route stores
  complete force parameters.

ParmEd 4.3.1 can discard a cached ensemble on reading coordinates after
an atom edit. Its serialized state also omits symmetry. Keep the
[coordinate query](../molsysmt/form/parmed_Structure/get_structural_attributes.py)
isolated from the caller's storage while retaining the provider's live
pose semantics. Copy the original symmetry when detaching the structure.
A stale cache cannot establish a valid multi-structure correspondence.

### Testing a native potential in ParmEd

The experimental [ParmEd builder](../molsysmt/third_party/parmed/build_structure_from_particle_parameters.py)
accepts exactly one explicit source. Normalize a supplied table against
the native atom count and resolve the requested state, defaulting to
the reference. The association is the caller's assertion. For a saved
set use the [native resolver](../molsysmt/native/_mechanical_parameter_sets.py)
to check the entire binding and use only the matched set's particle
block and state. Reject a competing state, an absent table or a failed
binding. Never fall back to working values.

Pass the selected index to both structural validation and export. An
explicit index remains valid without a reference. Preserve the current
reference and the chemical state's declared connectivity completeness
in the source. A comparison of bond endpoints and stretches cannot
certify a complete chemical inventory.

The native atom axis defines the returned Structure. Use the forward map
for particle properties and the inverse correspondence for all terms.
The explicit block supplies the complete potential independently of
any atom force-field labels on the carrier. Preserve chemistry and
the existing restrictions on unknown orders. Do not generate a single
bond simply because a harmonic stretch exists.

An explicit pair in ParmEd is an adjustment with a charge multiplier.
Check the default graph exclusions and verify the effective charge
product. Preserve one suitable proper torsion for each active 1–4
endpoint pair when available. Keep the original prmtop if exact AMBER
type definitions, scaling divisors or carrier identities are needed.
Ordinary conversion still refuses a loaded particle table. The explicit
operation leaves out positions, cell, stereochemical descriptors,
independent atom parameters and execution settings. Keep the [transfer
controls](development_plan_0_24_0.md#exporting-a-native-potential-to-parmed)
and their numerical limits with this profile.

### Reading OpenFF Interchange collections

The experimental [reader](../molsysmt/third_party/openff/get_particle_parameters.py)
takes the current SMIRNOFF assignments from one populated Interchange
and a native MolSys with a selected chemical state. There is no registered
Interchange form. OpenFF Molecule and Topology conversions continue to
carry available atom assignments.

Require an explicit bijection from native atoms to global Interchange
atoms, including for identical order. The [collection reader](../molsysmt/third_party/openff/_interchange.py)
keeps all rows in particle order. The [correspondence check](../molsysmt/third_party/openff/_correspondence.py)
projects chemistry through the existing OpenFF Topology reader. It
compares the partition into molecules independently of their numbering.
Require matching elements, formal charges, aromaticity, explicit hydrogen
representation and atom stereo. Check complete connectivity, bond types,
integer and fractional orders, aromaticity, E/Z labels and their oriented
neighbors. Reject unsupported isotope, hydrogen and radical declarations.
A different Kekulé assignment can fail the exact bond comparison.

The caller identifies repeated molecules and equivalent atoms. Compare
available working partial charges in mapped order for the report. Different
charge models can legitimately give different values. Return a detached
table and leave saving to the caller. See the
[Recorda contract](recorda_provenance.md#reading-an-interchange-potential).

Require nonperiodic SMIRNOFF collections with the reviewed types,
expressions, mixing and exclusion scales. Reject plugins and extra
collections. Validate the valence terms and site rules independently.

- Require `Constraints`, `vdW` and `Electrostatics` with direct Coulomb
  interactions and Lorentz-Berthelot 12-6 mixing. Take the mass of each
  atom from the topology. Require preset atomic charges except on waters
  with sites. Check every particle charge in elementary charge units
  against the effective value, with relative tolerance 1e−14 and zero
  absolute tolerance. Do not substitute charges from the input molecule.
- Use the shortest bond distance. Exclude pairs one and two bonds apart.
  Apply independent electrostatic and Lennard-Jones scales at three bonds.
  Leave ordinary pairs implicit, including pairs across molecules.
- Follow the live `Constraints` assignments in collection order, including
  targets for pairs outside the bond graph. Read each scalar length in nm.
  Keep the [native pair checks](#distance-constraints-and-virtual-sites).
  Reject separate Toolkit topology flags. They can lack distances and are
  independent of the assigned SMIRNOFF collection.
- Keep all assigned harmonic terms. A bond is directly constrained when
  its pair has a target. An angle is directly constrained when all three
  pairs have targets. The [geometry helper](../molsysmt/native/_particle_geometry.py)
  counts those rows and checks strict triangle inequalities for such
  angles. This local check does not certify global embeddability or the
  independence of the constraints.
- Solutes require all four valence collections. Where supplied, verify
  bond, angle and proper quartet coverage against the full topology,
  including any waters. Run these checks before extending the graph
  for exclusions.
  Keep every assigned Fourier row in provider order within each family.
  Preserve proper and improper labels. Use positive integer periodicity
  and divide the amplitude by the positive integral `idivf`. The
  collection supplies the improper assignments. The graph alone cannot
  establish whether an extra Fourier term or improper is missing.

The [rigid water reader](../molsysmt/third_party/openff/_water_sites.py)
handles `VirtualSites`. Only a dedicated water potential can omit
the four valence collections. With sites, require each water to be a
neutral H₂O molecule with two single O–H bonds and three distances
forming a nondegenerate triangle. Reject additional constraints
linking water to another molecule. Keep solute constraints intact.

- Require one `DivalentLonePair` on the bisector (`once`) or two out of
  plane (`all_permutations`) with reversed hydrogen order. Preserve the
  global site indices after all atoms, in molecule and assignment order.
  The caller maps only atoms. Extra particles have zero mass and an inverse
  map entry of `-1`.
- Use native `local_coordinates`. In O, H1, H2 order, put the origin at
  O, direct x towards the hydrogen midpoint and form the normal with the
  O-to-H1 vector. For signed distance `d` in nm and angle `theta` in
  radians, store `(-d cos(theta), 0, d sin(theta))`. Swapping hydrogens
  reverses the normal. Preserve that order through transport.
- Require one library charge per water atom. Add each site's increments in
  orientation order. Assign their negative sum to the site. Compare
  every atomic and site charge with the effective value using the same
  tolerance as for preset charges. Check complete 12–6 coverage.
- For the `parents` policy, connect each site to its oxygen in the
  temporary exclusion graph. Every pair within a water is at most
  two edges apart, including the two sites of a TIP5P molecule.
  Keep these edges out of chemical connectivity. Do not extrapolate
  that shortcut to general molecules.

The [mixture controls](../tests/third_party/openff/test_solvated_methanol.py)
combine preset solute charges and library charges on water with sites.
Reject other charge handlers and site geometries. The table excludes
positions, box, velocities, execution controls and the original assignment
recipe. See the [water dimer](development_plan_0_24_0.md#transferring-smirnoff-water-sites)
and [solute comparison](development_plan_0_24_0.md#combining-smirnoff-solutes-and-water)
for the numerical scope.

The [receiving tests](../tests/third_party/test_openff_interchange.py)
compare the native potential with the provider's separate OpenMM export.
For the [constrained comparison](development_plan_0_24_0.md#transferring-smirnoff-distance-constraints)
use `add_constrained_forces=True`. Removing fixed terms can change absolute
energies even on the constraint surface. Constraint forces during dynamics
are outside this comparison.
Keep the [numerical scope and limits](development_plan_0_24_0.md#comparing-openff-interchange-potentials)
with that comparison.

### Transferring an OpenMM potential

The experimental [OpenMM operations](../docs/content/user/tools/third_party/openmm/index.md#transferring-a-complete-potential)
separate parameter transfer from template assignment. Read with
`third_party.openmm.get_particle_parameters` on the original prepared
MolSys and its verified XML model. Require the immediate atom map and
all nine construction checks. Return a detached unit-bearing table with
both maps. Store it only on explicit request. Use the same binding and
persistence checks as for a user-supplied table.

`third_party.openmm.build_system_from_particle_parameters` takes the
table and an explicit nonbonded method. It accepts one distinct particle
per atom and additional dependent sites. It requires direct NoCutoff
interactions, Lorentz-Berthelot mixing, complete exceptions, harmonic bonds
and angles, periodic torsions, distance constraints and virtual sites.
Each bonded row uses nonperiodic distance vectors. Missing families
cannot establish zero coverage. A verified absence in the original
System produces an empty table.

Read actual distance constraints in System order, preserving endpoint
order and converting target lengths to nm. Recreate each row with
`System.addConstraint`. Neither direction infers constraints from a policy,
deletes harmonic terms or edits chemical connectivity. Reuse the
[native geometry checks](#distance-constraints-and-virtual-sites) and
also reject mixed fixed/mobile pairs before OpenMM construction. A pair
of fixed particles contributes zero independent mobile constraints.
See the [constrained controls](development_plan_0_24_0.md#transferring-distance-constraints).

Read each [site definition](../molsysmt/third_party/openmm/_virtual_sites.py)
in particle order and group rows by kind and parent count in order of
first appearance. Recreate rules from the declared particle indices.
Preserve parent order, the signs of cross weights in inverse nm and local
positions in nm. Support weighted averages, out-of-plane terms and local
frames. Reject symmetry sites and independent particles without atoms.

The default table maps every prepared atom, including elementless sites.
For an original `reference_molecular_system`, use the upstream `atom_maps`
supplied at construction. Recompose the stages and check the ordered
correspondence against the builder's separate digest. Require a single
chemical state on each side and a retained particle for every original
atom. Use the verified immediate inverse to project prepared topology
and chemistry back into reference order. Compare the same chemical
identity used for XML construction, excluding stored parameters and
coordinates. Reject any lost bonds. Only unbonded, elementless entries
with actual supported site rules can stay outside the reference axis.
Keep all terms and charges on the particle axis. See the [six-atom
controls](development_plan_0_24_0.md#keeping-the-original-water-atoms).

Inspect every Force before declaring complete coverage. Require group
zero, one standard NonbondedForce, at most one object per supported bonded
family, no offsets, no globals and no switching. Empty CustomTorsionForce
and CMAPTorsionForce objects may carry unused definitions. Record their
counts and reject any active terms. Allow one separate XML Lennard-Jones
force only under the [coefficient checks](#tabulated-lennard-jones-interactions).
Reject all other forces. Use `remove_cm_motion=False` when constructing
the source. The native tables retain the order of terms within each
family. OpenMM carries no proper/improper labels. Keep the original model
for names, cross-family force order, execution settings and any unused box.
For measured accuracy see the [complete model control](development_plan_0_24_0.md#transferring-the-acealanme-potential).

#### Tabulated Lennard-Jones interactions

The [OpenMM reader](../molsysmt/third_party/openmm/_lj_tables.py)
accepts the XML generator's direct NoCutoff expression
`acoef(type1,type2)/r^12 - bcoef(type1,type2)/r^6`. Require zero standard
particle well depths and identical custom exclusions and standard
exception pairs. Retain the exception parameters. Reject a second
ordinary contribution, interaction groups, computed values, long-range
corrections and unsupported expressions. Require one integer type per
particle and finite symmetric discrete square tables on the same axis.
AMBER inheritance shares these table checks but its separate expression
squares the stored repulsive coefficient.

For positive diagonal coefficients recover σ⁶ = A/B and ε = B/(4σ⁶).
For two zero coefficients set ε to zero and retain the standard σ as an
inactive value. Other diagonal cases are invalid. The
[mechanics helper](../molsysmt/molecular_mechanics/_pair_parameters.py)
recomputes both tables by Lorentz-Berthelot mixing over all type pairs.
Allow 64 times float64 machine epsilon in relative error and zero absolute
error. A nonzero override on a zero pair always fails. The
[negative controls](../tests/third_party/openmm/test_tabulated_lj.py)
cover incompatible cross terms, exclusions and force settings.
Reconstruction combines the two contributions in one NonbondedForce.
Compare total potential and forces across this change. Comparing the
standard force in isolation would change the physical scope.

### Ordered mechanical terms

The working table and each saved snapshot may supply any combination
of `harmonic_bonds`, `harmonic_angles` and `periodic_torsions`. A missing
family leaves its scope unknown. `{}` declares zero rows. Every declared
family has its own ordered `particle_indices` matrix and one spatial
`pbc` flag per row. Accept a single Boolean to set the entire column.
Reject self-repetition within a tuple, negative, noninteger or missing
indices and indices outside the particle inventory. Additional particles
are valid endpoints. Keep duplicate tuples and their order. Each term
contributes separately, including repeated Fourier terms.

Use the [documented energy conventions](../docs/content/user/foundations/native_world/classes/molsysmt_MolecularMechanics.md#bonded-terms).
All quantity vectors must be finite. Require explicit angular units even
when the provider treats radians as dimensionless. Accept exact dalton
units from OpenMM and Pint despite their different native mass dimensions.
Store nonnegative equilibrium distances and harmonic constants, equilibrium
angles in [0, π], positive integer periodicities, signed amplitudes and
unwrapped phases. Keep `proper` or `improper` only with source evidence.
Use `unknown` for an unlabeled compiled torsion. Never sort an improper
or infer its role from the quartet. A harmonic improper, a Ryckaert–Bellemans
polynomial or a CMAP surface requires its own verified representation.

The [OpenMM controls](../tests/native/test_bonded_terms.py) compare
independent Reference forces and energies after interchange. The local
OpenMM reference implementation uses the harmonic half factor. ParmEd's
`Structure.omm_bond_force` and `omm_angle_force` multiply the stored
coefficient by two when targeting that convention. Its periodic torsion
builder also expands multi-term lists. Future adapters must account for
both conventions and report unsupported forms before conversion.

### Distance constraints and virtual sites

Keep the requested `constraints` and `rigid_water` settings separate from
the [effective particle geometry](../docs/content/user/foundations/native_world/classes/molsysmt_MolecularMechanics.md#particle-geometry).
Accept positive finite distances on unique unordered pairs. Check distinct
parents in their supplied order and unique massless targets. A site may
represent an atom or an extra particle. Reject cycles and constraints
on dependent sites. Require weight sums and symmetry orthogonality within
an absolute tolerance of 1e-6. Actual coordinates can still produce
degenerate local axes. Storage does not evaluate the geometry.

The [geometry tests](../tests/native/test_particle_geometry.py) rebuild the
supported examples explicitly in OpenMM Reference and compare positions
and parent forces. The tests also check particle order through permutation,
typed dictionaries and H5MSM. Keep the native table out of settings-only
engine conversions until the adapter can account for every supplied term.

When `build_parameterized_system` receives `rigid_water=True`,
[verify all three targets](../tests/third_party/openmm/test_rigid_water.py)
for each declared water group or OpenMM `HOH`. Use `HOH` for template
application on a private copy if required. Report the normalization and
retain the input labels and particle map. The default delegates with the
original names. Its effective constraints depend on the provider.

## Public modular H5MSM operations

`h5msm.write`, `write_layers` and general `convert` default to 1.0, including
supported mechanics persistence. General reads support modular roots 0.5, 0.6
and 1.0; the legacy handler retains its separate 0.3/0.4 scope.
`read_axis_sizes` reads independent metadata endpoints without payload arrays.
The [1.0 public contract](../docs/content/user/tools/form/file/h5msm_10.md)
and [format owner](h5msm_format.md) define schema, identity, presence, query and
publication limits. Explicit 0.5 excludes stored mechanics; the
[explicit experimental 0.6 contract](../docs/content/user/tools/form/file/h5msm_06.md)
retains its version-specific limits.

File extraction preserves the source version; copies preserve bytes. Public
file-to-file conversion defaults to 1.0, preserving supported independent layers,
maps and scientific producers while recording source root metadata separately.
An explicitly requested older target refuses unsupported stored mechanics.
Topology-free, interaction-free append can retain a compatible mechanics layer
and extend an explicit structure/state map after validation. Other modifications
use resident editing and new output. Known assignments retain projection rules;
unknown/incomplete charge/type reports are transportable evidence but refuse
scientific use/remapping through SMonitor rather than acquiring new bindings.

Source `69f938947` qualifies these routes with 1,843 affected cases, fourteen
fast gates and fresh HTML. Three public fresh-reader preparations preserve
original producers, a different unit policy, selected PDBQT bytes and actual edit
invalidation without preparation engines. Scientific file projections dispatch
by root and retain explicitly requested mechanical context. These are bounded
source/contract/parity checks, not installed-client acceptance or a stable 1.0
schema declaration. See
[receiving](../devtools/data/public_mechanics_receiving_256_20261108.json).


## Nullable stable membership edits

Direct native atom group/chain, group molecule and molecule entity assignments
retain nullable Int64 storage after whole-column and selected edits. None entries
in aligned vectors denote unknown parents. A staged column prevents invalid
value types/lengths from partially publishing that edit. Public MolSys routes
reuse the Topology owner; neither creates a chemical assignment or coordinate
series. Full parent projections preserve the same stored nullable dtype and
explicit missing values in their supported paths. Unsupported chain-to-molecule
public assignment remains refused by its existing value boundary.

Known full chain assignments retain the existing reconstruction policy when
memberships are inferred. A selected write requires every known chain index
to name a declared row. Unknown entries preserve the declared rows. A
conflict with a declared chain/group relation fails before changing atom
membership. Group projections diagnose dangling chain rows already present
in the input. Disconnected groups may share a chain, a group may span
multiple chains, and a stored covalent bond may cross chains.
[Setter tests](../tests/form/molsysmt_Topology/test_nullable_membership_assignment.py)
and [peptide search and storage controls](../tests/build/test_get_peptide_bond_candidates.py).


## Graph copies and selected PDBFixer reconstruction

Atom positions in `networkx.Graph` follow node iteration order. Node
keys, labels and positional indices have distinct roles. Neighbor
lists and bond pairs use positions. Setting atom names and IDs leaves
keys and connectivity intact. Atom and bond cursors retain the selected
node and edge rows at construction. A bond row can carry its two atom
positions. On the atom axis, `n_atoms` counts selected positions including
repetitions. Each `n_bonds` value counts the incident edge indices of one
atom, with one entry per loop or parallel edge. A whole-graph
`formal_charge` query returns charges in node order. A field assigned
elsewhere in the graph retains nullable rows even if every selected
value is missing. A graph with no such assignments returns `None`.
There is no structure axis. For a subset, select the source inventory
before conversion to NetworkX. The OpenMM topology route uses its
explicit bonds. [Graph tests](../tests/form/networkx_Graph/test_resident_access.py)
cover four incoming directions and nonconsecutive, mixed node keys.

For `rdkit.Mol`, check per-instance availability before interpreting
optional labels, charges, order or stereo assignments. A conformer ID
may repeat. Select by position and retain IDs as labels. Inventory
iteration snapshots the requested atom fields. Structure blocks follow
the requested positions and retain an independent last partial block.
Coordinate and atom label edits validate destinations and values before
writing. Keep unsupported chemistry edits in their owning tools.
[Conformer tests](../tests/form/rdkit_Mol/test_resident_access.py) include
nonfinite input, duplicate destinations and a reopened Recorda operation.

For a complete NetworkX molecular graph, unrestricted extraction copies graph
structure/attribute dictionaries or explicitly reuses the source. Node keys are
not element IDs. Selected atom/structure axes refuse with a catalogued error;
there is no implicit molecular remapping of an arbitrary graph. Nested custom
values retain the provider's shallow-copy semantics.

Conversions from OpenMM Topology and Modeller to PDBFixer copy the selected
OpenMM inventory, declared bonds, periodic box and one pose in memory. Atom
IDs, formal charges, insertion codes, bond types and orders retain their
source values. Both routes retain each selected atom once in source order.
A standalone topology requires positions for the full source or for the
retained atoms in that order. Supplying multiple coordinate structures
selects the first and emits `MSM-WARN-STRUCT-002`. A companion coordinate
object supplies the requested structure on the same atom axis. When the
composition resolves a box from the companion, attach its first selected
cell to the independent OpenMM topology. The original topology retains
its box. Recorda captures the companion form and selected structure index
as `companion_box` on the conversion leg. A Modeller
already holds one pose. Each result starts with PDBFixer's standard repair
templates and empty deposited sequence and modification records.
[OpenMM import controls](../tests/form/openmm_Topology/test_pdbfixer_conversion.py)

A same-form PDBFixer copy retains the single pose, OpenMM atom IDs, residue
insertion codes, bond types and orders, and coordinate precision. An
unrestricted copy retains the deposited declarations and repair decisions
on the copied topology. A proper atom subset discards those declarations
and decisions and keeps independent templates. Both use the source OpenMM
platform handle. The separate OpenMM Topology export copies the retained
inventory, declared bonds and box in source atom order.

PDB file export writes selected atom records in source order, assigns new file
serials and uses the emitted serials for CONECT, including across TER records.
The file carries the periodic cell when supplied. Repeated zeros on the
single-pose axis write separate PDB models. A destination is replaced only
after the complete file is written. PDB fixed fields set the precision of
coordinates and cells. CONECT records identify bond endpoints only.
[PDB and inventory controls](../tests/form/pdbfixer_PDBFixer/test_pdb_and_inventory_exports.py)

For native PDBFixer exports, `MolSys` and `Topology` require unique atoms in
the selection and keep them in source order. `MolSys` remaps the source bonds
and aligns coordinates with the resulting inventory. Standalone `Structures`
gathers atom rows in request order, including duplicates. Its coordinates
and any box share the selected structure axis, including repeated or zero
structures. An explicitly empty coordinate series retains its atom dimension.
[Native conversion controls](../tests/form/pdbfixer_PDBFixer/test_native_conversion_axes.py)

For PDBFixer export to MDTraj, both targets gather unique atoms in source order
and remap the bonds between them. `mdtraj.Trajectory` gathers positions on that
same atom axis, stores float32 coordinates in nm and carries a periodic source
cell. Selecting `[0, 0]` repeats the pose, cell and the single source index's
implicit MDTraj time of 0 ps. An empty structure list retains zero rows of a
periodic cell series. With `None`, only the topology is requested and the
trajectory has zero structures and no cell. The shared OpenMM export
restores atom serials and residue numbers from their source IDs after
MDTraj import. The insertion code is lost.
[MDTraj conversion controls](../tests/form/pdbfixer_PDBFixer/test_mdtraj_conversion.py)

Guards: `tests/form/networkx_Graph/test_unrestricted_extraction.py` and
`tests/form/pdbfixer_PDBFixer/test_selected_extraction.py`. The historical
source and HTML checks are recorded in the
[remaining-form receipt](../devtools/data/remaining_form_reference_receiving_727_20261113.json).
