(user-tools-form-h5msm-05)=
# H5MSM 0.5

*Storing modular molecular systems in a versioned HDF5 file.*

H5MSM 0.5 stores `Topology`, `ChemicalStates`, `Structures`, and named
`Interactions` analyses in independent, optional layers. An absent layer stays
absent when the file is read. Associations record when two layers share atom or
structure indices; equal axis lengths alone do not imply that they correspond.

`msm.convert(..., to_form="file:h5msm", format_version="0.5")` writes 0.5,
including selected atoms and structures. Ordinary writing uses
{ref}`H5MSM 1.0 <user-tools-form-h5msm-10>`. It accepts complete or partial native `MolSys`,
`Structures`, and `ChemicalStates` objects. Attached named `Interactions`
analyses are stored with a `MolSys`. `msm.convert` and `msm.h5msm.read` read 0.5;
`msm.h5msm.read` also accepts 0.3 and 0.4 and warns with a migration
instruction. The older file-form adapters remain available for legacy 0.3/0.4
operations. Public `get`, `select` and `has_attribute` query 0.5 paths directly;
they do not first load the complete coordinate series. Use
`msm.h5msm.read_layers` when you want resident native domains.
`molsysmt.H5MSMFileHandler` supports only 0.3 and 0.4: requesting that target
for a 0.5 file raises `FormatError` before loading its domains. The direct
constructor rejects it too. A resident load or selected-layer read is the
supported alternative, not a 0.5 file-backed handler. See
{ref}`user-foundations-native-world-file-handlers-molsysmt-h5msmfilehandler`.
Native `MolSys` round trips also support structures and attached interactions
without topology or chemical states, provided their atom and structure axes
are explicitly linked in the file.

Experimental 0.6 adds stored mechanics only when explicitly requested with
`format_version="0.6"`; see {ref}`user-tools-form-h5msm-06`. This does not extend
0.5. The named 0.5 migration helpers retain their schema-specific destination.

## Querying selected data

For a file containing these atom and structure positions:

```python
n_structures = msm.get("trajectory_05.h5msm", n_structures=True)
coordinates = msm.get(
    "trajectory_05.h5msm", element="atom", selection=[4, 1, 4],
    structure_indices=[9, 2, 9], coordinates=True,
)
```

The count reads metadata, and coordinates read only the requested rows and
atoms. The output shape is `(3, 3, 3)`; both axes preserve order and repetitions.
Stored lengths use nm, and returned quantities follow your PyUnitWizard policy.
Box-derived properties read box vectors, and total energy reads the two energy
columns. Unrequested dense structural fields and interaction observations stay
unloaded. Native inventory/chemical-state domains are decoded once per public
query when required, rather than once per requested attribute. Their memory
cost still depends on those static domains. Required associations are checked;
an ambiguous shared atom axis is rejected.

For one modular H5MSM path, `msm.get(path, element="atom", selection=[2, 0, 2], atom_id=True)`
reads the two distinct IDs and their missing-value mask, then returns the
three requested positions in order. This applies to selected combinations
of `atom_id`, `atom_name`, `atom_type`, `isotope` and optional `atom_index`.
You can also request coordinates and the group, chain, molecule or entity
indices, IDs, names and types for those atoms. MolSysMT follows the
stored links and reads the relevant parent rows. Unknown memberships
keep their positions as `None`. Atoms can belong directly to a molecule
when they have no group. Reverse membership and state-dependent fields
can still require a complete static domain.

Numeric selections use axis metadata. MolSysMT selection expressions reuse
these static domains; spatial expressions may read coordinates for all their
candidate atoms, but only in the requested structures. External selection
backends retain their conversion behavior. Sparse alternate-site queries can
read their offset/index metadata; this is not an out-of-core guarantee for
every attribute or downstream analysis. File handles close at the query boundary,
and later queries observe later file changes. Full-system conversion and
`read_layers` produce resident native objects; subset conversion can load
complete source domains before extraction.

A whole-topology conversion, `msm.convert(path, to_form="molsysmt.Topology")`,
reads only the stored Topology layer of a single H5MSM 0.5 path. The result is
an independent resident inventory; coordinates, chemical states and interactions
are not loaded. This applies with all atoms and structures, default MolSysMT
syntax and no strict/report, source-naming or extra converter options. Other
conversion contexts retain their existing loading behavior. Static tables may
still be read in full, and this projection does not validate unrequested layers.

