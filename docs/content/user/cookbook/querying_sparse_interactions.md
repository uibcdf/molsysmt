(cookbook-querying-sparse-interactions)=
# Comparing sparse interactions across structures

Use this recipe when a detector or another source has already produced
chemically classified observations. It compares selected structures and atom
sets without building a dense atom-pair matrix. The numbers below are synthetic
examples, not scientific detections.

```python
import molsysmt as msm

records = [
    {"structure_index": 0, "interaction_type": "hbond",
     "participants": [
         {"role": "donor", "atom_indices": [0]},
         {"role": "hydrogen", "atom_indices": [1]},
         {"role": "acceptor", "atom_indices": [2]},
     ], "measurements": {"distance": 0.20}},
    {"structure_index": 3, "interaction_type": "pi_pi",
     "participants": [
         {"role": "ring", "atom_indices": [3, 4, 5]},
         {"role": "ring", "atom_indices": [6, 7, 8]},
     ], "measurements": {"distance": 0.36}},
]
interactions = msm.Interactions.from_records(
    records, n_atoms=9, n_structures=5,
    evaluated_structure_indices=[0, 1, 3],
    method="example", measure_units={"distance": "nm"},
)
```

The selected structures may be nonconsecutive. Repeating structure 3 does not
duplicate its occurrence; structure 1 remains present in coverage with zero
occurrences. Structure 2 was never evaluated.

Keep these selections as integer indices. A fractional value such as `3.5`
raises instead of selecting structure 3. Leave `skip_digestion` at its default
`False` when accepting input from a user or a file; it is a trusted-delegation
option, not a way to repair malformed data. See
{ref}`Querying interaction results <user-tools-interactions-result>`.

```python
view = interactions.query(structure_indices=[3, 1, 0, 3])
columns = view.to_dict()
assert columns["structure_indices"].tolist() == [3, 0]
assert columns["occurrence_indices"].tolist() == [1, 0]
assert columns["evaluated_structure_indices"].tolist() == [3, 1, 0]

ring_between = interactions.between_selections([3, 4, 5], [6, 7, 8], exclusive=True)
assert ring_between.n_interactions == 1
assert interactions.query(atom_indices=[3], mode="across_selection_boundary").n_interactions == 1
assert interactions.query(atom_indices=[], mode="within_selection").n_interactions == 0
assert interactions.query(atom_indices=range(9), mode="across_selection_boundary").n_interactions == 0

columns = msm.convert(interactions, to_form="molsysmt.InteractionsDict")
reconstructed = msm.convert(columns, to_form="molsysmt.Interactions")
assert reconstructed.query(structure_indices=[1]).n_interactions == 0
```

For an inspector, keep `view` and materialize only the rows being displayed:

```python
page = view.to_page(limit=1)
assert page["occurrence_indices"].tolist() == [1]
assert page["participant_atoms"].tolist() == [3, 4, 5, 6, 7, 8]
assert page["measure_units"]["distance"] == "nm"
next_page = view.to_page(offset=page["next_offset"], limit=1)
assert next_page["occurrence_indices"].tolist() == [0]
assert next_page["next_offset"] is None
```

The page retains complete-analysis occurrence indices, while its offset counts
rows in the query's order. Count and evaluated coverage remain available even
for empty pages. A participant-atom budget guards large compound groups before
copying them. See {ref}`Inspecting bounded pages <user-tools-interactions-pages>`
for the compact relation catalog and the separate query/index memory costs.

Keep an independent analysis when exploring a different invalidation decision:

```python
from copy import copy

independent = copy(interactions)
independent.parameters["purpose"] = "alternative coverage"
alternative = independent.invalidate_structures([3])
assert alternative.evaluated_structure_indices.tolist() == [0, 1]
assert interactions.evaluated_structure_indices.tolist() == [0, 1, 3]
assert "purpose" not in interactions.parameters
```

