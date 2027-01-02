# Native query contract

**Role:** normative implementation and public-contract guidance.
**Tracking:** uibcdf/molsysmt#128; boundary repair uibcdf/molsysmt#391;
nullable selected counts uibcdf/molsysmt#392.

## Public entry points

Resident `MolSys`, `Topology`, `Structures`, `ChemicalStates`, `Interactions`
and `MolSysBuilder` inherit `get()` and `info()` from
`molsysmt/native/queries.py`. These methods use the basic-tool attribute
catalogue, argument semantics, quantity policy and output assembly.

The receiver supplies the free functions' `molecular_system` argument. Preserve
the existing MolSys/Builder positional order:

```python
get(element='system', selection='all', structure_indices='all', mask=None,
    syntax='MolSysMT', get_missing_bonds=True, output_type='values',
    skip_digestion=False, *, chemical_state='reference', **kwargs)

info(element='system', selection='all', syntax='MolSysMT', skip_digestion=False,
     *, mask=None, structure_indices='all', output_type='styler')
```

Using named options gives the same experience as `basic.get`/`basic.info`.
Unlike the free functions, `chemical_state` in native `get` and
`structure_indices`/`output_type` in native `info` are keyword-only. Do not
reinterpret old positional syntax/skip arguments as structure/output options.

`get` delivers one value, an ordered list of values or a requested attribute
dictionary. `info` delivers a Styler by default, a DataFrame or dictionary
records. Unsupported/absent attributes follow the basic query contract; no
additional hierarchy or chemical assignment is invented. A partial MolSys
does not require topology for a system summary.