Each analysis's `software` dictionary retains the versions that produced its
observations. For example, a Buch result records the MolSysMT version used
for calculation. A different writer or reader version does not replace that
value. The optional metadata is stored once per named analysis; older analyses
without it expose an empty dictionary, meaning unknown producer versions.
Frame-scoped `execution_records` preserve how retained and recalculated observations
were produced, including structures evaluated without occurrences. New files use
interaction codec 2 inside H5MSM 0.5. Current MolSysMT also reads codec 1 and
migrates its recorded runtime fields; older builds supporting only codec 1 need
updating to read new analyses. Full-axis native writes traverse resident active
interaction blocks in bounded numeric windows, without packing edited analyses.
This bound covers observation-column writes, not total RAM or other domains;
selection/remapping before writing can still materialize data.
See {ref}`user-tools-interactions-result`.

## Storing group inventories

A Topology layer may contain known groups, chains and molecule occurrences with
zero stored atoms. An optional ordered chain/group relation preserves sequence
boundaries and empty chains without inventing representative atoms. Topology
layer schema 2 adds signed 64-bit `chain_groups/offsets` and
`chain_groups/indices` datasets. Offsets have length `n_chains + 1`; their slices
select each chain's ordered groups. A group can participate in several chains.
This does not change the H5MSM root version, which remains 0.5.

Topology layer schema 3 additionally stores `atom_molecules`, a signed 64-bit
vector of length `n_atoms`. Its nonnegative entries declare molecule indices for
ungrouped atoms; `-1` means unknown. Grouped positions must contain `-1` because
their owner is already declared by the group. The layer can also contain the
ordered `chain_groups` relation. Reading only this topology layer recovers
molecule membership without loading chemical states.

Topology layer schema 4 additionally stores explicit group-name conventions in
`group_naming_schemes`. Its `codes` dataset is a one-byte unsigned integer vector
of length `n_groups`, with zero for unknown and codes 1/2/3/4 for
`amber`/`ccd`/`legacy`/`sequence`. Original three-profile registries remain
readable; a code is valid only for a profile declared in its file.
The subgroup's `schema_version=1` and JSON `profiles` attributes identify that
versioned declaration vocabulary. Unsupported registries, versions, shapes,
dtypes and codes reject. This records source labels without choosing chemical
states or claiming complete naming-database support. See
{ref}`user-foundations-group-naming-schemes`.

Current readers accept topology layer schemas 1, 2, 3 and 4. Writers retain schema 1
without either explicit relation, use schema 2 for the chain/group relation alone,
and use schema 3 whenever ungrouped atom/molecule declarations are present.
Known naming declarations select schema 4, which can retain either membership
relation as well. Old input without a declaration keeps unknown naming context.
A group-free atom inventory with stored molecules also uses schema 3 when
every assignment is unknown. Its all-`-1` dataset prevents a joint read from
mistaking newly unknown ownership for the old implicit representation.
Older readers must be updated before reading a newer layer schema. For legacy
group-free layers 1/2, jointly loading the associated topology and chemical states
can recover the original reference-component representation once, provided an
identity atom-axis association is declared and it unambiguously matches the
molecule inventory. Equal axis lengths alone are insufficient. Loading only the old topology
leaves that unavailable membership unknown, including a default whole-Topology
conversion. Load a joint `MolSys` first if you need this legacy reconstruction.
No chemistry is loaded implicitly for a projection. The H5MSM root version remains 0.5; atomic coordinate,
chemical-state and interaction codecs are unchanged.

## Reading legacy units

Legacy H5MSM 0.3/0.4 readers require explicit units. Dataset units are checked against any duplicated group/root declarations; equivalent spellings are accepted, but different scales or dimensions raise `FormatError`. A missing dataset unit may use a coherent explicit group/root declaration. Velocity units may be derived from explicit length/time declarations. B factors require their own unit because legacy writers negotiated it independently of coordinates; missing metadata never implies nm or ps. Public queries and iteration convert the resulting quantities to your active PyUnitWizard policy. Migration to 0.5 validates these units before writing.

## Writing and reading a molecular system

Modular H5MSM 0.5/0.6 uses field-specific stored types. Structural floating
series use float64; chemistry, topology, maps and mechanical payloads follow
their declared encodings. The legacy global `float_precision` and `int_precision`
conversion options are unsupported, including explicit `'single'` or `'double'`.
Omit them: public conversion raises `ArgumentConflictError` before publishing
output instead of accepting an ineffective setting. This neither changes the
schema nor rounds stored scientific evidence. Legacy 0.3/0.4 handlers keep
their separate precision controls.


