(Tutorial_Get_steric_overlaps)=
# Measure steric overlaps

{func}`molsysmt.structure.get_steric_overlaps` measures the sum of two
atomic radii minus the distance, in nm. The default uses elemental van der Waals radii. Positive values
mean that the spheres intersect. Choose a threshold for your own question.

At the same 3.00 Å separation, {func}`molsysmt.structure.get_contacts`
with a 5 Å cutoff returns both of the following pairs. Their overlap
differs because {func}`molsysmt.physchem.get_atomic_radius` supplies
1.70 Å for carbon and 1.52 Å for oxygen.

| Pair | Sum of radii | Signed overlap | Meets a 0.40 Å threshold |
| --- | ---: | ---: | --- |
| C–C | 3.40 Å | 0.40 Å | Yes, equality counts |
| O–O | 3.04 Å | 0.04 Å | No |

Use the same periodic convention for both calls. The contact search enables
periodicity by default and the overlap screen defaults to Cartesian distances.

```python
import molsysmt as msm

system = msm.build.build_peptide("AceSerSerNme")
report = msm.structure.get_steric_overlaps(
    system, 'group_index == 1', 'group_index == 2',
    exclude_bonded_within=3, include_hydrogens=False,
    overlap_threshold="0.4 angstrom", max_witnesses=5,
)
assert report["n_pairs_excluded"] > 0
assert report["status"] == "evaluated"
```

The report records the effective source indices in `selection` (A) and
`selection_2` (B). Each axis contains unique indices after hydrogen filtering.
The screen skips self-pairs. The first atom belongs to A and the second to B.
If either ordering is possible, the lower index comes first. Group counts
use distinct unordered pairs of known group indices, including same-group
contacts. Protein roles use N, CA, C, O and OXT as backbone atoms.

Use `report["overlapping_group_indices"]["A"]` and the corresponding
`"B"` list to recover all known source groups involved on each oriented
side. They remain available with `max_witnesses=0`. For overlapping
selections take the union to recover all affected groups.

```python
groups = report["overlapping_group_indices"]
affected = sorted(set(groups["A"]).union(groups["B"]))
```

The default considers all pairs, including bonded neighbors. A positive
`exclude_bonded_within` follows stored bonds through the full assigned state,
even through unselected intermediates. It assumes the supplied graph is
appropriate. Explicit `excluded_pairs` take precedence. An `exception_pairs`
entry labels a witness without rescaling the score. Excluded examples carry
no evaluated distance. `mobile_selection` labels allowed motion and counts
overlaps between two fixed atoms. It never moves an atom.

For a parameterized system, {func}`molsysmt.molecular_mechanics.get_non_bonded_pair_parameters`
provides both lists on the prepared atom axis. Check its status, structure
and chemical state before comparing exclusion policies. A scaled 1–4
interaction may still contribute even if a three-bond rule omits it.

Use `pbc=True` for minimum images with a valid box. The default compares
Cartesian positions as supplied. The report records `radius_definition`,
`radii_nm_by_element` and `length_unit` (nm). The default `hydrogen_model`
is `as_supplied`. Setting `include_hydrogens=False` removes H, D and T before
forming pairs and records `heavy_atoms_only`.

## Find the limiting pair in each structure

Which two atoms are closest relative to their size? Divide distance by
the sum of their radii. A carbon pair at 0.240 nm overlaps by 0.100 nm
and has a ratio of 0.706. A carbon and an oxygen at 0.224 nm overlap by
0.098 nm and have a smaller ratio of 0.696. Keeping only the largest
overlap would lose the second pair.

Request the minima in the order you need. The screen uses the assigned
state, exclusions and periodic convention of each call. Set `pbc=True`
when a periodic box applies.

```python
indices = range(system.structures.n_structures)
rows = [
    msm.structure.get_steric_overlaps(
        system, 'group_index == 1', 'group_index == 2',
        structure_index=i, exclude_bonded_within=3,
        pair_minima=True, max_witnesses=0,
    )
    for i in indices
]
for row in rows:
    limits = row["pair_minima"]
    assert (limits["n_heavy_atom_pairs_evaluated"]
            + limits["n_hydrogen_pairs_evaluated"] == row["n_pairs_evaluated"])
    closest = limits["minimum_heavy_atom_ratio"]
    if closest is not None:
        print(row["structure_index"], row["status"], closest["atom_indices"],
              closest["distance_nm"], closest["radii_nm"], closest["distance_ratio"])
```

`minimum_distance_ratio` considers all evaluated pairs.
`minimum_heavy_atom_ratio` excludes pairs involving H, D or T.
`minimum_hydrogen_distance` minimizes distance in nm for the complementary
pairs. Each result carries both measurements, including when all spheres
are separated. Exact ties favor the lowest oriented pair of indices.

