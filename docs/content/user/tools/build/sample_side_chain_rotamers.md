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

## Keep the same radii across proposals

Set `radius_definition="protor"` to score only heavy atoms, using the
same assignment for the input and every copy. Keep the default
`include_hydrogens=False` for structures with explicit hydrogens. They
still move with their parent atoms during a rotation.

```python
typed = msm.build.sample_side_chain_rotamers(
    source, [1, 2], radius_definition="protor", move_existing=True, max_attempts=3,
)["report"]
assignment = typed["baseline"]["radius_assignment"]
assert typed["candidates"]
for candidate in typed["candidates"]:
    assert candidate["contacts"]["radius_assignment"] == assignment
```

Read {ref}`the radius sources <Tutorial_Get_atomic_radius>` before comparing
rankings. With Recorda output capture, the `side_chain_rotamers` summary
includes the assignment digest and up to eight example atoms.

## Trace each change

The baseline reports the rotation axes even with `max_witnesses=0` and
the default `move_existing=False`. These indices refer to the input.

| Field | Meaning |
| --- | --- |
| `mobile_atom_indices_by_group` | Atoms eligible for rotation, keyed by the source group index as a string. A site without a supported rotation has an empty list. |
| `mobile_atom_indices` | Sorted union across the supported sites. Pass this list as `mobile_selection` to assess fixed contacts on a separate interface. |
| `fixed_atom_indices_in_groups` | All other atoms in the requested groups, including backbone atoms and beta carbons. |
| `candidate["changed_atom_indices"]` | Atoms whose coordinates actually changed in that proposal. |

The two sets of mobile and fixed atoms partition the selected groups before
hydrogen filtering. If any site is unsupported, the tool reports the
available axes and stops the joint search. The caller can inspect
`unavailable_groups` before deciding whether to request a different set.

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
worst contact gets closer. A proposal sets `all_local_overlaps_cleared`
to true only if the baseline had hits and the proposal has zero hits.
For a partial improvement, `improved` is true and
`contacts["n_overlaps"]` remains positive. An initially clear baseline
cannot count as a removal. Check `max_overlap_increased` and independently
measure the full interface on each retained copy. A fixed
collision remains visible even if mobile contacts improve. The library
covers a finite set of torsions. There is no energy model, relaxation, periodic
reconstruction or automatic adoption of a candidate.
