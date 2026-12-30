(Cookbook_Aligning_Components_By_Sequence)=
# Aligning components by sequence

*Mapping atomic anchors through sequence groups and checking a rigid fit.*

Use sequence-guided alignment when corresponding amino-acid groups must be
identified before fitting. Selections address atoms; group indices are used
only inside the sequence projection. This example checks a known rigid pose
on the bundled capped pentalanine system.

:::{versionadded} 1.0.0
:::

Default motion uses the query's `ChemicalStates` domain with component membership.
Those components determine which atoms move together. Pure `Topology` contains
no covalent graph. When combining inventory with a separate trajectory, supply
`[topology, chemical_states, coordinate_file]` to `msm.convert`, or keep the
complete molecular system. The coordinate-only route reads the requested
structures and retains explicit chemistry instead of reconstructing it.

## Preparing independent atomic anchors

Move a copy by 1 nm. Resolve query and reference anchors on their own atom axes.
The input order does not define correspondence: identical aligned groups and
unique selected atom names within each pair do. Caps supply no sequence letters.

```python
import numpy as np
import molsysmt as msm
puw = msm.pyunitwizard
molsys = msm.convert(msm.systems['pentalanine']['traj_pentalanine.h5msm'],
                     structure_indices=[0])
query = msm.structure.translate(molsys, translation='[1, 0, 0] nm')
query_atoms = msm.select(query, selection='atom_name=="CA"')
reference_atoms = msm.select(molsys, selection='atom_name=="CA"')
query_before = puw.get_value(msm.get(query, element='atom', coordinates=True),
                             to_unit='nm').copy()
```

## Keeping the fitted system and measuring RMSD

The function returns a molecular system, not its RMSD. Complete query components
containing selected atoms move, including atoms outside the anchors. The default
returns an independent object and preserves both inputs.

```python
aligned = msm.structure.least_rmsd_align(
    query, selection=query_atoms[::-1], reference_molecular_system=molsys,
    reference_selection=reference_atoms, use_gpu=False)
rmsd = msm.structure.get_rmsd(
    aligned, selection=query_atoms, reference_molecular_system=molsys,
    reference_selection=reference_atoms)
assert np.allclose(puw.get_value(rmsd, to_unit='nm'), 0., atol=1e-11)
np.testing.assert_allclose(
    puw.get_value(msm.get(aligned, element='atom', coordinates=True), to_unit='nm'),
    puw.get_value(msm.get(molsys, element='atom', coordinates=True), to_unit='nm'),
    atol=1e-11)
np.testing.assert_array_equal(
    puw.get_value(msm.get(query, element='atom', coordinates=True), to_unit='nm'),
    query_before)
```

Omitting the reference, or supplying None, uses the query's original
`reference_structure_index`. `structure_indices` can be nonconsecutive or
repeated. Boolean masks span the full atom axis of their corresponding system.
In-place edits return None and invalidate interaction coverage on edited
structures. Invalid scopes, insufficient or collinear anchors and ambiguous
atom-name pairs reject before publication. No chain assignment or periodic
reconstruction is performed. Use `least_rmsd_fit` for arbitrary ordered atom
pairs rather than sequence-derived atom-name correspondences.

For an already declared ordered atom pairing, the graphical **MolSysMT >
Structures > Transformations > Superpose structures** task can use an external coordinate file.
Choose the kernel-accessible path, its reference structure and explicit atom
lists. That workflow performs rigid fitting with your correspondence; the
sequence-derived mapping uses the separate **Align components by sequence** task.
Its blank anchor fields independently select CA atoms; review the complete moving
components and both requested anchor counts before confirming. The native tool
owns sequence/name matching, including gaps and unequal populations. See
{ref}`user-tools-molsysviewer-sequence-fit` for the reference snapshot, memory and
validation limits.

## Replaying a placement and tracking copies

In report mode, alignment checks all selected query amino acids for agreement
across optimal mappings. Only identical groups contribute anchors. Each pair
must select the same unique atom names. Use `selection_move="all"` if one
transform must place the whole query, including disconnected components.
The two anchor selections can be restricted independently.

```python
placed = msm.structure.least_rmsd_align(
    query, selection=query_atoms, reference_molecular_system=molsys,
    reference_selection=reference_atoms, selection_move="all",
    use_gpu=False, return_report=True,
)
report = placed["report"]
assert report["status"] == "ok"
transform = report["transforms"][0]
rotation = np.asarray(transform["rotation"])
center = np.asarray(transform["rotation_center"])
replayed = (query_before[0] - center) @ rotation.T + center + transform["translation"]
actual = puw.get_value(placed["molecular_system"].structures.coordinates, to_unit="nm")
np.testing.assert_allclose(replayed, actual[0], rtol=0, atol=1e-11)
assert np.isclose(np.linalg.det(rotation), 1.0)
```

