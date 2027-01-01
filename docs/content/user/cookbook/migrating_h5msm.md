(cookbook-migrating-h5msm)=
# Migrating an H5MSM file

*Moving a molecular system into the current modular H5MSM schema.*

Ordinary `msm.convert(source, to_form=destination)` writes H5MSM 1.0 to a new
destination. See {ref}`cookbook-migrating-h5msm-10` for complete modular-file
migration with independent layers and axis links.

The version-specific recipe below keeps a 0.3 or 0.4 source file and writes a
separate 0.5 file. The named helper validates that the reconstructed system can
be encoded in 0.5.

(cookbook-h5msm-023-exchange)=
## Sharing a system with someone using MolSysMT 0.23.0

MolSysMT 0.26.0 writes H5MSM 1.0 by default. To share a
representable native system with a 0.23.0 reader, choose a new file and
request H5MSM 0.5 explicitly.

```python
msm.convert(molsys, to_form="exchange_05.h5msm", format_version="0.5")
```

Open the file in the receiving MolSysMT environment with
`restored = msm.convert("exchange_05.h5msm")`. For a system with several
chemical states, verify the atom IDs, bonds in each state, coordinates and
structure-to-state assignments. The 0.23.0 reader recovered all four from
the two-state control with topology layer 1.

If you store interaction results, also check the participant atom indices
and which structures were evaluated. The same control retained an observed
pair and a second evaluated structure with zero occurrences.

A 0.5 root can contain newer layer revisions. For example, declaring an
ordered group list for a chain produces topology layer 2, which 0.23.0
rejects. Use a reader supporting that revision to keep the declaration.
Systems with named structure columns or stored mechanics need a richer
format. The 0.5 writer refuses those payloads.

## Translating the file

```python
import molsysmt as msm

msm.h5msm.migrate_to_05("trajectory_04.h5msm", "trajectory_05.h5msm")
molsys = msm.h5msm.read("trajectory_05.h5msm")
print(molsys.structures.n_structures)
```

You can also load the new file with `msm.convert("trajectory_05.h5msm")`.
One file converted to one `MolSys` gives you a fresh independent resident object
without a second eager snapshot by default. Editing it does not modify the
saved file; use an explicit write to persist your changes. Loading a subset
through this conversion can still require materializing the file first. See
{ref}`user-tools-form-h5msm-05` for layer selection and copy boundaries.

After migration, use these 0.5 readers rather than `H5MSMFileHandler`.
That handler supports only 0.3 and 0.4; requesting it for the migrated file
raises `FormatError` with resident-load and selected-layer alternatives.

## Inspecting legacy structure indices

You can inspect a legacy source's structure positions before migrating it:
`msm.get(molsys, structure_index=True, structure_indices=[3, 0, 3])` returns
`[3, 0, 3]` if those positions exist. Here `molsys` can be the legacy path or an
open `H5MSMFileHandler`. The query reads only metadata, retains order/repetitions,
validates bounds and does not rewrite the file. Stored structure IDs are separate
labels. Use `[]` for an empty result or `None` to leave the structure axis unset.
The legacy warning and unit checks remain active.

If a legacy file contains primary occupancy, check its values with
`msm.get(source, occupancy=True)` before converting to native Structures.
Use `msm.Iterator(source, coordinates=True, occupancy=True, chunk=2)` to
check the observations in small batches. The reader preserves zeros and
NaN values. Legacy alternate labels alone lack the individual positions
required for a sparse alternate-site query. Inspect a stored assembly
catalogue with `msm.get(source, bioassembly=True, n_bioassemblies=True)`
on the original file or open handler.

After migration, inspect counts and selected dense fields directly:

```python
n_structures = msm.get("trajectory_05.h5msm", n_structures=True)
coordinates = msm.get(
    "trajectory_05.h5msm", element="atom", selection=[1, 0, 1],
    structure_indices=[2, 0, 2], coordinates=True,
)
```