```python
import numpy as np
import molsysmt as msm
from molsysmt.native import MolSys, Structures

molsys = MolSys(n_atoms=2)
molsys.structures = Structures(
    coordinates=msm.pyunitwizard.quantity(np.zeros((2, 2, 3)), "nm")
)
msm.h5msm.write(molsys, "example.h5msm", format_version="0.5")
restored = msm.h5msm.read("example.h5msm")
assert restored.structures.n_structures == 2
```

The general conversion route writes the same schema:

```python
msm.convert(molsys, to_form="file:h5msm", output_filename="converted.h5msm",
            format_version="0.5")
assert msm.convert("converted.h5msm").structures.n_structures == 2
```

Loading a single file as a single `MolSys` creates a fresh resident system
without a second eager copy by default. Repeated loads are independently
editable; editing a loaded object does not write back to its file. Explicit
`copy_if_all=True` requests the additional snapshot, while converting an
already resident `MolSys` still copies by default. Multiple-output and composed
input conversions retain their own copy rules. Public 0.5 subset conversion still
loads resident data before extracting the requested subset. The whole-Topology
projection above avoids unrelated domains; it does not provide lazy coordinates.

`msm.h5msm.write(..., format_version="0.5")` creates a new file and rejects
domain data that the 0.5 codec cannot encode. Coordinates are stored in nanometers and time in
picoseconds. `msm.h5msm.read` reconstructs a native `MolSys` when the file's
declared index links are representable by that object.
Biological assemblies use typed chain-index and rotation arrays with translations
stored in nanometers. Alternate atom locations use sparse frame and site offsets,
typed values, and explicit nanometer and square-nanometer units. Structure IDs
retain either their integer or string type. H5MSM 0.5 has no
`MolecularMechanics` layer. The refusal includes stored assignment reports without
parameter values, present-empty reports/tables and unsupported mechanics
extensions. A default empty native mechanics object or `None` remains accepted.
Writing a system with stored mechanics raises an error before creating the file.
The default {ref}`H5MSM 1.0 <user-tools-form-h5msm-10>` writer stores the
mechanical domain using its independent typed layer. Library and format versions
evolve independently.
The structures-only reader rejects atom subsets when a stored biological
assembly is present, because its chain indices cannot be remapped without a
topology. The same restriction applies when writing a structures-only
selection. With a MolSys that supplies the topology, `msm.convert` can
write a selected inventory and remap its assembly operations as described
for {ref}`H5MSM 1.0 <user-tools-form-h5msm-10>`.

Chemical-state atom tables also preserve nullable `n_explicit_hydrogens` (UInt8),
separately from implicit hydrogen counts and indexed H atoms. A missing old field
stays unknown; it is not reconstructed. Readers predating this optional column may
reject files containing it. Current readers accept older files lacking it. Named
cation–π analyses preserve the original method reference as well as producer versions;
ProLIF's SMARTS membership order remains available to reconstruct its ring normal.

### Preserving independent structure and state populations

A structure-to-state association does not require one state per structure.
Both state inventory and reference are preserved independently of the map:

```python
molsys = MolSys(n_atoms=2)
molsys.structures = Structures(
    coordinates=msm.pyunitwizard.quantity(np.zeros((1, 2, 3)), "nm")
)
molsys.chemical_states.append_state()
msm.set(molsys, structure_chemical_state_index=[0])
msm.convert(molsys, to_form="two_states.h5msm", format_version="0.5")
restored = msm.convert("two_states.h5msm")
assert restored.structures.n_structures == 1
assert restored.chemical_states.n_chemical_states == 2
assert msm.get(restored, structure_chemical_state_index=True) == [0]
```

The writer stores `[0]` explicitly because the target contains two states.
An `identity` marker requires equal populations and an index-for-index map;
a prefix such as `[0, 1]` into three states remains explicit. Unknown
structure-state associations retain `-1`. The declared reference state is not
substituted for an unknown or differently associated state. These rules also
apply to independent atom/structure links supplied through `write_layers`.
Readers reject malformed identity markers rather than infer an intended map.

## Reading optional layers

### Bond-order evidence

Chemical-state layer schema 3 stores the optional UTF-8 column
`/chemical_states/<state_index>/bonds/bond_order_evidence` with the standard
nullable column encoding. Its rows follow the bond table of that state.
The layer can also retain preparation history. Current readers accept
schemas 1 through 4. An integer origin requires schema 3 or later.