For explicit ordered pairs, use `least_rmsd_fit` with `selection_fit`
and `reference_selection_fit`. Its `selection` sets the moving population.
Both reports use input indices and nm. A rejected report has no pose.
Inspect `reason` for `alignment_conflicting`, `alignment_unevaluated`,
`anchor_mismatch`, `insufficient_anchors` or `degenerate_anchors`.
The alignment evidence includes the stop reason, budget and examined count.
An application requiring a particular set of names should check those names
even when both inputs lack the same site.

When combining native systems, each list entry creates one occurrence.
The following check deliberately repeats an object to verify the maps.
Use independently placed inputs to construct an actual candidate.

```python
copy = placed["molecular_system"]
combined = msm.merge([copy, copy], keep_ids=True, return_report=True)
first, second = combined["report"]["occurrences"]
assert first["input_index"] == 0 and second["input_index"] == 1
source, destination = np.asarray(second["atom_correspondence"]).T
merged_xyz = puw.get_value(combined["molecular_system"].structures.coordinates, to_unit="nm")
np.testing.assert_array_equal(merged_xyz[:, destination], actual[:, source])
```

The same occurrence supplies group, chain, molecule and structure pairs.
Use the positions in these pairs even when IDs repeat. Pass
`return_recorda=True` to receive the result and the operation record together.

## Fitting only invariant pairs

To compare protein scoring models, keep the selected axes fixed. For
example, compare the original certificate below with one computed using
`msm.topology.get_invariant_sequence_pairs(query, molsys, scoring_profile="BLOSUM62", end_gap_policy="penalized")`.
Inspect the number and positions of invariant identities, substitutions,
gaps and ambiguities in each evaluated report. A smaller ambiguous region
can coexist with fewer identical anchors.

A conflict in a loop can leave many other positions invariant. If the
application permits partial coverage, compute the pairs on the full selected
sequences. Keep the original group indices and check the atom inventory
within each pair. This example uses one alpha carbon per identical pair.

```python
mapping = msm.topology.get_invariant_sequence_pairs(query, molsys)
assert mapping["status"] == "evaluated"
groups = mapping["identical_group_pairs"]
assert len(groups) >= 3

def alpha_carbon(system, group):
    atom, = msm.select(system, selection=f'group_index == {group} and atom_name == "CA"')
    return int(atom)

anchors = [[alpha_carbon(query, i), alpha_carbon(molsys, j)] for i, j in groups]
fit = msm.structure.least_rmsd_fit(
    query, selection="all", selection_fit=[i for i, j in anchors],
    reference_molecular_system=molsys, reference_selection_fit=[j for i, j in anchors],
    use_gpu=False, return_report=True,
)
assert fit["report"]["status"] == "ok"
assert fit["report"]["atom_correspondence"] == anchors
np.testing.assert_allclose(
    puw.get_value(fit["molecular_system"].structures.coordinates, to_unit="nm"),
    actual, rtol=0, atol=1e-11,
)
```

Measure coverage against both `query_indices` and `selected_reference_indices`.
The consumer decides whether those fractions and the fit quality suffice.
Realigning just the retained groups would change the alignment problem.

## Check steric geometry after placement

A small anchor RMSD says little about contacts outside the fit. For example,
two copies of the same geometry occupy exactly the same space.

```python
unit = msm.extract(molsys, structure_indices=[0])
pair = msm.merge([unit, unit])
n = len(unit.topology.atoms)
screen = msm.structure.get_steric_overlaps(
    pair, list(range(n)), list(range(n, 2*n)), include_hydrogens=False,
    overlap_threshold="0.4 angstrom", max_witnesses=4, pair_minima=True,
)
assert screen["status"] == "evaluated"
assert screen["n_pairs_evaluated"] > 0
assert screen["n_pairs_unassessed"] == sum(screen["n_pairs_unassessed_by_reason"].values()) == 0
assert screen["witnesses_truncated"]
assert screen["n_overlaps"] > len(screen["witnesses"])
assert screen["witnesses"][0]["distance_nm"] == 0
assert screen["pair_minima"]["minimum_heavy_atom_ratio"]["distance_ratio"] == 0
assert screen["pair_minima"]["minimum_hydrogen_distance"] is None
groups = screen["overlapping_group_indices"]
affected = sorted(set(groups["A"]).union(groups["B"]))
assert len(affected) > 2 * len(screen["witnesses"])
```