The copies share immutable numeric bytes, with separate array headers and
mutable metadata. No detector runs and no sparse columns are packed just to
copy the result. For enclosing graphs, copied raw arrays and query-cache costs,
see {ref}`Copying analyses <user-tools-interactions-copying>`. For a complete
system, use the {ref}`MolSys copy contract <user-foundations-molsys-copying>`.

For interchange, copy the typed payload without decoding its columns:

```python
payload = msm.convert(interactions, to_form="molsysmt.InteractionsDict")
payload_copy = msm.copy(payload)
assert payload_copy is not payload
assert payload_copy.data is not payload.data
from_payload = msm.convert(payload_copy, to_form="molsysmt.Interactions")
assert from_payload.query(structure_indices=[3]).n_interactions == 1
```

`payload.copy()` and Python `copy.copy(payload)` also own independent mutable
payload data; a wrapper copy does not validate its schema. Direct Python copies
of plain dictionary forms retain Python's shallow semantics. See
{ref}`Native Copying <user-foundations-resident-copying>`.

Attach the complete result to a native molecular system to keep its atom and
structure index spaces together. H5MSM 1.0 stores the named analysis alongside
the structures. The same query works after loading it:

```python
import numpy as np
from pathlib import Path
from tempfile import TemporaryDirectory
from molsysmt.native import MolSys, Structures

molsys = MolSys(n_atoms=9)
molsys.structures = Structures(
    coordinates=msm.pyunitwizard.quantity(np.zeros((5, 9, 3)), "nm")
)
molsys.interactions = {"example": interactions}

with TemporaryDirectory() as directory:
    filename = str(Path(directory) / "observations.h5msm")
    msm.h5msm.write(molsys, filename)
    loaded = msm.h5msm.read(filename)
    stored = loaded.interactions["example"]
    assert stored.query(structure_indices=[3, 1, 0, 3]).to_dict()[
        "structure_indices"
    ].tolist() == [3, 0]
    assert stored.query(structure_indices=[1]).to_dict()[
        "evaluated_structure_indices"
    ].tolist() == [1]
    assert stored.query(structure_indices=[2]).to_dict()[
        "evaluated_structure_indices"
    ].size == 0

    analysis_file = str(Path(directory) / "analysis_only.h5msm")
    msm.h5msm.write_layers(
        analysis_file, interactions={"example": interactions}
    )
    partial = msm.h5msm.read(analysis_file)
    assert partial.topology is None
    assert partial.structures is None
    subset = partial.extract(
        atom_indices=[2, 0, 1], structure_indices=[3, 0]
    )
    assert subset.interactions["example"].query(
        structure_indices=[1]
    ).n_interactions == 1
```

`read_layers(filename, layers="interactions")` can load the interaction layer
without the other layers. Both `read` and `read_layers` currently materialize
the selected interaction result in memory; they are not file-backed query
objects.

(cookbook-comparing-interaction-presence)=
## Comparing presence across structures

For a weighted contact map, supply one weight per local structure and assign
each atom to a group. In this synthetic example the donor and hydrogen share
group 10, and the acceptor is in group 11. Sample structures 2, 0 and 1.
Structure 0 supplies the observation and weight 2. Structure 1 supplies weight
1 to the denominator as an evaluated empty structure. Structure 2 was never
evaluated, so the denominator is 3 even when its requested weight is 20.

```python
presence = interactions.temporal_presence(
    [2, 0, 1],
    weights=[2, 1, 20, 1, 1],
    atom_group_indices=[10, 10, 11, 12, 12, 12, 13, 13, 13],
    group_pair=[10, 11],
)
assert presence["evaluated_structure_indices"].tolist() == [0, 1]
assert presence["denominator"] == 3
assert presence["rows"][0]["fraction"] == 2 / 3
assert presence["rows"][0]["observation_counts"] == {0: 1}
```

The summary keeps occurrence counts separate from presence. A structure
contributes its weight once for a group pair even if it contains parallel
observations or several relations for that pair. See
{ref}`Summarizing temporal presence <user-tools-interactions-temporal-presence>`.

## Removing selected data

