(Tutorial_Assess_sequence_alignment_region)=
# Assess a region of an alignment

Use {func}`molsysmt.topology.assess_sequence_alignment_region` when a region
matters more than the global alignment. The operation uses the same
Biopython scoring as {func}`molsysmt.topology.get_sequence_alignment`.
For a molecular system, pass its original group indices. For an ungapped
sequence, pass its zero-based sequence positions.

Use the same `scoring_profile` and `end_gap_policy` for the regional
witnesses and the {ref}`invariant pairs <Tutorial_Get_invariant_sequence_pairs>`.
For example, `scoring_profile="BLOSUM62"` charges terminal gaps at the
internal rate unless you set `end_gap_policy="free"`. Pass
`return_recorda=True` to receive the report and its operation record.

```python
import molsysmt as msm

region = msm.topology.assess_sequence_alignment_region(
    "ACDEAAK", [1, 2], "ACDEAAAK", max_alignments=8,
)
assert region["status"] == "agreed"
assert region["reference_indices"] == (1, 2)
```

The extra alanine gives three equally scoring global solutions. The requested
cysteine and aspartate positions map identically in all three. The report also
marks any gaps and substitutions in an agreed region.

- `agreed` means all optimal alignments were examined and have the same map.
- `conflicting` supplies two optimal alignments with different maps for the region.
- `unevaluated` means a budget prevented a conclusion. An agreeing prefix of
  the search supplies a witness and leaves the consensus map absent.

`max_alignment_cells` bounds the size of the scoring grid. `max_alignments`
bounds the number of optimal paths inspected after scoring. Check
`stop_reason` and `examined_alignments` before acting on the report.

For template transfer, pass `max_alignments` to
{func}`molsysmt.build.get_missing_residue_coordinates_from_template` to assess
the requested segment and the flanks used by the fit. Peptide junctions still
need their own geometry checks.

To retain every individually invariant pair even when the regional maps
conflict, use {ref}`Tutorial_Get_invariant_sequence_pairs` on the same axes.