This example requires at least two atoms and three structures. The count reads
metadata; coordinates read only the listed atom/structure positions and return
a unit-bearing `(3, 3, 3)` array. Order and repetitions are retained. Unrequested
coordinate structures, other dense fields and named interaction observations
are not loaded. Full conversion remains a resident operation. See
{ref}`user-tools-form-h5msm-05` for expression-selection and static-domain limits.

(cookbook-h5msm-inventory-check)=
## Checking atom labels after migration

For a file with a stored topology and at least two atoms, compare the
selected IDs with two small batches. The last atom in this selection
repeats the first. The iterator keeps the selected labels in memory.

```python
path = "trajectory_05.h5msm"
selection = [1, 0, 1]
ids = msm.get(path, element="atom", selection=selection, atom_id=True)
rows = msm.Iterator(path, element="atom", selection=selection, atom_id=True, chunk=2)
assert list(rows) == [ids[:2], ids[2:]]
```

Use the original path for the same check before migration. If you pass
an open legacy handler, you retain responsibility for closing it.

## Choosing stored precision

Modular H5MSM 0.5/0.6/1.0 uses field-specific stored types. Structural floating
series use float64; chemistry, topology, maps and mechanical payloads follow
their declared encodings. The legacy global `float_precision` and `int_precision`
conversion options are unsupported, including explicit `'single'` or `'double'`.
Omit them: public conversion raises `ArgumentConflictError` before publishing
output instead of accepting an ineffective setting. This neither changes the
schema nor rounds stored scientific evidence. Legacy 0.3/0.4 handlers keep
their separate precision controls.

For example, `msm.convert(molsys, to_form='file:h5msm',
output_filename='migrated.h5msm')` uses the modular codec without a global
precision override. Inspect each HDF5 dataset's dtype when auditing disk costs.
A float32 source mechanical column can remain float32 while coordinates use
float64; a single label cannot describe that mixed typed snapshot.

## Resolving unit errors

Legacy H5MSM 0.3/0.4 readers require explicit units. Dataset units are checked against any duplicated group/root declarations; equivalent spellings are accepted, but different scales or dimensions raise `FormatError`. A missing dataset unit may use a coherent explicit group/root declaration. Velocity units may be derived from explicit length/time declarations. B factors require their own unit because legacy writers negotiated it independently of coordinates; missing metadata never implies nm or ps. Public queries and iteration convert the resulting quantities to your active PyUnitWizard policy. Migration to 0.5 validates these units before writing.

If migration rejects a file, recover the correct declarations from the original
writer or its documented unit contract. Recreate the file with those units;
MolSysMT cannot infer a missing unit from the numerical values.

## Preserving state associations

Chemical states and structures are independent populations. One structure may
refer to one of several stored states; writing and reloading the system retains
the whole state inventory, its reference and the declared association. A map
`[0]` into two states remains explicit, while a full index-for-index map between
equal populations can use compact identity storage. Unknown associations remain
unknown. See {ref}`user-tools-form-h5msm-05` for an executable round trip.

You can continue appending compatible native structures after recovery. H5MSM's
canonical nullable strings compare equally to the same native object-backed
labels and missing values; saving does not change that compatibility. Ordered
atom/state correspondence, bonds, assignments, component membership and
completeness still have to match. The comparison preserves both inputs' table
representations. New structures extend named analyses as unevaluated, while
existing observations and evaluated-empty coverage survive. See
{ref}`Tutorial_Append_structures`.

To join recovered simulation endpoints `first` and `last`, use
`msm.concatenate_structures([first, last], attribute_policy="strict")`.
Check both energies with `msm.get(joined, potential_energy=True, kinetic_energy=True)`
after assigning the result to `joined`. With Recorda installed, request
`joined, record = msm.concatenate_structures([first, last], attribute_policy="strict", return_recorda=True)`.
Inspect `record.operations[0]["outputs"]["structure_join"]` for the retained
series and structure count.