Schema 4 adds the nullable UTF-8 column `multiplicity_basis` on the same
bond axis. It carries source evidence for an effective multiplicity,
including aromaticity without an integer order. The optional
`multiplicity_basis__is_null` mask identifies rows without that evidence.
Any state carrying the column requires a reader supporting schema 4,
including for roots 0.5 and 0.6. The
{ref}`chemical audit <Tutorial_Chemical_Readiness>` explains the values.

### Preparation history

Chemical-state layer schema 2 extends schema 1 with optional historical records
under `/chemical_states/<state_index>/preparation_history`. Writers use schema 2
for history without bond-order evidence and use schema 1 for the base fields.
Older readers require the schema revision used by the file. The H5MSM root
version remains 0.5.

The history group uses `schema_version=1`, a gzip-compressed UTF-8 byte-vector
`manifest`, and typed `arrays/<index>` datasets. The manifest declares a
`molsysmt.preparation_history` version-1 tree with explicit node kinds, array
shapes and NumPy dtypes. Each array dataset carries `numpy_dtype`; readers reject
inconsistent shapes, dtypes, duplicate references, orphan arrays and unknown
schemas. No pickle or arbitrary Python object reconstruction is used.
`ChemicalStatesDict` uses version 2 for preparation history without bond-order
evidence and version 3 when bond-order evidence is present.

Successful chemical-template applications, peptide-template construction,
aromatic normalization, fixed-state H generation and terminal attachment
attach `molsysmt.preparation_record@1`
envelopes. They preserve the provider report, original producer version and units,
`index_scope='operation'`, and the original output's `n_atoms`, `n_bonds` and
`chemical_state_index`. Copy, extraction, merging and edits retain original
operation indices; no current-axis map or current-chemistry certification is
implied. Access independent copies through
`molsys.chemical_states.get_preparation_history(chemical_state='reference')`.
Geometry reports additionally declare original source atom/structure counts and
evaluated `structure_indices` (int64); they contain no coordinate snapshot.
Legacy records lacking those fields leave structure coverage unspecified.
Import selected records with `append_preparation_history(records)` to retain
component producer evidence in a destination. Import does not align atoms or
structures, apply chemistry, or verify authenticity. Record order is append order,
and original dimensions can differ from those of the current destination.
Nullable/mixed embedded readiness audit values are scalar lists rather than
object arrays. Normalization includes original order arrays (NaN for unknown
orders). Construction includes the complete template declaration and its original
producer; synthetic reference axes remain distinct from observed axes. Reference
history import into a destination is explicit. These reports use the existing
history schema and contain no coordinate snapshots.
See {ref}`Tutorial_Chemical_Templates` and {ref}`Tutorial_Fixed_State_Hydrogens`.
Context-template application retains its selected-atom and context maps and
incident-edge coverage in the same provider report; no new layer schema is needed.
These records do not certify current-axis or whole-polymer chemical readiness.

### Layer access

`msm.h5msm.read_layers` returns a dictionary. Each requested layer is present
under its schema name; an absent layer has value `None`. For example:

```python
layers = msm.h5msm.read_layers(
    "example.h5msm", layers=["chemical_states", "interactions"]
)
assert layers["chemical_states"] is not None
assert layers["interactions"] is None
```

A file containing only `Structures` is also readable as a partial `MolSys`.
The reader leaves topology and chemical states absent:

```python
msm.h5msm.write_layers("structures_only.h5msm", structures=molsys.structures)
molsys = msm.h5msm.read("structures_only.h5msm")
assert molsys.topology is None
assert molsys.chemical_states is None
assert molsys.structures.n_structures == 2
subset = molsys.extract(atom_indices=[1, 0], structure_indices=[1, 0])
assert subset.structures.coordinates.shape == (2, 2, 3)
```

A frame-only `Structures` layer with time but no atom-aligned arrays likewise
loads without inventing an atom count.

A topology-and-chemistry-only file likewise loads with `molsys.structures is None`.
Use `msm.extract(molsys, selection=[...])` or
`msm.convert(filename, to_form='molsysmt.MolSys', selection=[...])` to retain
selected atoms and remap the present chemistry. With topology, selected atoms
follow sorted source indices. An explicit `structure_indices` selection requires
a declared structure-index domain; topology and chemical states alone do not
declare one. Save the selected native system through the public 0.5 conversion;
its absent Structures layer stays absent.

Topology, chemical states and named interactions can round-trip together while
`molsys.structures is None`. Analyses supply the structure-index domain, including
evaluated structures with zero occurrences. Atom and nonconsecutive structure
selections remap the analyses without fabricating coordinates or a periodic box.
Chemical states are not automatically assigned to those structures.