With explicit `structure_indices`, the count must agree with the selected
coordinate rows in both single and joint queries. An empty list selects zero
rows and repeated indices contribute once per occurrence. Keep a missing
structure axis distinct from an empty one. A MolSys retains its source count
as metadata when `structure_indices=None` suppresses structural values.
Use `"all"` for the total across forms. See the
[selection regressions](../tests/basic/get/test_selection_structure_scope.py)
for [#775](https://git.uibcdf.org/MolI/molsysmt/issues/775).

Native equality and membership on element ID fields match exact strings.
An integer operand denotes its decimal spelling, including inside a list
or a bound variable. Ordering against an integer uses a temporary numeric
view of integer-like labels. Preserve the original labels for any other
predicate in the same expression. Keep index operands positional.
See the [ID regression](../tests/basic/select/test_identifier_membership.py).

A structure ID labels a source row. Queries for `structure_id` through
`msm.get` preserve the selected order, repeated positions, leading zeros
and missing labels. Present IDs are strings there. Native storage and
the structures iterator can retain integer trajectory steps for export.
A partial edit must preserve untouched labels and allow longer text
without truncation. See the [187L regression](../tests/form/molsysmt_Structures/test_selected_structure_ids.py).

## Atom memberships

Read group, chain, molecule and entity positions from the stable inventory.
Read component positions and names from the selected chemical state.
Preserve missing parents as `None`, the original order and repetitions
in a selection, and the Python scalar types of list entries. Bulk reads
and individual attributes must agree. The [projection tests](../tests/basic/get/test_atom_projections.py)
exercise both the native and universal interfaces, including a change of state.

## Components by group

For a MolSys, resolve the stable group members and read their known
component positions in the selected chemical state. Count each position
once per group. Return None, one scalar or a list in ascending component
order for zero, one or several known rows, respectively. Project labels
in that order, including repeated or missing labels. An empty group
retains its position and a zero count. A positive count alone cannot
establish complete membership.

When assigning a label through groups, expand each value to its member
atoms and stage all assignments for that field with ChemicalStates.
One component shared by several groups can only receive one label.
Reject unknown membership, empty groups or conflicting labels before
publishing the field. Assignments to `component_index` edit atom membership
itself and may clear it. See the [group controls](../tests/form/molsysmt_MolSys/test_component_assignments.py).

## Joining components with stable inventories

Use the source positions for every row. Project the atoms of each source
row to known target positions, deduplicate those positions and only then
resolve their labels. Never derive component order from the first atom
of each component. A label can be null or repeated.

- Chains, molecules and entities each return a list of component positions
  or labels per parent. A vacant parent gives an empty list and count zero.
- From a component, atom and group fields retain lists. A single molecule,
  entity or chain gives a scalar. Zero or several parents give lists.
- Molecule and entity totals count distinct rows across selected components.
  Protein, peptide, DNA, RNA and polysaccharide totals use the corresponding
  stable molecules. Group and chain counts are per component. Lipid and small
  molecule counts use distinct molecules per component. Unclassified groups
  do not contribute to a count for a specific group type.

Topology owns direct atom-to-molecule membership even in the absence of
groups. MolSysBuilder delegates stable getters to Topology and joins them
with the current chemical state through its query view. See the
[staging controls](../tests/form/molsysmt_MolSysBuilder/test_cross_domain_access.py)
and the [Topology boundary](../tests/form/molsysmt_Topology/test_chemical_state_attributes.py).

## Incident and internal bonds

Read parent membership from the native owner and pairs from the selected
chemical state. For groups, components, molecules, entities and chains, each
`bond_index` row contains the incident edges in stored order. The
`inner_bond_index` row contains only edges with both endpoints in that
parent. Counts, endpoint lists and pairs must refer to the same edges.
Repeated or empty selections preserve their rows. Crossing edges do not
become internal merely because both parents occur in the request.
An explicit state leaves the reference index unchanged.

ChemicalStates and ChemicalStatesDict project stored edges on their own
component memberships. `bond_index`, `bond_order`, `bond_type` and
`bonded_atom_pairs` preserve the same incident edge order. Use
`inner_bonded_atom_pairs` for the internal pairs. Each component keeps
its row even when no atoms belong to it. An unassigned endpoint does
not add a component. `bonded_atoms` gives a neighbor list per atom, a
sorted set of incident endpoints per component or a sorted set of
participants over the system. [Both forms](../tests/form/molsysmt_ChemicalStates/test_inventory.py)
use their own stored state. A stable parent query needs explicit
Topology context in a MolSys.

For [selection on typed chemical columns](../tests/form/molsysmt_ChemicalStatesDict/test_queries.py),
read the requested fields in the selected state and retain its original
bond positions. A stable atom label can be supplied by a matching Topology.
Projecting atom matches to bonds keeps edges with both endpoints selected.
An available graph can yield zero matches. A missing graph cannot supply
bond or component positions, even if the atom predicate has no matches.
Quoted labels and bound variable names in comparisons do not request
chemical columns.

MolSysBuilder reads the same fields using its borrowed query view. It
does not finalize the system or reconstruct component membership while
reading. A builder with no stored components returns empty component
rows even when its construction result contains reconstructed components.
Compare the same membership before testing parity. See the
[engine comparison](forms_and_conversions.md#bond-queries-on-resident-topologies).

## Validation ownership

Each native public method has an ArgDigest boundary and SMonitor signal. The
native decorator's local registry reuses existing value digesters with their
basic query semantic context. It does not copy their rules or weaken their
attribute-flag validation. Alias tables share the plain declaration provider
behind `get_argument_aliases()` and keyword admission reuses the canonical
attribute domain. Declaration bootstrap reads the shared internal catalog
without importing decorated public helpers: loading a normalization module
first must not cache a partially initialized alias registry. Public catalog
paths retain the same mutable collections and builder entry point; no second
attribute store, consumer preload or registry-clear workaround is introduced.

Native wildcard registrations belong only to those methods' decorator plans;
they do not broaden other APIs' aliases or keyword domains. Inherited native
methods retain their contract under a subclass's runtime caller. The native
MolSys, Topology and ChemicalStates constructors declare their value context
through `native_constructor`, so inherited constructors retain their existing
count rules even in another module. That decorator context is not an admitted
public argument and does not bypass digestion. It does not change ArgDigest's
normalization or function-contract lookup. ArgDigest 0.17.0 provides explicit
contract ownership under
[uibcdf/argdigest#37](https://github.com/uibcdf/argdigest/issues/37).
MolSysMT retains its current context and dependency floor: fixing an owner also
changes alias, standardizer and function/domain lookup, and some assembled
mixins deliberately need runtime ownership. The
[consumer receiving study](archive/resolved_proposals/argdigest_0_17_receiving.md)
records the tested alternatives and completed clean installed public 0.17.1
receiving under uibcdf/molsysmt#428. No global definition-owner policy is enabled.

Private execution/provider helpers are undecorated. Trusted provider calls
receive normalized options, selected indices validated against the available
axis and catalogued attribute flags. `skip_digestion=True` remains reserved for
values already satisfying that complete callee contract. No value-passport or
permanently validated mutable-object state is introduced.

Scalar mechanics attribute requests are Boolean flags, not physical parameter
values. True reads the stored setting, False omits it and an absent setting
returns None. Stored Boolean settings are still returned as data. Native MolSys
and basic queries share this rule through the existing value-contract registry.
Reading does not supply engine defaults, certify support or credit execution.

## Selection and counts on foreign inventories

Use the [OpenMM hierarchy controls](../tests/form/test_openmm_inventory_projections.py)
for Topology, Modeller, Simulation and PDBFixer. Derive component,
molecule and entity labels on the complete inventory, then gather the
requested occurrences. Equal display names can belong to distinct
entities. A source chain ID remains distinct from an absent chain name,
including in a grouped query. Check single fields, grouped requests
and iterator chunks on all six element axes.

An explicitly disabled bond search on an edge-free inventory also
applies to the selection expression. Asking for an absent field in
the same call must leave that choice intact. A Simulation label query
requires no Context read. A request for coordinates uses one snapshot.
Settings such as temperature still come from the integrator.
OpenMM atom queries keep one aggregate bond count per selection,
including an empty selection. A joint request for component indices
must preserve that result shape.

[Masked group and chain selection](../tests/basic/select/test_masked_inventory.py)
can share a single unfiltered inventory across two ordinary MolSysMT
expressions. Project the matching atoms from each expression onto the
requested axis before intersecting. The two matching atoms need not
be the same. For resident MDTraj and OpenMM topologies and MDTraj
trajectories, use the provider's group and chain positions. For a local
CIF or BinaryCIF file, use the inventory of the same decoded block
throughout the call. Never reuse that inventory across calls. Spatial,
bond-neighbour and explicit element expressions retain their own paths.

For [coordinate-only atom counts](../tests/form/test_mdtraj_coordinate_streams.py),
derive the count from the validated atom selection when a provider
declares a system count and has no more specific atom getter. An empty
selection has zero positions. Repeated positions count separately.
The complete atom axis uses the provider's count. DCD source positions
can label a native conversion without supplying stored structure IDs.
For DCD and XTC paths and MDTraj readers, TRR and H5MD, the declared
`atom_index` uses the same source axis. A request for all positions
uses the count. Explicit selections return the validated indices,
including repeats. The structure axis follows the same rule. The
stored step label, when available, remains a separate field.

For [MDTraj, OpenMM and MDAnalysis nucleotide counts and labels](../tests/form/test_provider_nucleotide_counts.py),
compute entity membership before slicing the complete inventory.
For an AtomGroup the inventory consists of the retained parent atoms.
The shared MDTraj and OpenMM projection gathers identifiers, names
and entity classifications from the complete native inventory.
At entity level the chain labels are lists, even for one chain.
The [two-chain water control](../tests/form/mdtraj_Topology/test_inventory_values.py)
checks `n_chains` per entity and the distinct total on the same selection.
A crossing bond can join atoms from two molecules in one component.
The [crossing control](../tests/form/test_parent_bond_queries.py) checks
stable molecule and entity memberships and the separate graph positions.
Chain counts follow each selected component. Molecule and entity counts
use the union of parents over the selected components.
Group or atom nucleotide queries return one aggregate count. Component, molecule, chain
and entity queries return a count per occurrence. Preserve empty
selections, order and repetitions through joint queries and iterator
chunks. The count is derived and has no independent setter.

## Shared execution

`basic.get._get` and `basic.info._info` contain shared internal execution and
table assembly. The general public functions supply universal discovery,
complementary-form search and conversion pipes. Native methods supply a known
single-domain provider instead:

- Resolve the adapter for the known native class without `get_form`.
- Use that adapter's existing attribute availability and specific getters;
  avoid general `where_is_attribute` searches and conversion pipes.
- Validate explicit axes with the shared index validators and native counts.
- Reuse attribute grouping, derivations, ID/scalar normalization and quantity
  standardization from the common executor.
- Share `info` columns and presentation, including evaluated structure scope.

Output assembly returns exact built-in scalars directly when the attribute is
outside the canonical physical-unit wrapping table. Such values cannot be
quantity-backend objects. Physical fields retain wrapping/standardization, and
custom numeric subclasses and array/quantity containers retain the ordinary
quantity inspection path. This avoids emitting quantity-probe misses for plain
counts without changing the unit policy or weakening a public boundary.

Native methods do not call the decorated universal `get`/`info`. Specific form
providers remain reused; this is not a rewrite of every attribute getter or
native table. There is no persistent cache of mutable values/counts and no
whole-system copy/build just to locate an attribute. Explicit indices retain
order/repetitions; mask intersections retain existing sorted-unique semantics.

When reading a parent on an atom axis, keep every requested position.
A missing membership returns `None` in that row. An absent group table
leaves the entire group label field unavailable. When selecting parents
from atom matches, discard unknown parents before deduplication.

When selecting atoms by molecule or entity, the [column expansion](../molsysmt/_private/topology_expansion.py)
uses the [same membership](../molsysmt/native/_atom_molecules.py) as
native getters. Only grouped atoms inherit their group's molecule.
Independent declarations cover atoms without groups. An absent group
table cannot erase those assignments. Preserve atom order and keep an
unknown molecule out of index matches. See the [mixed inventory](../tests/_private/test_topology_expansion.py)
and [file controls](../tests/form/file_h5msm/test_selected_hierarchy.py).

[Selected type counts](../tests/form/molsysmt_MolSys/test_group_type_counts.py)
on MolSys delegate to Topology. For an ordinary atom inventory on the
group axis, group-type counts include repeated group rows. Counts of
proteins, peptides, DNA, RNA and polysaccharides use distinct known
molecules. A group-only inventory or explicit chain-to-group hierarchy
keeps one count per requested group. Preserve this distinction when
comparing forms.

Group-level chain attributes follow the queried group axis. An all-groups
query follows native group indices even after an atom permutation. A group
with several chains reports its memberships in chain-index order, and a group
with no known chain reports `None` for chain attributes and zero chains.
These conventions also apply when the group axis is read from H5MSM.
[Regression and consumer context](https://git.uibcdf.org/MolI/molsysmt/issues/663).

## Supported domains

| Object | Current molecular query scope |
| --- | --- |
| MolSys | Its supported topology, chemical-state, structure and mechanics attributes; available partial domains and declared axes. |
| Topology | Stable atom inventory and represented group/molecule/entity/chain memberships; no bond/component/state facade. |
| Structures | Supported structural attributes and axis counts. Specialized `get_coordinates`, `get_box`, `get_time` and other existing getters remain available. |
| ChemicalStates | Selected-state atom/bond/component indices, counts, nullable assignments and declarations; collection-wide state inventory and reference. Specialized bonds/history access remains available. |
| Interactions | Current adapter metadata: declared atom and structure domains. `query`, `between_selections` and `to_page` remain the occurrence/coverage/measurement API. |
| MolSysBuilder | Its declared editable domains; no `build()` or finalization is required. |

Chemical-state resolution belongs to ChemicalStates, including standalone typed
dictionary collections. MolSys adds explicit structure/state associations. Pure
Topology cannot resolve chemistry through an owner. Invalid/ambiguous state
selection fails without reference mutation. Basic queries can join explicitly
composed native Topology/ChemicalStates domains without copying their payloads or
rebinding owners; shared axis cardinality is validated before querying.

`attribute.bonds_are_required_to_get_attribute` describes graph prerequisites,
not missing-inventory reconstruction in a foreign form. Stable atom/group/chain/
molecule/entity fields and counts do not require bonds when queried from stable
axes. Bond/component attributes and queries sourced from either state-local axis
still require its graph. General get/selection planning must not request bond
inference solely for stable molecule or entity membership. Stored molecule
membership must not be recomputed from later chemical components.

## Selection boundaries

Native group-to-chain queries return all known user-declared memberships
and preserve ambiguity. A known atom chain index pointing outside the chain
table raises `StructuralInconsistencyError`, including during peptide candidate
discovery. Connectivity is stored independently in each chemical state.

All/unrestricted and flat explicit index queries use the native provider's
direct selection path. Boolean masks use shared mask validation; numeric
intersections preserve existing selection semantics. Expression languages,
nested selections and expression masks retain `basic.select` and its existing
parser/providers. These cases are supported fallbacks, not claimed to eliminate
universal dispatch throughout an expression evaluation.

The requested structure scope is passed to every summary acquisition and
recursive expression-mask selection. Selected hierarchy counts exclude missing
parents and deduplicate only declared memberships; full-system counts retain
the complete declared inventories, including rows without known members. Reading
`n_molecules`, `n_entities` or an `info()` summary never reconstructs native
parent tables, clears dirty flags or replaces stored labels. Missing scalar
parent links propagate as `None` through atom/group/molecule queries for parent
indices, IDs, names and types; explicit index order and repetitions survive.
An entity query returns one list of children per requested entity, even when
a reassignment leaves an entity empty. A group-free molecule still belongs to
its declared entity. Absent chains give empty lists and a zero count. See the
[entity order controls](../tests/form/molsysmt_Topology/test_atom_membership_order.py).
Reconstruction is a separate explicit operation. This contract describes resident
native inventories, not foreign-form or dictionary finalization.
Typed counts retain their existing group
or molecule type definitions. No missing group is labelled a small molecule.

Standalone Structures atom counts use native observable alignment, including
velocity/B-factor/occupancy-only payloads. Time/box-only containers have the
existing native zero atom count; time does not infer atoms. MolSys retains its
separate partial-domain rules for an undeclared atom axis. Shape-only `repr`
remains distinct from this validating data query.

## Declarative dictionary queries

`TopologyDict` and `MolSysDict` continue to use `msm.get()` and `msm.info()`;
they do not acquire the resident instance methods. Their topological adapters
read these values without copying or finalizing a native object:

- `n_atoms` from the system or an atom selection;
- `atom_index` from atoms;
- `atom_id`, `atom_name` and `atom_type` from atoms when the requested fields
  are already stored strings.

Flat atom selections preserve order/repetitions and basic-tool index/mask
validation. Lists returned for stored labels are detached. There is no cache:
later dictionary edits are observed. These queries read the requested inventory;
they do not validate unrelated hierarchy, chemistry or coordinate payloads.

Missing or non-string atom fields retain the converter's normalization,
defaults and element inference. Nested selections retain the existing native
route. Other topological getters and complete `info` summaries still use the
declared conversion pipes. In particular, group, chain, molecule and entity
counts cannot generally be replaced by serialized list lengths: finalization
can supply missing memberships or infer parents.

The private form probe `_can_get_without_conversion` allows the shared basic
executor to bypass a bulk pipe only when every requested field has a direct
route for the actual selected indices. Unsupported/mixed queries keep ordinary
piping, including complementary forms. Do not set the general pipe metadata to
`None` merely because a subset of getters becomes direct.

Writers use schema 0.2 and readers retain 0.1. The bounded stored-atom route
applies to both interpretations; other queries use their supported native
conversion route. MolSysDict 0.2 retains independently optional chemistry,
structures, named analyses and explicit associations. Explicit state requests
decode the independent owner before resolving it; this path is not advertised
as a bounded chemical-column query. Full decoding validates schema/typed fields
and refuses unrepresented metadata and extensions.

### Editing declarations and traversing them

For standalone MolSysDict 0.2 and TopologyDict 0.2/0.3, `msm.set`
decodes a private native owner before chemical-state resolution. It
publishes an encoded replacement only after the entire edit succeeds.
Refuse legacy dictionary edits and unsupported mechanical assignments.
A path to a modular H5MSM file cannot supply a writable chemical state
through an implicit read. Load the native system and save explicitly.

StructuresDict edits publish one series at a time. Preserve stored units
and promote numeric arrays when a partial write needs fractional values.
Allocate unknown occupancy and B factors for unmeasured sites. The typed
B-factor record uses binary encoding when missing observations require it.
Coordinates, velocities, occupancy and B factors can each establish the
atom axis. Time and box alone establish only the structure axis.

An element's own index can confirm its existing positions in selection
order. Changing a row label uses its ID. At group level, chain and
component assignments expand a scalar or aligned values to the atoms of
distinct nonempty groups, then use the existing atom-level membership
checks. Changing chain membership never requires bond connectivity.
A component assignment targets the selected chemical state and leaves
stable molecules independent.

Keep independently returned dictionary chunks and check them after
exhaustion. The [access tests](../tests/basic/test_declarative_access.py)
exercise ordered, repeated, empty and strided selections, file replacement
and grouped structural queries. Check [the four operations](forms_and_conversions.md#four-checks-per-form)
for every additional provider.

## Evidence and remaining scope

The semantic and mechanism guards live in
`tests/native/test_native_queries.py`. They assert independently expected
counts, hierarchy links, coordinates, units and errors, and prohibit universal
discovery/conversion for claimed direct cases. Existing basic/native/interaction
tests protect general delivery and sparse result behavior.

The dated performance study and reproducer are maintained in
[the #128 record](pending_proposals/native_query_shortcuts.md) and
`benchmarks/native_queries.py`. Compare fully validated routes; narrower
property/trusted-adapter costs are not equivalent native-query speedups.

Dictionary forms, file handlers, ViewerJSON, Simulation and experimental
MolecularMechanics do not acquire these instance methods. Direct dictionary
reads beyond the bounded atom inventory and specialized disk access remain
pending study scope. Stored-atom query and fallback guards live in
`tests/form/molsysmt_TopologyDict/test_direct_queries.py` for both dictionary forms.
No new dependency, numerical method, Rust kernel or persistence format is added.