Use the public removal operation to keep molecular domains and named analyses
aligned. This synthetic example removes atom index 8 and structure index 4:

```python
molsys_trimmed = msm.remove(molsys, selection=[8], structure_indices=[4])
assert msm.get(molsys, n_atoms=True) == 9
assert msm.get(molsys_trimmed, n_atoms=True) == 8
assert molsys_trimmed.interactions["example"].n_interactions == 1
assert molsys_trimmed.interactions["example"].evaluated_structure_indices.tolist() == [0, 1, 3]
assert molsys_trimmed.interactions["example"].query(structure_indices=[1]).n_interactions == 0
```

The default `in_place=False` returns an independent candidate, including for an
empty removal. Observations involving removed participants disappear; source
maps and surviving coverage follow extraction. This is a projection of original
observations, not a fresh calculation over the reduced molecular environment.

For an explicit edit, `msm.remove(molsys, selection=[8], in_place=True)` updates
that system and returns `None`. It prepares all domains and remapped analyses
before publication. Old domain/result references remain historical snapshots;
retrieve the current domains from `molsys`. Client metadata is retained without
automatically remapping its caches. Pass the owning MolSys rather than resizing
an attached Topology or Structures independently. Other forms use the normal
out-of-place route, with `to_form` when needed. See {ref}`Tutorial_Remove`.

For a file or file-handler input, specify `to_form='molsysmt.MolSys'` or a
distinct destination path. This is required even for an empty removal: another
reference to the source file would not be an independent candidate.

## Editing a structure

An atom that had no previous interactions can acquire one after moving. Reset
the evaluated status of the affected structures before a new calculation. Native
`MolSys` coordinate and box setters do this for all attached named analyses,
even for a structure previously evaluated with no observations:

```python
molsys_edited = molsys.copy(deep=False)
previous_view = molsys_edited.interactions["example"].query(structure_indices=[3])
msm.set(molsys_edited, selection=[0], structure_indices=[1],
        coordinates=msm.pyunitwizard.quantity([[[0.1, 0.0, 0.0]]], "nm"))
current = molsys_edited.interactions["example"]
assert current.query(structure_indices=[1]).n_interactions == 0
assert current.query(structure_indices=[1]).to_dict()[
    "evaluated_structure_indices"
].size == 0  # It now needs a calculation.
assert current.query(structure_indices=[3]).n_interactions == 1
assert previous_view.n_interactions == 1

with TemporaryDirectory() as directory:
    filename = str(Path(directory) / "edited.h5msm")
    msm.h5msm.write(molsys_edited, filename)
    restored = msm.h5msm.read(filename).interactions["example"]
    assert restored.evaluated_structure_indices.tolist() == [0, 3]
    assert restored.query(structure_indices=[1]).to_dict()[
        "evaluated_structure_indices"
    ].size == 0
```

Now simulate a recalculation of structure 1 with one synthetic hydrogen bond:

```python
fresh_record = {**records[0], "structure_index": 1,
                "measurements": {"distance": 0.24}}
fresh = msm.Interactions.from_records(
    [fresh_record], n_atoms=9, n_structures=5,
    evaluated_structure_indices=[1], method="example",
    measure_units={"distance": "nm"},
)
updated = current.replace_structures(fresh)
molsys_edited.interactions = {"example": updated}
assert updated.query(structure_indices=[3, 1, 0]).to_dict()[
    "occurrence_indices"
].tolist() == [2, 1, 0]
assert updated.query(atom_indices=[2]).n_interactions == 2
assert previous_view.n_interactions == 1
compacted = updated.compact()
assert compacted.query(structure_indices=[3, 1, 0]).to_dict()[
    "occurrence_indices"
].tolist() == [2, 1, 0]
molsys_edited.interactions = {"example": compacted}
with TemporaryDirectory() as directory:
    filename = str(Path(directory) / "recalculated.h5msm")
    msm.convert(molsys_edited, to_form="file:h5msm", output_filename=filename)
    restored = msm.convert(filename, to_form="molsysmt.MolSys").interactions["example"]
    assert restored.query(structure_indices=[3, 1, 0]).to_dict()[
        "occurrence_indices"
    ].tolist() == [2, 1, 0]
```

