---
summary: Expose directed peptide links and bounded separations for one stored state.
issue: MolI/molsysmt#792
status: open
opened: 2026-12-27
closed:
verification: measured
area: [chemical_states]
guard:
normative:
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

The proposed operation and its Recorda coverage remain pending.
