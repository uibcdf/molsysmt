(Tutorial_Get_invariant_sequence_pairs)=
# Find invariant sequence pairs

Use {func}`molsysmt.topology.get_invariant_sequence_pairs` to find positions
that always have the same partner, even when a whole region has several
optimal maps. Biopython supplies the same global scoring profile as
{func}`molsysmt.topology.get_sequence_alignment`.

```python
import molsysmt as msm

pairs = msm.topology.get_invariant_sequence_pairs("ACDEAAK", "ACDEAAAK")
assert pairs["status"] == "evaluated"
assert pairs["optimal_alignment_count"] == 3
assert pairs["identical_group_pairs"] == [[0, 0], [1, 1], [2, 2], [3, 3], [6, 7]]
assert pairs["pair_status"][4:6] == ["ambiguous", "ambiguous"]
```

The extra alanine allows three placements of a gap. The last lysine has
one partner in all three. Choosing an alignment would also assign the two
alanines, each of which has more than one possible partner.

## Reading source indices

Pass the whole query and reference as the first two arguments. Use
`selection` and `reference_selection` independently to define their group
axes, for example to select a chain in a larger system. The proof applies to
the complete selected sequences. Removing ambiguous groups and realigning
changes the problem.

- `query_indices` and `selected_reference_indices` list the source groups
  that supplied letters. With sequence strings they are zero-based positions.
- `identical_group_pairs` and `substitution_group_pairs` contain ordered
  `[query, reference]` rows in query order. Identity compares the projected
  letters. Check chemical identity and geometry separately.
- `reference_indices`, `pair_status`, `reference_candidate_count` and
  `gap_possible` follow `query_indices`. Only identical and substituted
  positions have a certified reference index. A `gap` is obligatory.
  A position is `ambiguous` if the partner varies or a pair can become a gap.

## Checking the evidence

An `evaluated` report can contain zero identical pairs. A cell budget below
`(len(query_indices) + 1) * (len(selected_reference_indices) + 1)` returns
`unevaluated` before scoring. An incompatible scoring profile, tolerance or
provider score returns `unsupported`. Both leave all positions `unresolved`.

```python
empty = msm.topology.get_invariant_sequence_pairs("AA", "AAAA")
assert empty["status"] == "evaluated" and not empty["identical_group_pairs"]
limited = msm.topology.get_invariant_sequence_pairs("AA", "AAAA", max_alignment_cells=14)
assert limited["status"] == "unevaluated"
assert limited["pair_status"] == ["unresolved", "unresolved"]
```

The method traverses optimal transitions in the scoring grid. It examines
zero individual alignments. If the optimal count overflows, `count_status`
is `overflow` and `optimal_alignment_count` is `None`. The proof still works.
Use `return_recorda=True` to receive the report and a bounded operation record.

For conflict witnesses, see {ref}`Tutorial_Assess_sequence_alignment_region`.
For explicit geometric anchors, see {ref}`Cookbook_Aligning_Components_By_Sequence`.