An empty domain gives `None` for that minimum. Check the counts of
excluded and unassessed pairs. A missing radius or invalid coordinate
can leave a smaller ratio unknown. With two source systems, first place
them on a common coordinate and atom axis and keep the occurrence maps
from {func}`molsysmt.merge` to recover the original indices.

## Compare protein radii

Use the same structure, atom selections and exclusions to isolate the effect
of changing the radius definition. Use heavy atoms for ProtOr. A request to
score explicit H, D or T with implicit hydrogen volumes raises an error.

```python
typed = msm.structure.get_steric_overlaps(
    system, 'group_index == 1', 'group_index == 2',
    radius_definition="protor", include_hydrogens=False,
    exclude_bonded_within=3, overlap_threshold="0.4 angstrom", max_witnesses=0,
)
assignment = typed["radius_assignment"]
assert typed["selection"] == report["selection"]
assert typed["selection_2"] == report["selection_2"]
assert assignment["atom_indices"] == sorted(set(typed["selection"] + typed["selection_2"]))
assert assignment["n_atoms"] == assignment["source_counts"]["typed"]
```

The [ProtOr van der Waals table](https://doi.org/10.1006/jmbi.1999.2829)
assigns different radii to different carbon sites. For this option
`radii_nm_by_element` is empty. Use the aligned `radii_nm`, `protor_types`,
`typing_provenance` and `radius_sources` from the
{ref}`radius lookup <Tutorial_Get_atomic_radius>`. Elemental approximations
contribute to the score. Unsupported values and placeholders remain
unassessed even if the lookup includes a default value. The threshold is a
user choice. Matching thresholds need not imply the same severity under
different models. No special hydrogen-bond radii are applied.

For example, the bundled 181L protein has two pairs that change in opposite
directions at a threshold of 0.40 Å. Each row uses one measured distance
and two sums of radii. The atom indices refer to the original H5MSM file.

| Atoms | Distance (Å) | Elemental overlap (Å) | ProtOr overlap (Å) |
| --- | ---: | ---: | ---: |
| Lys16 O and Ile17 C (130, 138) | 2.766 | **0.454** | 0.264 |
| Met1 CG and Trp158 CE3 (5, 1251) | 3.136 | 0.264 | **0.504** |

In the first row, the sum of radii decreases from 3.22 to 3.03 Å.
In the second it increases from 3.40 to 3.64 Å. A single shift in the
threshold cannot reproduce both changes. When comparing structures,
keep the radius definition and exclusions fixed. Before moving any atom,
check for a modified 1–4 interaction and, when explicit hydrogens are
available, inspect the geometry with
{func}`molsysmt.interactions.hbonds.get_hbonds`.

## Read coverage before interpreting the witnesses

Each unique pair belongs to exactly one of three counts.

| Count | Meaning |
| --- | --- |
| `n_pairs_excluded` | The exclusion rules removed this many pairs before checking radii or geometry. |
| `n_pairs_unassessed` | This many remaining pairs lacked a usable radius or finite geometry. |
| `n_pairs_evaluated` | This many pairs supplied a finite signed overlap, including values below the threshold. |

Each breakdown includes zeros and sums to its corresponding count.
`n_pairs_excluded_by_reason` records `explicit` or the shortest path
(`bond_distance_1`, `bond_distance_2`, `bond_distance_3`).
`n_pairs_unassessed_by_reason` records `unsupported_radius`,
`nonfinite_coordinates`, `unsupported_radius_and_nonfinite_coordinates`
or `nonfinite_distance`. The combined category applies even when different
atoms cause the two problems. A nonfinite distance can occur despite finite
coordinates. A missing or nonpositive radius, nonfinite coordinates or a
failed distance gives `status="partial"`. For input problems inspect
`unassessed_atom_indices` and `unassessed_reasons` by side.

| Observation | Interpretation |
| --- | --- |
| `n_pairs_evaluated == 0` | No measurement was possible. `max_overlap_nm` is Python `None` (JSON `null`). |
| `n_pairs_evaluated > 0` and `n_overlaps == 0` | Every measured pair fell below the threshold. The signed maximum can be negative. |
| `witnesses_truncated` | The list omits at least one qualifying pair. Counts, group lists and the maximum still cover the full evaluation. |

`max_overlap_nm` is the largest signed value over **all evaluated pairs**.
Equality counts as a hit. The comparison is
`overlap_nm >= overlap_threshold_nm - comparison_tolerance_nm` with a
tolerance of 1e-12 nm. Hits sort by decreasing overlap and then by atom
indices. The witness limit applies independently to exclusions, with
`excluded_witnesses_truncated` tracking that list. The caller decides how
to use this geometric evidence.
