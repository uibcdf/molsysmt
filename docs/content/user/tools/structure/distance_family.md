(user-tools-distance-family)=
# Distances and neighborhoods

*Keeping endpoint coordinates, weights and indices aligned.*

These tools share an endpoint model. Every atom index addresses its own source;
every selected structure in the first list pairs with the structure at the same
position in the second list. Repeated and nonconsecutive indices retain that
order. There is no implicit broadcast: repeat a structure index explicitly to
reuse it. A supplied second molecular system remains independent even when its
selection and structure arguments are omitted.

| Tool | Observable | Index convention |
| :--- | :--- | :--- |
| {func}`molsysmt.structure.get_distances` | Cartesian matrix or corresponding pair distances | Requested atom/selection labels and both structure axes |
| {func}`molsysmt.structure.get_minimum_distances` | Minimum over the selected reduction axes | Local positions in the reduced population(s) |
| {func}`molsysmt.structure.get_maximum_distances` | Maximum over the selected reduction axes | Local positions in the reduced population(s) |
| {func}`molsysmt.structure.get_neighbors` | Nearest count or inclusive distance cutoff | Local target positions; optional labeled pairs or flat CSR |
| {func}`molsysmt.structure.get_group_contacts` | Counts and minimum distances between distinct groups | Source group and atom indices for each structure |
| {func}`molsysmt.structure.get_contacts` | Inclusive boolean distance cutoff | Matrix positions or labeled contacting pairs |

## Independent endpoints

`weights` and `weights_2` belong to their respective centers. Numeric weights are
finite nonnegative vectors with a positive sum for every group; zero individual
weights are valid. `weights='masses'` reads masses through the chemical-property
owner. Nested selections define multiple centers, with per-group weights also
accepted. Weights on raw atom endpoints reject rather than being ignored.

```python
import numpy as np
import molsysmt as msm
from molsysmt.native import Structures
puw = msm.pyunitwizard
xyz = np.array([[[0., 0., 0.], [1., 0., 0.], [4., 0., 0.]]])
molsys = Structures(coordinates=puw.quantity(xyz, 'nm'))
indices, values = msm.structure.get_minimum_distances(molsys,
    selection=[0, 1], selection_2=[1, 2], center_of_atoms=True,
    center_of_atoms_2=True, weights=[1., 1.], weights_2=[1., 3.], pbc=False)
np.testing.assert_allclose(puw.get_value(values, to_unit='nm'), [2.75])
```

Entity flags on extrema choose reduction axes; they do not define groups.
Both flags reduce globally, returning a local index pair per structure. Keeping
one population returns one extremum per member of that population and the local
index into the reduced population. Paired distances require both flags. Extrema
choose the first tied local occurrence in row-major order and reject empty
populations. Empty distance matrices retain their declared shape and dtype.

## Neighbor identity and contacts

An implicit self-neighbor search without a second endpoint definition excludes physical self identity. Distinct atoms
at identical coordinates remain neighbors. Repeated self-selection entries do
not turn the same physical atom into its own neighbor. Explicit second selections, center definitions
or structure lists are independent endpoints; their zero-distance entries remain
eligible. An explicitly supplied second system is always independent.

Neighbors sort by distance, breaking ties by local target position. Counts can
be zero and must fit every query's available targets. Cutoffs are finite,
nonnegative scalar lengths and include equality. Empty query/target populations
have defined empty outputs. Pair filters need compatible identities within one
source. `sorted=True` sorts pair rows without exchanging query and target roles.

Contact matrices include the diagonal in an implicit same-structure self map;
its pair output retains the strict upper triangle. When endpoint structures are
explicitly different, pair output retains all directed entries. Resolved atom
indices are used even when selections are expressions. `get_contacts` has no
second-system argument; do not treat another structure index as another system.

Use `output_indices="group"` with `output_type="pairs"` or `"sorted pairs"`
to project contacting atoms onto the input system's group indices. Each
compared structure gets its own list of unique pairs. Explicit endpoints
preserve their order. In an implicit self comparison the smaller group
index comes first, and a group can contact itself through a retained atom pair.
An unassigned atom contributes no group pair. `"pairs"` follows first-contact
order, while `"sorted pairs"` sorts by group index. The projection requires atom
endpoints and uses the atom cutoff directly.

## Contacts between groups

The detailed report from `get_group_contacts` is experimental.
To find the closest atoms **for each contacting group pair**, call
{func}`molsysmt.structure.get_group_contacts`. The search includes distances
equal to the cutoff. Each structure gives one row per distinct pair of
different groups. Within a population the smaller group index comes first
and every atom pair counts once. With two selections the first column
belongs to the first selection. If both selections contain both atoms,
the two directions count separately. Duplicate indices within a selection
count once. Check `unassigned_atom_indices` on sides A and B to see which
atoms lacked a group and were excluded.

```python
import molsysmt as msm

molsys = msm.build.build_peptide("AlaValPro", engine="MolSysMT")
options = dict(selection=[0], selection_2=[10, 11, 12], threshold="10 nm", pbc=False)
report = msm.structure.get_group_contacts(molsys, **options, include_atom_pairs=True)
row = report["structures"][0]
assert row["group_pairs"].tolist() == [[0, 1]]
assert row["counts"].tolist() == [3]
start, stop = row["atom_pair_offsets"][:2]
contributors = row["atom_pairs"][start:stop]
assert contributors[0].tolist() == row["minimum_atom_pairs"][0].tolist()
```