In this control the copies coincide and the minimum ratio is zero. We
excluded hydrogen atoms, so there is no measured distance involving H.
Keep the report with the placed geometry. The full group lists can guide a
subsequent selection even when the witness list is empty. A missing radius
makes coverage partial. The calling protocol decides which groups to inspect
and how much overlap is acceptable.

Repeat the geometry check with implicit hydrogen volumes for each heavy
atom. Match the evaluated domain before interpreting a difference in counts.

```python
typed_screen = msm.structure.get_steric_overlaps(
    pair, list(range(n)), list(range(n, 2*n)), radius_definition="protor",
    include_hydrogens=False, overlap_threshold="0.4 angstrom", max_witnesses=0,
)
assert typed_screen["n_pairs_evaluated"] == screen["n_pairs_evaluated"]
assert typed_screen["radius_assignment"]["n_atoms"] == 2 * len(screen["selection"])
```

Pass the same `radius_definition` when ranking rotamers under that convention.
The following example uses the elemental default throughout.

The two coincident copies also give a useful control for
{ref}`sphere sections <Tutorial_Get_sphere_section_areas>`.
Use the same plane for both calls. The union covers the same area
as one copy even when both copies contribute spheres.

```python
from molsysmt import pyunitwizard as puw

xyz = puw.get_value(msm.get(unit, coordinates=True), to_unit="nm")[0]
center = xyz.mean(axis=0)
origin = puw.quantity(center - [2, 2, 0], "nm")
edges = puw.quantity([[4, 0, 0], [0, 4, 0]], "nm")
def section(system):
    radii = msm.physchem.get_atomic_radius(system, definition="vdw")
    return msm.structure.get_sphere_section_areas(system, origin, edges, radii)

single, combined = section(unit), section(pair)
for key in ("lower_bound", "area", "upper_bound"):
    assert single[key][0, 0] == combined[key][0, 0]
```

## Inspect alternative side chains

Supply a whole Cartesian structure with the interacting groups present.
Here both serines are eligible for inspection. Intersect the complete
overlap lists with the groups the protocol permits. Passing
`move_existing=True` requests separate copies.

```python
peptide = msm.build.build_peptide("AceSerSerNme")
interface = msm.structure.get_steric_overlaps(
    peptide, "group_index == 1", "group_index == 2", include_hydrogens=False,
    exclude_bonded_within=3, overlap_threshold="0.4 angstrom", max_witnesses=0,
)
by_side = interface["overlapping_group_indices"]
permitted = {1, 2}
targets = sorted(permitted.intersection(by_side["A"] + by_side["B"]))
assert targets == [1, 2] and interface["witnesses"] == []
initial = msm.build.sample_side_chain_rotamers(peptide, targets)
assert initial["molecular_systems"] == []
mobile = initial["report"]["mobile_atom_indices"]
fixed = initial["report"]["fixed_atom_indices_in_groups"]
assert set(msm.select(peptide, 'atom_name == "CB"')) <= set(fixed)
assert set(fixed).isdisjoint(mobile)
checked = msm.structure.get_steric_overlaps(
    peptide, "group_index == 1", "group_index == 2", include_hydrogens=False,
    exclude_bonded_within=3, overlap_threshold="0.4 angstrom", max_witnesses=0,
    mobile_selection=mobile,
)
assert checked["n_overlaps"] == interface["n_overlaps"]
assert 0 <= checked["n_fixed_overlaps"] <= checked["n_overlaps"]
trial = msm.build.sample_side_chain_rotamers(
    peptide, targets, move_existing=True, max_attempts=5,
)
assert trial["report"]["baseline"] == initial["report"]["baseline"]
assert trial["report"]["budget_exhausted"]
assert not trial["report"]["search_complete"]
for pose, evidence in zip(trial["molecular_systems"], trial["report"]["candidates"]):
    assert evidence["changed_atom_indices"]
    assert evidence["chirality_preserved"]
    if evidence["all_local_overlaps_cleared"]:
        assert evidence["improved"] and evidence["contacts"]["n_overlaps"] == 0
    for choice in evidence["rotamers"]:
        assert choice["source_group_index"] in permitted
        assert set(choice["changed_atom_indices"]) <= set(evidence["changed_atom_indices"])
```

Review the original and each candidate with the same interface selections.
A change in local overlap count alone cannot establish binding quality.

:::{seealso}
:class: dropdown

- {ref}`Tutorial_Least_rmsd_align`
- {ref}`Tutorial_Least_rmsd_fit`
- {ref}`user-foundations-molecular-system-definition`
- {func}`molsysmt.topology.get_sequence_identity`
:::
