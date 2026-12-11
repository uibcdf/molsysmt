(Tutorial_Sample_side_chain_rotamers)=
# Sample complete side chains

Use {func}`molsysmt.build.sample_side_chain_rotamers` when all selected
amino acids are present and you want alternatives with the same sequence.
Supply a native MolSys containing one whole Cartesian structure and one
assigned chemical state. Include all interacting partners in that structure.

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
assert len(report["candidates"]) == len(proposals["molecular_systems"])
```

The original stays untouched. Each retained proposal has a separate copy at
the same position in `molecular_systems`. The report gives source-to-output
identity maps for atoms, groups and chains, changed indices, rotamer names,
chi centers in degrees and the {ref}`overlap screen <Tutorial_Get_steric_overlaps>`
before and after motion. The selected groups are compared with the full
system, including each other, excluding paths of up to three stored bonds.
The default threshold is 0.04 nm. It is a ranking setting.

Each site can keep its original coordinates or take a Top8000 rotamer.
The search visits increasing sums of library row ranks, breaking ties in
the supplied group order. Rank zero retains the input. The all-zero case
is the separate baseline. The algorithm checks connectivity, covalent
lengths and stereochemistry. Hydrogens follow their parent rotations even
when omitted from scoring. No missing atoms are built. Missing heavy atoms,
unrecognized chemistry, disulfides, other side-chain cross-links and
unsupported rings prevent joint sampling. Inspect `unavailable_groups`.

Candidates sort by overlap count, then largest overlap when there are hits,
then attempt order. The local `improved` flag can be true even when the
worst contact gets closer. Check `max_overlap_increased` and independently
measure the full interface on each retained copy. A fixed
collision remains visible even if mobile contacts improve. Inspect
`budget_exhausted` independently of `status`. A bounded search cannot
exclude other solutions. There is no energy model, relaxation, periodic
reconstruction or automatic adoption of a candidate.