The deliberately wide cutoff includes all three target atoms. Group pairs
sort by source indices. Within each pair the shortest distance comes first,
with exact ties resolved by the two source atom indices in column order.
The optional offsets delimit all contributors. The search keeps a sparse
neighbor list for one structure at a time and retains the requested results.
An empty structure row has pair arrays of shape `(0, 2)`, empty counts and
distances, and optional offsets `[0]`.

For just the group pairs and their minimum distances, use
{func}`molsysmt.structure.get_neighbors` with `output_type="pairs"` and
`output_indices="group"`. This mode uses the same reduction, including
lexicographic order, for a threshold on atom selections in one system
and a common structure axis. Centers, weights, pair filters and fixed
neighbor counts are outside this mode. The binary projection in
`get_contacts` can also include contacts within the same group.

## Units and periodicity

Lengths use PyUnitWizard's active presentation policy; nm, angstrom and pm inputs
are compared by physical magnitude. The primary system supplies the periodic
box. Missing boxes use the existing vacuum fallback. Supplied periodic boxes must
be finite and nonsingular; orthogonal and supported triclinic geometry use MIC.
Centers are calculated from the supplied positions. Make a compound participant
whole through the periodic tools when its wrapped coordinates span images.
See {ref}`user-foundations-governance-quantities-and-units`.

## Formats and memory

Dictionary distances retain positional structure pairs, including repeated primary
indices with different secondary indices. Center dictionaries require selection
keys; group/atom-label combinations without a meaningful representation reject.
Paired ndarray metadata and neighbor structure-label output remain unsupported.
CSR neighbors cover flat-atom threshold searches using the cell-list route;
unsupported combinations raise explicitly.

Flat single-system distances support eager, automatic and forced chunked
execution. Centers, explicit atom pairs and two-system calculations retain their
eager route even with a force request. Oversized distance matrices can return a
`PersistentResultHandle` magnitude: read it by blocks and call `cleanup()`.
Dictionary output does not support this disk-backed result. Extrema, neighbors
and CPU contacts retire their internally created disk distance intermediates.

Contacts return a resident boolean map, including when pair lists are requested.
Their coordinate preparation for accelerated dispatch also uses RAM; the map
budget is not a process-RSS cap or an out-of-core guarantee. The cell-list and
scalar routes are tested independently against numerical references. Actual GPU
kernels require separate device qualification; a GPU-selector fallback to CPU
does not qualify GPU computation.

See {doc}`../../cookbook/comparing_coordinate_endpoints` for a complete workflow.

(Tutorial_Ensemble_Geometry)=
## Ensemble distances and directions

For an ordered list of atom pairs, keep the structure axis until you have
decided what counts as an observation. These experimental operations
retain source indices. Repeated structures contribute repeatedly.

```python
import molsysmt as msm
import matplotlib.pyplot as plt

m = msm.build.build_peptide("AlaValPro", engine="MolSysMT")
links = msm.chemical_states.get_peptide_links(m, max_separation=2)
pairs = links["atom_pairs"]
distances = msm.structure.get_distance_statistics(m, pairs, pairs=True, pbc=False)
nh = msm.structure.get_backbone_nh_directions(m, pbc=False)
order = msm.structure.get_orientational_order(m, pairs, aligned=True, pbc=False)
fig, axes = plt.subplots(1, 2)
axes[0].scatter(range(len(pairs)), msm.pyunitwizard.get_value(distances["mean"], to_unit="nm"))
axes[0].set(xlabel="C to N pair", ylabel="Mean distance (nm)")
axes[1].imshow(order["second_moment"][0], vmin=-1, vmax=1, cmap="coolwarm")
axes[1].set_title("First C to N pair")
```

The examples use one structure, so a defined direction has order one.
For an ensemble, first align all structures to one reference. Pass
`aligned=True` only after that choice. Select imaging separately with
`pbc`. With minimum images, a box is required for orientational order.
Pair weights apply per requested structure. For a unit direction $u$,
the tensor is the weighted mean of $u u^T$. The dimensionless order
is $1.5$ times its squared Frobenius norm minus $0.5$. This is a static
orientation statistic related to [Lipari and Szabo](https://doi.org/10.1021/ja00381a009).
It cannot determine a relaxation time. Zero lengths, zero weights and
nonfinite measurements are omitted from orientational support.

{func}`molsysmt.structure.get_distance_statistics` returns finite counts,
mean distance and population variance per pair. Without `pairs=True`,
the output follows the Cartesian product in row-major order. A singleton
has zero variance. No supported observation gives NaN. Inspect `counts`
before interpreting either a small variance or a large order.

{func}`molsysmt.chemical_states.get_peptide_links` maps stored C to N
connections. The graph includes intermediate groups outside selected
endpoints. Each separation row contains two group indices and the shortest
undirected link count. Compare `component_by_group` when a row is absent.
Disconnected fragments and paths longer than the cutoff both lack a row.
Caps and ambiguous links are separate. An untyped link remains labelled.

{func}`molsysmt.structure.get_backbone_nh_directions` gives a different
observable from the C to N vectors above. It uses an indexed hydrogen
when available. An eligible secondary amide without indexed H can use
the negative bisector of normalized N-to-previous-C and N-to-CA vectors.
Check `status` and `reasons` for every structure and site. Proline, missing
links, incompatible protonation and cancelling vectors stay unavailable.
Nothing is added to the molecule. {func}`molsysmt.structure.get_orientational_order`
accepts atom pairs, so virtual directions have no fictitious atom index.
