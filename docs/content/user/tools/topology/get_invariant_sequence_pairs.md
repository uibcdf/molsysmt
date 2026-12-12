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

## Comparing scoring profiles

The default gives a match 1, a mismatch 0 and terminal gaps zero cost.
An internal gap of length $k$ scores $-0.5 - 0.1(k-1)$. For a protein
comparison, choose `scoring_profile="BLOSUM62"`. Its gaps score
$-10 - 0.5(k-1)$, including terminal gaps. To isolate the effect of the
ends, set `end_gap_policy="free"` or `"penalized"` with either profile.
The choice applies to both ends of both sequences.

```python
protein = msm.topology.get_invariant_sequence_pairs(
    "AI", "AV", scoring_profile="BLOSUM62", end_gap_policy="penalized",
)
assert protein["status"] == "evaluated"
assert protein["identical_group_pairs"] == [[0, 0]]
assert protein["substitution_group_pairs"] == [[1, 1]]
assert protein["scoring"]["end_open"] == -10
assert protein["alignment_score"] == 7
```

Isoleucine paired with valine contributes +3 and remains a substitution.
Compare maps and coverage across scoring models. Each score belongs to
its own model. BLOSUM62 accepts the 20 standard letters and the matrix
symbols B, Z and X. Use an explicit sequence form such as
`"amino_acids_1:ABX"` for ambiguous letters. The matrix supplies their
scores and identity compares the literal letters. Stop symbols and letters
outside this alphabet raise an argument error.

For the protein profile, `scoring` includes the matrix source, SHA-256,
gap costs and tie rules. The fingerprint covers compact UTF-8 JSON
`[alphabet, rows]` with the table in alphabet order, integer entries and
no whitespace. The graph retains every exact maximum in tenths of a
score unit. The provider tolerance must separate distinct scores.
`software` identifies the Biopython version. A grid rejected before
alignment has no provider tolerance or measured score.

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
