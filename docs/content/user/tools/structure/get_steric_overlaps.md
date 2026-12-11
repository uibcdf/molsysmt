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

Each axis contains the unique source indices after hydrogen filtering.
The screen skips self-pairs. The first atom belongs to A and the second to B.
If either ordering is possible, the lower index comes first. Group counts
use distinct unordered pairs of known group indices, including same-group
contacts. Protein roles use N, CA, C, O and OXT as backbone atoms.

Use `report["overlapping_group_indices"]["A"]` and the corresponding
`"B"` list to recover all known source groups involved on each oriented
side. They remain available with `max_witnesses=0`. For overlapping
selections take the union to recover all affected groups.

The default considers all pairs, including bonded neighbors. A positive
`exclude_bonded_within` follows stored bonds through the full assigned state,
even through unselected intermediates. It assumes the supplied graph is
appropriate. Explicit `excluded_pairs` take precedence. An `exception_pairs`
entry labels a witness without rescaling the score. Excluded examples carry
no evaluated distance. `mobile_selection` labels allowed motion and counts
overlaps between two fixed atoms. It never moves an atom.

Use `pbc=True` for minimum images with a valid box. The default compares
Cartesian positions as supplied. `hydrogen_model` records whether supplied
hydrogens were considered. Missing or nonpositive radii and nonfinite positions
give `partial` coverage, with reasons by side and source atom index.
The evaluated, excluded and unassessed counts partition the unique pairs.

`max_overlap_nm` is the largest signed value over all evaluated pairs, or
`None` for an empty evaluation. The inclusive threshold allows 1e-12 nm
roundoff. The witness limit applies separately to hits and exclusions.
Hits sort by decreasing overlap and then by atom indices. No total depends
on this limit. This geometric screen supplies neither a force-field energy
nor a MolProbity clashscore.