You can edit a recovered system's declared component IDs with
`msm.set(molsys, element="component", selection=[0], component_id="001")` when
component 0 exists. The lexical ID is preserved; integer IDs become strings and
None clears selected labels. This edits the resident chemical owner without
rewriting the source file, changing membership or assigning a new chemical state.

If you start with a group, inspect its membership first with
`msm.get(molsys, element="group", selection=[0], component_index=True)`.
For example, `[[0, 2]]` means that group zero spans components 0 and 2.
Assigning a component label through that group updates both components,
including atoms they share with other groups. Address component 0
directly if only its ID should change.

To check which atoms the edit would affect, read
`msm.get(molsys, element="component", selection=[0, 2], atom_id=True)`.
The two lists follow the selected component positions. A vacant component
keeps an empty list. If you continue work in an editable builder, the same
query reads its current declarations before `build()` finalizes changes.

To inspect component metadata after recovery, compare the original and loaded
systems with `msm.compare(molsys_A, molsys_B, component_id=True,
component_name=True, component_type=True, include_none=True,
output_type="dictionary")`. Each True request tests equality; False would test
inequality rather than disable a check. Matching missing entries compare equal,
while a missing and populated label differ. This compares declared reference-state
metadata without modifying either table or certifying chemical equivalence.
See {ref}`Tutorial_Compare` for supported comparison scope.

An invalid identity marker across unequal populations is rejected. If an older
writer produced such a file, regenerate it from the original native source with
the corrected writer; the reader does not guess missing correspondence.

## Loading only the stable inventory

After migration, use `msm.convert("trajectory_05.h5msm", to_form="molsysmt.Topology")`
when your next step needs the complete stored inventory. With default arguments,
this loads an independent resident Topology without reading coordinates,
chemical states or interaction observations. The file must contain that layer;
missing topology raises an error. Selecting atoms, requesting reports or passing
other conversion options retains the existing resident route. See
{ref}`user-tools-form-h5msm-05` for the exact scope and validation limits.

## Inspecting independent layers

Read only the domains needed for the next step:

```python
payload = msm.h5msm.read_layers(
    "trajectory_05.h5msm", layers=["chemical_states", "interactions"]
)
states = payload["chemical_states"]
analyses = payload["interactions"]
```

An absent layer has value `None`. An interaction layer can also contain an
analysis whose evaluated structures have zero observed interactions.

If the chemical layer has a reference state, inspect its stored edges
without loading the coordinates. Each block keeps the bond indices and
the corresponding atom pairs together.

```python
if states is not None and states.get(reference_chemical_state_index=True) is not None:
    for indices, pairs in msm.Iterator(
        states, element="bond", bond_index=True, bonded_atom_pairs=True, chunk=256
    ):
        assert len(indices) == len(pairs)
```

For a different state, use `states.get(element="bond", chemical_state=1,
bonded_atom_pairs=True)` if the collection has a second state. Check
`connectivity_completeness` before interpreting an empty result.
To retrieve only the bond indices of that state, use
`msm.get("trajectory_05.h5msm", chemical_state=1, inner_bond_index=True)`.

If a 0.5 file contains topology and chemical states without structures, load it
as a native `MolSys` before selecting atoms:

```python
molsys = msm.h5msm.read("topology_chemistry_05.h5msm")
subset = msm.extract(molsys, selection=[0])
assert subset.structures is None
msm.convert(subset, to_form="file:h5msm", output_filename="selected_05.h5msm",
            format_version="0.5")
```

The output retains the selected chemistry without fabricating coordinates.
Do not select structure indices unless a present domain declares that axis.

## Consolidating complementary files

If your matching topology/chemistry and Structures domains are stored separately,
declare their positional correspondence by supplying a list. For example, for
files containing at least two atoms and three corresponding structures:

```python
molsys = msm.convert(
    ["matching_topology_chemistry.h5msm", "matching_structures.h5msm"],
    selection=[0, 1], structure_indices=[2, 0],
)
assert msm.get(molsys, n_atoms=True, n_structures=True) == [2, 2]
msm.convert(molsys, to_form="file:h5msm", output_filename="consolidated_05.h5msm",
            format_version="0.5")
```

Compose full domains first: selecting each partial file independently can ask
the topology-only input for a nonexistent structure axis. Counts are checked
before selection, and each domain must have one provider. You remain responsible
for the declared index correspondence. This example assumes the selected atoms
are not coupled to stored assembly metadata requiring additional chain remapping.

(cookbook-pdb-xtc-roundtrip)=
## Keeping atom correspondence when combining PDB and XTC

The bundled 1U19 PDB identifies the atoms. The matching XTC supplies the
coordinates, simulation steps, times and box vectors. To select all 348 Cα
atoms, read structures 2, 0 and 2 in that order. Keep the original zero-based
PDB atom positions alongside the saved H5MSM. The repeated structure tests
whether the selection survives writing and reopening.

If you export this ensemble to `XYZ`, you get a coordinate quantity.
`msm.convert(molsys, to_form="XYZ", return_report=True)` returns that
quantity and a scoped report identifying the atom labels, XTC step IDs,
times and boxes lost on export. `strict=True` refuses this conversion.

Download {download}`verify_pdb_xtc_roundtrip.py <../../../../devtools/scripts/verify_pdb_xtc_roundtrip.py>`
and run the two commands from a directory containing the script, with MDTraj
and MolSysMT installed in the same environment. The first command creates a
new directory with the ensemble, the atom map and the SHA-256 digests of the
installed PDB and XTC. The second reads the saved file in a fresh Python process and
checks every coordinate against MDTraj's XTC reader, with a tolerance of
0.000001 nm. It also compares atom and group IDs, steps 20000, 0 and 20000,
times 40, 0 and 40 ps, and the three boxes.

```bash
python verify_pdb_xtc_roundtrip.py write selected-1u19
python verify_pdb_xtc_roundtrip.py verify selected-1u19
```

To compare two installations, run the writer once with each interpreter and
give each output a separate directory. The comparison checks each sample
against the bundled reference and then compares the two saved results
directly. Both writers must have recorded their input digests.

```bash
"$first_prefix/bin/python" -I verify_pdb_xtc_roundtrip.py write first-1u19
"$second_prefix/bin/python" -I verify_pdb_xtc_roundtrip.py write second-1u19
"$second_prefix/bin/python" -I verify_pdb_xtc_roundtrip.py compare first-1u19 second-1u19
```

```{literalinclude} ../../../../devtools/scripts/verify_pdb_xtc_roundtrip.py
:language: python
:start-at: def write(directory):
:end-before: def check_values(
```

(cookbook-h5msm-imported-occupancy)=
## Preserving imported occupancies

CIF and BinaryCIF imports retain the dimensionless primary occupancy array and
the original alternate-site observations. They stay aligned with selected
coordinates and structures when saved as H5MSM 0.5:

```python
import numpy as np
import molsysmt as msm

molsys = msm.convert(msm.systems["chicken villin HP35"]["1vii.bcif.gz"])
occupancy = msm.get(molsys, element="atom", occupancy=True)
msm.convert(molsys, to_form="observations.h5msm", format_version="0.5")
restored = msm.convert("observations.h5msm")
np.testing.assert_allclose(
    msm.get(restored, element="atom", occupancy=True), occupancy, equal_nan=True
)
```

For imported B factors, inspect `molsys.structures.b_factor` before and
after reopening. A present CIF column keeps `.` and `?` as `NaN`, with
numeric zero preserved. Compare the arrays in the same area unit using
`msm.pyunitwizard.get_value(molsys.structures.b_factor, to_unit="nm**2")`.
If the source omits the entire column, the field is `None`.

