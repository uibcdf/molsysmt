---
summary: Expose directed peptide links and bounded separations for one stored state.
issue: MolI/molsysmt#792
status: partial
opened: 2026-12-27
closed:
verification: measured
area: [chemical_states]
guard: tests/chemical_states/test_get_peptide_links.py
normative: devguide/recorda_provenance.md
blocked_by: []
supersedes: []
---

# Mapping observed peptide links and bounded group distances

## What

Requested by [ElastNetMT #10](https://git.uibcdf.org/MolI/elastnetmt/issues/10).

The consumer needs paths inside observed fragments even when the complete
chain cannot be assessed. Atom walks and whole-chain terminus recognition
answer different questions.

## How

Run from MolSysMT `d39313d85` with Linux and Python 3.14.10.

```python
import molsysmt as msm

molsys = msm.build.build_peptide("AlaValPro", engine="MolSysMT")
print(msm.chemical_states.get_covalent_paths(
    molsys, path=["atom_name=='C'", "atom_name=='N'"]
))
print(msm.chemical_states.get_peptide_termini(molsys)["chains"][0]["group_indices"])
```

The ordered C to N atom pairs were [8, 10] and [24, 26]. The supported path
has source groups [0, 1, 2]. A named match alone does not certify the
chemistry of a peptide bond.

## Why

Keep named candidates separate from recognized peptide edges. Preserve source
atom and group indices, selected state and reasons for ambiguity. Distinguish
the traversal population from requested endpoints. Test an isolated fourth
group after a break, repeated IDs on different chains, caps, branches, cycles
and nonpeptide crosslinks. A gap must not become a free terminus by inference.
Reuse the graph underlying [terminus
recognition](../../molsysmt/chemical_states/get_peptide_termini.py). Spring
constants and eligible links remain consumer choices.

## Experimental implementation on 31 December 2026

`msm.chemical_states.get_peptide_links` has [provider controls](../../tests/chemical_states/test_get_peptide_links.py).
Recognizes the stored graph before endpoint filtering. The explicit state survives H5MSM readback. Caps, branches and incompatible links have separate evidence.
Use `return_recorda=True` to recover the operation and inspect its
bounded outputs. The [user contract](../../docs/content/user/tools/structure/distance_family.md#ensemble-distances-and-directions)
defines the effective axes and limitations. Independent receipt in
[ElastNetMT #10](https://git.uibcdf.org/MolI/elastnetmt/issues/10)
remains separate.
