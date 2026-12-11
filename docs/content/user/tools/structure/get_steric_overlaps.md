(Tutorial_Get_steric_overlaps)=
# Measure steric overlaps

{func}`molsysmt.structure.get_steric_overlaps` measures the sum of two
elemental van der Waals radii minus the distance, in nm. Positive values
mean that the spheres intersect. Choose a threshold for your own question.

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

Use `pbc=True` for minimum images with a valid box. The default compares
Cartesian positions as supplied. The report records `radius_definition`,
`radii_nm_by_element` and `length_unit` (nm). The default `hydrogen_model`
is `as_supplied`. Setting `include_hydrogens=False` removes H, D and T before
forming pairs and records `heavy_atoms_only`.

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