For a different source with unknown occupancy cells, the array contains `NaN`; if the
whole primary field is unavailable, it is `None`. Neither means occupancy one.
The CIF import choice uses maximum known occupancy, A among tied maxima, then
source order; all-unknown sites keep their first source variant. This initial
choice and H5MSM preservation do not replace an explicit preparation policy.
See the {ref}`CIF reader <Tutorial_Form_file_cif>` and
{ref}`alternate-site resolver <Tutorial_Solve_atoms_with_alternate_locations>`
for the distinct import and resolution rules.

(cookbook-h5msm-assembly-operations)=
## Saving assembly operations

Constructing assembly metadata normally produces operation arrays that can be
saved directly. This self-contained example stores one identity operation with
a translation of 1 nm along x; no topology is needed to preserve the metadata:

```python
import numpy as np
import molsysmt as msm
from molsysmt.native import Structures

puw = msm.pyunitwizard
structures = Structures(bioassembly={
    "1": {
        "chain_indices": [0],
        "rotations": [np.eye(3)],
        "translations": puw.quantity([[10.0, 0.0, 0.0]], "angstrom"),
    },
})
msm.h5msm.write_layers("assembly_05.h5msm", structures=structures)
molsys = msm.convert("assembly_05.h5msm")
operation = molsys.structures.bioassembly["1"]
assert operation["rotations"].shape == (1, 3, 3)
np.testing.assert_allclose(
    puw.get_value(operation["translations"], to_unit="nm"), [[1.0, 0.0, 0.0]]
)
```

`chain_indices=[0]` declares one chain set shared by the operations. A nested
sequence supplies one set per operation. Reconstructing with
`Structures(bioassembly=structures.bioassembly)` keeps the operation shapes
and does not modify the input. Building coordinates with
{func}`molsysmt.build.make_bioassembly` additionally requires a system with
compatible topology and coordinates. With `chain_indices=[[0], [0, 1]]`
the first operation copies chain 0 and the second copies both chains.
Use `return_report=True` to inspect the operation index and atom map for
each of the three resulting chains.

When reading mmCIF or BinaryCIF, all generator rows belonging to the same
assembly ID are retained in source order, including repeated operations. A
common ordered chain set stays flat; different sets are retained per operation.
The builder applies each transform to its own chains in source atom order.
Empty operation factors or products with more than two factors
fail conversion explicitly instead of yielding a partial assembly. Inspect the
stored declarations before choosing an assembly; their presence does not
establish biological relevance or unique physical copies.


For a complete ensemble with topology, coordinates, at least three structures
and an assembly named `"1"`, use
`msm.build.make_bioassembly(molsys, bioassembly="1", structure_indices=[2, 0, 2])`
to build those three structures in that order. Every operation acts on each
selected structure; operation copies are combined along the atom axis. Structure
labels and times follow the selected source structures. Omitting
`structure_indices` selects structure 0; `"all"` selects the complete axis.

For alternate sites, choose the observation on the asymmetric unit or the
corresponding assembled copy. Both orders give the same position for a
supported label. Use `return_report=True` to find the copy by source atom
and operation before selecting it.

You can supply the complete H5MSM path directly instead of `molsys`; the builder
loads a native in-memory system and leaves the source file unchanged. Its default
result for a file input is a `MolSys`. This resident load may materialize the
file before selecting structures; it is not a bounded disk-query interface.

Pass `return_report=True` to relate the native assembly to its source before
writing out the result. The report links source and output structure positions
and gives an atom correspondence and operation index for each output chain.
Each operation records its rotation and translation, including whether the
transform is the identity. The current H5MSM assembly catalogue stores
transforms and chain scopes. Keep the optional build report separately when
the receiving workflow needs copy correspondence.

## Keeping analyses without coordinates

