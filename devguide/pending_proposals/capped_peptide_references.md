---
summary: Declare capped peptide references with mapped terminal chemistry and explicit stereochemical limits.
issue: MolI/molsysmt#655
status: partial
opened: 2026-12-28
closed:
verification: measured
area: [physchem, build, data]
guard: tests/physchem/test_peptide_terminal_references.py::test_declared_caps_on_native_placement_preserve_coordinates_and_scope
normative:
blocked_by: []
supersedes: []
---

# Capped peptide references

## What

[Forgejo #655](https://git.uibcdf.org/MolI/molsysmt/issues/655) recovers
[GitHub #685](https://github.com/uibcdf/molsysmt/issues/685).
[BindingMT #100](https://git.uibcdf.org/MolI/bindingmt/issues/100) supplied
[a mapped 7LA9 example](https://git.uibcdf.org/MolI/molsysmt/issues/655#issuecomment-19877).
On `c4aab71b0` a one-ALA ammonium/carboxylate template includes OXT.
Changing just the N state to ACE or just the C state to NME gives
`ArgumentError`. The geometry operation can already place both groups.
The receiving molecule still needs a declared state on their atoms and
incident bonds.

## How

**Contract-tested** in [a2ed8803e](https://git.uibcdf.org/MolI/molsysmt/commit/a2ed8803ef96691e185228e938305158efbb9255).
The [peptide factory](../../molsysmt/physchem/get_peptide_chemical_template.py)
assembles the declared terminal groups and closes their ports. The
[curation script](../../molsysmt/data/_make/make_peptide_chemical_templates.py)
uses the same pinned source as the residue fragments. A separate
[asset](../../molsysmt/data/databases/peptide_templates/README.md)
preserves the base bytes and the rule 1 graph hashes.
[The user contract](../../docs/content/user/tools/physchem/chemical_templates.md#constructing-a-peptide-template)
covers the H policies, zero-based axes and the distinct roles of ACE,
NME and NHE. The [mapped example](../../docs/content/user/cookbook/applying_chemical_templates.md#assigning-only-the-caps-and-their-links)
uses public name correspondence and context transfer. The existing
[assessment](../../molsysmt/physchem/assess_chemical_template.py) still
requires matching incident edges and accepts only compatible assignments.

```python
import molsysmt as msm

definition = msm.physchem.get_peptide_chemical_template(
    ["ALA"], n_terminal_state="ACE", c_terminal_state="NME",
    hydrogen_policy="explicit_caps")
assert definition["report"]["cap_bond_pairs"].shape == (2, 2)
assert definition["report"]["n_indexed_hydrogens"] == 7
```

## Why

The native placer adds seven H atoms across the two caps even when
the original peptide has only heavy atoms. An all-heavy reference
cannot address those rows. Indexing all peptide hydrogens would instead
require additional source atoms. The mixed inventory lets the caller
address each observed cap atom and its link. Existing CCD, peptide and
aromatic normalization operations also forward their native Recorda
option through the MolSysViewer add-on. See the [recording boundary](../recorda_provenance.md#declared-peptide-chemistry).

## Replaying the 7LA9 control

**Measured on Linux, Python 3.14.10, 28 December 2026.** With Recorda in
the active environment, run from the repository root. The file stays in
[BindingMT's shared data](../shared_development_data.md#inputs-owned-by-other-components).
The [replay](../../devtools/scripts/replay_7la9_cap_assignments.py)
checks SHA-256 `dc5334c054bfb8cb809c95231c829e12e37f319a17b0fa6cdb7f438046e6ff34`.

```bash
python -m devtools.scripts.replay_7la9_cap_assignments \
  /fast_data_2/MolI/bindingmt/local_data/openplbind-xr7-model-20261227/protein/tp-phi-60.h5msm
```

The two one-residue references use Thr60 N and Leu164 C as context
on each of chains C and E. The opposite free terminus closes only the
synthetic reference. It stays outside the assignment and context maps.
This avoids choosing an interior histidine state or mapping a fictitious
bond across the intervening residues.

| Chain | ACE C to Thr60 N | Leu164 C to NME N |
| --- | --- | --- |
| C | 0, 6 | 889, 895 |
| E | 901, 907 | 1790, 1796 |

All four assessments accepted 54 absent fields each. After application
and H5MSM readback, the 24 cap atoms carry charge, aromaticity and H
assignments. All 24 incident bonds have orders, including four single
conjugated boundary links. Reassessment proposes zero further assignments.
The 1,955 input positions, outside atom and bond values and original file
are unchanged. The four additional preparation records preserve the
assignment and context maps. Both Recorda constructor records reopen
with the corresponding graph hash. Global connectivity remains partial.

## Independent controls and remaining scope

The [synthetic cases](../../tests/physchem/test_peptide_terminal_references.py)
compare primary amide and N-methylamide graphs, keep proline and disulfide
ports distinct and reject wrong context, missing neighbors and a conflicting
link order. Explicit H transfer to the bundled ACE–Ala–NME and built
ACE–Ala–Ala–NME preserves all 22 and 32 positions respectively. The
[residue control](../../tests/physchem/test_get_peptide_chemical_template.py)
covers all 27 supported states with CYX twice. RDKit receives the same
graph after H removal under the three policies. The inventory is always
215 H, with 0, 7 or 215 indexed.

## Absolute declarations on 31 December 2026

The [rule 3 tests](../../tests/physchem/test_peptide_stereocenters.py)
cover absolute R and S declarations, an unassigned site, strict graph
correspondence, opposite references, three H policies and H5MSM. Recorda
preserves the declaration counts and definition digest. The optional
`stereocenters` list addresses template group indices including ACE.
Rules 1 and 2 retain their original graph hashes when it is omitted.

The [BindingMT receipt](https://git.uibcdf.org/MolI/molsysmt/issues/655)
covers the earlier cap profile. The optional rule still needs independent
receiving. No geometry or L configuration follows from the declaration.