The native writer declares chemistry-to-topology and analysis-to-topology identity
atom links. When several analyses share the structure axis, it also declares
identity links connecting them. The native reader accepts any connected graph of
these identity structure links; matching counts alone are insufficient. Independent
`write_layers` callers must supply these associations to compose the layers as
one native system. Missing or nonidentity links raise an error; `read_layers`
remains available for independent domains. Source labels and maps are provenance,
not proof of correspondence. A named empty analysis retains its axes and coverage;
a present-empty interaction layer requires `read_layers`.

`msm.h5msm.write_layers` accepts independent native domains and explicit
associations. It can also store an interaction analysis without a topology or
coordinate layer. This is useful when an analysis refers to source atom and
structure index spaces maintained elsewhere. Load such an interaction-only
file as a partial `MolSys`, or use `read_layers` to preserve the absent versus
present-empty layer distinction:

```python
analysis = msm.Interactions.from_records(
    [], n_atoms=2, n_structures=3,
    evaluated_structure_indices=[0], method="example",
)
msm.h5msm.write_layers(
    "interactions_only.h5msm", interactions={"example": analysis}
)
loaded = msm.h5msm.read_layers(
    "interactions_only.h5msm", layers="interactions",
    analysis_names="example",
)["interactions"]["example"]
assert loaded.query(structure_indices=[0]).to_dict()[
    "evaluated_structure_indices"
].tolist() == [0]
```

`msm.h5msm.read("interactions_only.h5msm")` returns a partial `MolSys`
whose atom and structure index domains come from the named analysis. Its
`topology`, `chemical_states`, and `structures` are absent. `extract` accepts
explicit atom and structure indices, including nonconsecutive and repeated
structure indices. A present-empty interaction layer has no index domains;
read that layer with `read_layers`.

## Composing complementary files

You can load complementary partial files through `msm.convert`:

```python
molsys = msm.convert(
    ["matching_topology_chemistry.h5msm", "matching_structures.h5msm"],
    selection=[0, 1], structure_indices=[2, 0],
)
```

Supplying the list declares that both files' local indices correspond. Check and
explicitly align the inputs before loading if their order differs; equal counts
and source labels do not establish that correspondence. Each file's internal
associations are validated by its ordinary reader. Composition requires one
provider for each topology, chemistry and Structures domain; disjoint named
analyses may come from additional partial files. Repeated domains or analysis
names and incompatible full axes fail before selections or output creation.
Both file orders are accepted, as are their already loaded partial `MolSys` objects.

Selections operate on the composed system, so an input without Structures is not
asked to select frames. Existing structure-to-state declarations are preserved;
splitting chemistry and coordinates into separate files does not invent one.
The default output is independent. `copy_if_all=False` can share structural arrays
on full-axis conversion, but topology is copied for its single-owner contract.
Classification inspects metadata; conversion loads the stored arrays. Complete
system files and established legacy input combinations retain their existing
conversion rules. This bounded partial-domain route rejects nonempty mechanics.

## Migrating a 0.3 or 0.4 file

```python
msm.h5msm.migrate_to_05("legacy.h5msm", "modular.h5msm")
```

The helper reads a complete 0.3 or 0.4 molecular system, writes a separate
0.5 file, and records the source version in `migrated_from_version`. It leaves
the source unchanged. Reading a legacy file raises a visible
`LegacyH5MSMWarning` that names this helper; legacy reading remains supported.
The narrower `msm.h5msm.migrate_04_to_05` accepts only 0.4 input.
Migration rejects a zero-atom legacy scaffold because that scaffold
does not establish which optional 0.5 layers were semantically present. It
also rejects fields that the 0.5 writer cannot yet represent without loss.

## Appending structures

`msm.h5msm.append_structures` can add complete rows to a 0.5 file without
topology or interactions. If the file declares a structure-to-state mapping,
pass one chemical-state index for each new structure with
`structure_state_indices`; use `-1` for an unknown state. The append path
validates axes, fields, and associations before resizing datasets. A write
interrupted by a crash is not yet transactional.
Stored biological assemblies are preserved; incoming assembly metadata, if
supplied, must match the stored assembly after unit conversion.
Sparse alternate-location data can grow with the structural series when both
the stored file and incoming block provide that field. A one-sided field is
rejected before any dataset is resized.

:::{seealso}
The {ref}`molecular system model <user-foundations-molecular-system-definition>`
explains the native domains. See {doc}`file_h5msm` for legacy file operations.
:::