`replace_structures` replaces every structure evaluated by the new result, including
structures recalculated with zero observations. It checks axes, source maps, method,
scientific parameters, producer versions, units and atom scope. Execution mode
and block counts may differ; `restored.execution_records` preserves the producing
calculation for each evaluated structure, including empty ones. Recalculation must retain
the original system axes and scope; an extracted structure has different local axes.
The unchanged observation blocks are shared. New occurrence handles belong to
the updated version; old views remain snapshots of the earlier result.
The recipe explicitly attaches `updated.compact()` to release references to
retired row blocks while preserving the updated handles. Release `updated`,
`current` and any older views too if you want their buffers reclaimed. Building
the compacted result requires memory for new columns; unused relation definitions
stay in its catalog. Compaction is optional before saving.

An invalidated analysis can retain evidence labels even after its last
occurrence is removed. Saving and loading preserves that complete catalog,
its original order and numeric codes. Zero occurrences therefore do not imply
an empty evidence-label table. Use the complete `InteractionsDict` payload when
checking persistence fidelity, in addition to querying active observations and
evaluated coverage. The same guarantee applies to standalone `.h5i` files and
to named analyses in full or interaction-only H5MSM.

Structure invalidation shares read-only columns and does not recalculate anything.
Selected queries and HDF5 saving avoid packing the complete surviving analysis.
Saving traverses active blocks in numeric windows and preserves any existing
complete-column cache. Typed dictionary export, pickle and remapping may still
materialize all active rows temporarily. Earlier snapshots can keep shared storage alive.
For attached geometry setters, other direct writes, and recalculation/attachment
rules, see {ref}`Changing coordinates <user-tools-interactions-coordinate-edits>`.

Attaching a separately loaded analysis declares that its local atom and
structure indices correspond to the target system. You are responsible for
that correspondence; matching axis sizes and a `source_id` label do not prove
it. Align reordered axes before attachment using a supported remap or
extraction. The {ref}`association guide <user-tools-interactions-association>`
explains the current checks and limits. The writer is responsible for the
correspondence of system and analyses stored together in H5MSM.

Inspect `stored.software` or a query projection's `"software"` field to
recover the versions that produced the observations. MolSysMT's hydrogen-bond
and disulfide adapters capture their version during calculation; H5MSM preserves
it even when saved or loaded by another version. `{}` means the producer
version was not recorded, as in these manually constructed synthetic records.

`{"molsysmt": "0+unknown"}` instead records an explicit unknown build version
for the imported source. A version string labels a build; edited source also
needs its own commit/change record. See
{ref}`Inspecting the running version <user-foundations-runtime-version>`.

Detector-produced analyses also retain a compact bibliography in
`analysis.parameters["attribution"]`.
Its `"portable"` field can be read by `ackredit.Attribution.from_dict` with
Ackredit >=0.9.0 to render the original result bibliography. The projection
preserves roles and producer context; it does not reconstruct a complete
workflow trace. Workflow capture is a separate application-owned operation.
Older analyses may lack that field. These synthetic records do not acquire
detector references merely by being queried or saved.

Method-reference metadata belongs to the result, including nested fields. Editing
it cannot rewrite the shared method declaration or another analysis. The detached
bibliography remains a separate record of the completed calculation.

H5MSM preserves the original references
and producer versions independently of whether Ackredit is installed when
reading the file. Loading does not credit a new calculation. The synthetic
records in this recipe have no attribution because no scientific detector was
run. See {ref}`Methods and attribution <user-tools-interactions-attribution>`
for method/profile names and optional workflow reporting.
If optional tracking fails, the scientific result and detached bibliography remain
available, including under warnings-as-errors. A failed attribution diagnostic
uses a fallback log carrying its signal code and both error reasons. Inspect that
diagnostic rather than assuming session tracking succeeded. Scientific errors and
unrelated warnings retain their usual behavior.

