(Tutorial_Sample_side_chain_rotamers)=
# Sample complete side chains

Use {func}`molsysmt.build.sample_side_chain_rotamers` when all selected
amino acids are present and you want alternatives with the same sequence.
Supply a native MolSys containing one whole Cartesian structure and one
assigned chemical state. Include all interacting partners in that structure.
The default `move_existing=False` requests only the initial measurement.

```python
import molsysmt as msm

source = msm.build.build_peptide("AceSerSerNme")
baseline = msm.build.sample_side_chain_rotamers(source, [1, 2])
assert baseline["report"]["status"] == "baseline_only"
proposals = msm.build.sample_side_chain_rotamers(
    source, [1, 2], move_existing=True, max_attempts=15, max_candidates=3,
)
report = proposals["report"]
assert report["baseline"] == baseline["report"]["baseline"]
assert report["attempts"] == 15
assert report["search_complete"]
assert len(report["candidates"]) == len(proposals["molecular_systems"])
```

The original stays untouched. Each retained proposal has a separate copy at
the same position in `molecular_systems`. The report gives source-to-output
identity maps for atoms, groups and chains, changed indices, rotamer names,
chi centers in degrees and the {ref}`overlap screen <Tutorial_Get_steric_overlaps>`
before and after motion. The selected groups are compared with the full
system, including each other, excluding paths of up to three stored bonds.
The default threshold is 0.04 nm. It is a ranking setting.

## Trace each change

The report's `atom_map`, `group_map` and `chain_map` apply to every proposal.
Each rotamer links `source_group_index` to `output_group_index` and lists
the original `changed_atom_indices` for that choice. Together those lists
partition the proposal's changed atoms. A group that retains its original
coordinates has no rotation to report. The backbone, beta carbon and all
atoms outside the active rotations keep their original coordinates.

```python
for model, candidate in zip(proposals["molecular_systems"], report["candidates"], strict=True):
    changed = []
    for choice in candidate["rotamers"]:
        group = choice["source_group_index"]
        assert report["group_map"][group] == choice["output_group_index"]
        changed.extend(choice["changed_atom_indices"])
    assert sorted(changed) == candidate["changed_atom_indices"]
    assert set(changed) <= set(report["mobile_atom_indices"])
```

## Interpret the search

Each site can keep its original coordinates or take a Top8000 rotamer.
The search visits increasing sums of library row ranks, breaking ties in
the supplied group order. Rank zero retains the input. The all-zero case
is the separate baseline. The algorithm checks connectivity, covalent
lengths and stereochemistry. Hydrogens follow their parent rotations even
when omitted from scoring. No missing atoms are built. Missing heavy atoms,
unrecognized chemistry, disulfides, other side-chain cross-links and
unsupported rings prevent joint sampling. Inspect `unavailable_groups`.

Read `improvement_found` alongside `search_complete` even when
`status="fixed_collision"`. The comparison uses the initial local screen.

| `improvement_found` | Meaning |
| --- | --- |
| `True` | At least one proposal improved the ranking. The search can still be incomplete. |
| `False` | All combinations in this finite library search were assessed and none improved the ranking. |
| `None` | The search did not start or the evaluation remains incomplete without an observed improvement. |

`budget_exhausted` means that the attempt limit left combinations unvisited.
A failed geometry or contact check can also prevent a complete evaluation
even if `attempts == search_size`. Inspect `rejected` and `stop_reason`.
Unsupported chemistry gives `status="unsupported"` and a reason for each
unavailable group. `max_candidates` limits the number of copies returned.

Candidates sort by overlap count, then largest overlap when there are hits,
then attempt order. The local `improved` flag can be true even when the
worst contact gets closer. Check `max_overlap_increased` and independently
measure the full interface on each retained copy. A fixed
collision remains visible even if mobile contacts improve. The library
covers a finite set of torsions. There is no energy model, relaxation, periodic
reconstruction or automatic adoption of a candidate.