Named analyses can declare a structure-index domain even when coordinates are
absent. For example, starting from the topology-and-chemistry-only system above:

```python
analysis = msm.Interactions.from_records(
    [], n_atoms=msm.get(molsys, n_atoms=True), n_structures=3,
    evaluated_structure_indices=[0, 2], method="imported_example",
)
molsys.interactions = {**molsys.interactions, "example": analysis}
msm.convert(
    molsys, to_form="file:h5msm", output_filename="analyses_without_coordinates.h5msm"
)
restored = msm.h5msm.read("analyses_without_coordinates.h5msm")
assert restored.structures is None
columns = restored.interactions["example"].query(
    structure_indices=[2, 1, 0]
).to_dict()
assert columns["evaluated_structure_indices"].tolist() == [2, 0]
assert columns["occurrence_indices"].size == 0
```

Structures 0 and 2 were evaluated without observations; structure 1 was not
evaluated. Attaching an independently loaded analysis declares its correspondence
to the current atom indices. Confirm that correspondence before attachment.
The native writer records the declared axis links and retains original producer
versions. Displaying these observations still requires compatible coordinates.

:::{seealso}
See {doc}`H5MSM 0.5 <../tools/form/file/h5msm_05>` for the schema API and
{ref}`the molecular system model <user-foundations-molecular-system-definition>`
for domain ownership.
:::

When preparing a downstream descriptor table after loading a molecular system,
`get_surface_area(definition='collantes')` returns an area quantity using the
provisional Å² convention, then PyUnitWizard standardization. Extract explicit
Å² values to retain the historical model input scale. Original-paper verification
is still pending under #473; unit typing does not certify conformational SASA.
For downstream comparisons involving ASN and GLN, record the
{ref}`table assignments <collantes-reference-tables>` alongside the unit.
See {ref}`Tutorial_Get_surface_area`.

## Trying the experimental mechanical snapshot

Keep the named 0.5 migration helper above for that schema. To explicitly upgrade a
readable 0.3/0.4/0.5 source to experimental 0.6, use a separate destination:

```python
msm.convert("old.h5msm", to_form="file:h5msm",
            output_filename="experimental_06.h5msm", format_version="0.6")
molsys = msm.h5msm.read("experimental_06.h5msm")
```

The source file is unchanged. Its legacy unit validation/warning still applies;
no mechanical assignments are invented. For a prepared resident `molsys`, the
same explicit output option preserves its supported mechanical values/reports.
An explicit 0.5 write still rejects them. Whole conversion is resident; this is
not a streaming migration or scientific validation. See
{ref}`user-tools-form-h5msm-06` for schema, query and memory limits.

(cookbook-migrating-h5msm-10)=
## Migrating a modular file to H5MSM 1.0

Use a new destination to migrate a 0.5 or 0.6 file in full. The current
default writes 1.0:

```python
import molsysmt as msm

msm.convert("source_06.h5msm", to_form="file:h5msm",
            output_filename="migrated_10.h5msm")
layers = msm.h5msm.read_layers("migrated_10.h5msm")
```

The conversion loads and writes each stored layer with its declared axis
links. Independent layers can retain distinct axes. An absent layer remains
`None` and a present-empty interaction collection remains `{}`. The new file
records the old root metadata in `migration_source` and keeps original
scientific producer data in the layers. The source stays unchanged and the
destination must be absent. Whole-file migration is a resident operation.
Selection, source naming overrides, and conversion reports use the usual native
conversion route. Explicit `format_version="1.0"` selects the same output
schema as the current default.

Migration decodes the source before publishing the new destination. Malformed
integral headers, such as a fractional atom count or a boolean layer version,
are rejected without rounding; the source remains unchanged and no destination
is published. Fix such metadata only from verified source information.
`msm.copy(source)` preserves bytes and does not perform this validation.
See {ref}`user-tools-form-h5msm-10` for the reader contract.