The synthetic records above show the container without requiring a detector.
For a molecular system with eligible cysteine sulfur atoms, the disulfide
candidate detector can instead return an `Interactions` result with
`output_type="molsysmt.Interactions"`. Attach that result under a name in
`molsys.interactions` before writing H5MSM 1.0. Its geometric S–S candidates
do not assert that a covalent bond exists in the chemical state.

`msm.interactions.hbonds.get_buch_hbonds(...,
output_type="molsysmt.Interactions")` supplies the same workflow for Buch
hydrogen bonds, with donor, hydrogen, and acceptor roles and H-A distances in
nm. Coverage includes evaluated structures with no bonds. A covalently attached
donor hydrogen remains a participant even if the atom selection named only
its donor. The optional result supports automatic roles in one selection or
two disjoint participant universes; it does not yet stream large trajectories.

`msm.interactions.hbonds.get_luzard_chandler_hbonds(...,
output_type="molsysmt.Interactions")` returns the same sparse result contract,
with D-A distance in nm and H-D-A angle in rad. Both D-H and D-A periodic
images use the donor as reference and reproduce the angular calculation.
It preserves empty evaluated structures and the calculation-time software version.

Use {doc}`the interaction result guide <../tools/interactions/result>` for
role, unit, and evaluated atom-scope conventions. The example uses the default
`internal` scope over all nine atoms. For a detector restricted to one selection,
pass its actual `evaluation_mode`, selected atoms, and searched atom universe
to `from_records`. A complete result can be attached to `MolSys`
under an analysis name; extraction remaps its atom and structure indices.
Explore a standalone geometry variant with shared protected coordinate/box
storage, before deciding whether to calculate a new analysis:

```python
variant = molsys.structures.copy(deep=False)
variant.set_coordinates(indices=[3], structure_indices=[3],
    value=msm.pyunitwizard.quantity([[[1., 0., 0.]]], "nm"))
assert msm.pyunitwizard.get_value(
    molsys.structures.get_coordinates(indices=[3], structure_indices=[3]),
    to_unit="nm",
).tolist() == [[[0., 0., 0.]]]
assert msm.pyunitwizard.get_value(
    variant.get_coordinates(indices=[3], structure_indices=[3]),
    to_unit="nm",
).tolist() == [[[1., 0., 0.]]]
```

The variant owns its geometry edits and metadata. Selected getters return
editable output arrays; coordinate/box storage itself is protected. This
standalone `Structures` copy carries no named analyses or topology. Use a
matching molecular system and recalculate appropriate evidence before attaching
analyses to changed geometry. To carry the entire system instead, use
`molsys.copy(deep=False)` and edit through `msm.set` as above: only the copy's
affected structures become unevaluated. `msm.copy(molsys)` uses eager geometry
allocation. See {ref}`MolSys copies <user-foundations-molsys-copying>` and
{ref}`Structures copies <user-foundations-structures-copying>`.

Geometry edits through `msm.set(molsys, coordinates=..., structure_indices=[...])`,
`molsys.structures.set_coordinates(...)` or their box setters automatically
replace affected named results with snapshots
whose edited structures are unevaluated. They remove old observations and preserve
untouched structures and previous query views. This is conservative per-structure
invalidation, even when only one atom moved; it does not calculate new results.
Full `coordinates`/`box` assignments on the attached domain do the same.
For raw/private storage writes, whole-domain replacement or other unobserved
edits, explicitly call `analysis.invalidate_structures([structure_index])` and
replace each affected named result before re-evaluating. Use the owning system's
append/add tools when changing axes. An unevaluated structure differs from one
evaluated with zero observations. A standalone `Structures.copy()` has no owner;
a `MolSys` copy's structure setters invalidate only the copy's analyses.

The synthetic system above demonstrates the automatic boundary:

```python
old_view = molsys.interactions['example'].query(structure_indices=[0])
msm.set(molsys, selection=[2], structure_indices=[0],
        coordinates=msm.pyunitwizard.quantity([[[1, 0, 0]]], 'nm'))
updated = molsys.interactions['example']
assert updated.query(structure_indices=[0]).to_dict()[
    'evaluated_structure_indices'
].size == 0
assert updated.query(structure_indices=[1]).to_dict()[
    'evaluated_structure_indices'
].tolist() == [1]
assert updated.query(structure_indices=[3]).n_interactions == 1
assert old_view.n_interactions == 1
```

Chemical-state assignments have a wider scope. Changing a formal charge or
aromaticity through `msm.set(molsys, ...)` invalidates every covered structure
in every named analysis. Replacing `molsys.chemical_states` does the same.
The library does not infer which methods depend on the edited assignment.
Changing `structure_chemical_state_index` instead invalidates only the selected
structures. Other structures keep their resolved states, including an implicit
single state. Bond identifiers and empty selections preserve analyses.

The records in this recipe remain synthetic; this charge edit illustrates
invalidation without assigning a scientific interpretation to those records:

```python
previous_ring_view = molsys.interactions['example'].query(structure_indices=[3])
msm.set(molsys, element='atom', selection=[0], formal_charge=0)
assert molsys.interactions['example'].evaluated_structure_indices.size == 0
assert molsys.interactions['example'].n_interactions == 0
assert previous_ring_view.n_interactions == 1
```

Chemical-state edits on `molsys.chemical_states` notify the owning system,
including native bond addition/removal and full `bonds` replacement. Topology
has no chemical setters or bond table. A standalone ChemicalStates copy is
detached from the owner. If your client subclasses `MolSys`, `Topology` or
`ChemicalStates`, it can inherit the native constructor and use ordinary validated
count arguments. Copying preserves supported subclass attributes without calling
that constructor again; the subclass still needs its own form integration if it
introduces a distinct molecular-system form. Owner detachment also works when
the link is stored in a subclass slot. Slots declared by different classes
retain their separate values and aliases. Repeated references to canonical
tables follow the shared deepcopy memo; arbitrary mutable table-cell data and
pandas metadata retain pandas' own copy rules. Appending a state through
`molsys.chemical_states.append_state()` also makes every analysis unevaluated.
Explicit structure-to-state assignments stay unchanged; with multiple states,
structures without an explicit assignment resolve to unknown. Existing state
records and coordinates are not copied. Appending preparation history preserves
analyses because it only archives evidence. Other private collection changes,
whole topology replacement, mechanics changes and raw table/array writes need
explicit owner invalidation. Use
`analysis.invalidate_structures(...)` to replace each affected named result
before calculating new evidence.

An observed proximity is separate from the chemical state's covalent graph.
For example, explicitly adding a covalent bond changes the `ChemicalStates`
domain without changing the stable inventory or molecule membership:

```python
from molsysmt.native import MolSys

molsys = MolSys(n_atoms=2)
molsys.structures = Structures(
    coordinates=msm.pyunitwizard.quantity(np.zeros((1, 2, 3)), 'nm')
)
empty_analysis = msm.Interactions.from_records(
    [], n_atoms=2, n_structures=1, evaluated_structure_indices=[0],
    method='synthetic_empty_example',
)
molsys.interactions = {'before_bond_edit': empty_analysis}
old_coverage = molsys.interactions['before_bond_edit']
chemical_snapshot = molsys.chemical_states.copy()
molsys.chemical_states.add_bonds([[0, 1]])
bonds = molsys.chemical_states.get_bonds()
assert bonds[["atom1_index", "atom2_index"]].values.tolist() == [[0, 1]]
after_bond_edit = molsys.interactions['before_bond_edit']
assert after_bond_edit.evaluated_structure_indices.size == 0
assert old_coverage.evaluated_structure_indices.tolist() == [0]
assert chemical_snapshot.get(n_bonds=True) == 0
assert molsys.topology.n_atoms == 2
assert not hasattr(molsys.topology, "bonds")
```

## Consuming results in MolSysViewer

Classic Buch and Luzar–Chandler detectors accept supplied donor anchors or
covalent donor-H rows for their default tuple outputs. Their optional sparse
output still requires automatic role recognition. Do not flatten pair arrays
or pass a tuple as an analysis: choose the detector's documented output before
attaching it under a name. See {ref}`Tutorial_Get_buch_hbonds` and
{ref}`Tutorial_Get_luzard_chandler_hbonds` for the supplied-role contracts.

For pi-pi and cation-pi detection, external atom-selection syntax such as MDTraj
supports `chemical_state="reference"` or `None`. Use numeric atom selections or
native syntax with explicit chemical-state indices or structure-assigned states.
Calculation selections retain whole participants; queries on the resulting
analysis continue to use atom and structure indices. See
{ref}`Tutorial_Get_pi_pi_interactions` and {ref}`Tutorial_Get_cation_pi_interactions`.

MolSysViewer consumes named `Interactions` analyses through its native backend
and `view.interactions` API; no MolSysMT addon needs to be enabled. Keep an
analysis associated with the correct molecular system and its declared index
maps before displaying it. For persistence, use the documented public H5MSM 1.0
conversion paths. MolSysViewer owns canvas rendering and saved scene/session
state; these are separate from the scientific analysis stored by MolSysMT.

Torsion edits follow the same publication rule: finite requests with valid
quartets and explicit block pools publish through the coordinate setter.
Nonfinite or invalid requests leave both geometry and interaction coverage
unchanged. Successful edits invalidate analyses only on the edited structures,
including evaluated-empty coverage. The executable examples in
{ref}`Tutorial_Set_dihedral_angles` and {ref}`Tutorial_Shift_dihedral_angles`
show an explicit block and rejection before publication.

(cookbook-verify-interactions)=
## Distinguish a changed threshold from a changed structure

Build a two-ion control with one observation at 0.30 nm. Here the
analysis, source and model share the same order. For a subset or
permutation, use the actual {ref}`source maps <user-tools-saved-observations>`.

```python
import molsysmt as msm
from molsysmt.native import MolSys
model = MolSys(n_atoms=2)
model.topology.atoms["atom_type"] = ["Na", "Cl"]
msm.set(model, element="atom", formal_charge=[1, -1])
xyz = [[[0., 0., 0.], [0.30, 0., 0.]]]
model.structures.append(coordinates=msm.pyunitwizard.quantity(xyz, "nm"))
result = msm.interactions.ionic.get_ionic_interactions(
    model, "0.4 nm", pbc=False, assume_complete_connectivity=True,
)
page = result.to_page(limit=1)

maps = dict(atom_map={0: 0, 1: 1}, structure_map={0: 0}, chemical_state_index=0)
criteria = msm.interactions.check_declared_limits(page)
replay = msm.interactions.check_stored_geometry(model, page, **maps)
assert criteria["status"] == replay["status"] == "consistent"
assert replay["rows"][0]["minimum_pair"]["source_atom_indices"] == [0, 1]

moved = msm.copy(model)
msm.set(moved, coordinates=msm.pyunitwizard.quantity([[[0., 0., 0.], [0.32, 0., 0.]]], "nm"))
stale = msm.interactions.check_stored_geometry(moved, page, **maps)
assert stale["status"] == "mismatch"
assert abs(stale["rows"][0]["residuals"]["distance"] - 0.02) < 1e-12

changed = result.to_page(limit=1)
changed["parameters"]["distance_threshold"]["value"] = 0.2
assert msm.interactions.check_declared_limits(changed)["status"] == "contradiction"
assert msm.interactions.check_stored_geometry(model, changed, **maps)["status"] == "consistent"
```

Both structures meet the initial 0.40 nm distance limit. Only the first
reproduces the stored distance. Tightening the declaration on a fresh page
leaves that geometry unchanged. Occurrence indices let you refer both
findings back to the saved analysis.
