---
summary: Identify field disagreements for rejected canonical CCD descriptor correspondences.
issue: MolI/molsysmt#802
status: resolved
opened: 2026-12-27
closed: 2026-12-27
severity: medium
verification: reproduced
area: [physchem]
guard: tests/physchem/test_ccd_reference_chemistry.py::test_perceived_aromaticity_conflict_identifies_each_declared_row
normative:
blocked_by: []
supersedes: []
---

# Why both XR7 canonical descriptors fail the reference check

## What

[BindingMT #100](https://git.uibcdf.org/MolI/bindingmt/issues/100) reported
[#802](https://git.uibcdf.org/MolI/molsysmt/issues/802) on 7LA9. On the
original XR7 definition, the previous report gave eight graph matches,
zero compatible matches and no failing declaration. This occurs before
[stereo assignment](ccd_descriptor_stereo_correspondence.md).

## How

Use the [XR7 definition](https://files.rcsb.org/ligands/download/XR7.cif)
dated 2022-01-07. The original bytes are sufficient. No complex or observed
coordinates are needed.

```python
from hashlib import sha256
from itertools import product
from pathlib import Path
import molsysmt as msm
import recorda

raw = Path("XR7.cif").read_bytes()
assert sha256(raw).hexdigest() == "5fe79981ba6e0d2c8c6607ff1ab057a21dfee96a258ae4901d58353201b564a1"
for program, policy in product(("CACTVS", "OpenEye OEToolkits"),
                               ("stored_counts", "explicit_atoms")):
    result, view = msm.physchem.get_chemical_template(
        "XR7", source=raw, method="ccd_canonical_descriptor",
        descriptor_program=program, hydrogen_policy=policy, return_recorda=True)
    report = result["report"]
    d = report["descriptor"]
    assert report["status"] == "conflict" and d["search_complete"]
    assert (d["n_graph_matches"], d["n_compatible_matches"]) == (8, 0)
    detail = d["chemistry_conflicts"]
    assert detail["matches_by_field"] == {"atom_is_aromatic": 8}
    assert len(detail["witnesses"]) == 8 and not detail["witnesses_truncated"]
    saved = recorda.inspect_operation(view.journal_path, view.operation_id).operations[0]
    assert saved["outputs"]["chemical_template"]["chemistry_conflicts"] == detail
```

All four checks passed on Linux, Python 3.14.10 and RDKit 2026.09.2.
The original L7C control in #777 passed all four combinations with one
compatible map out of one. The directed CCD suite and API examples passed
97 tests.

## Why

Every XR7 mapping differs at the same eight source rows. The zero-based
indices and atom IDs are 3 C04, 10 C11, 12 C13, 26 C27, 27 C28, 29 C30,
45 N02 and 46 N03. The CCD atom flag is N at each position. RDKit perceives
each atom as aromatic on both the sanitized CCD graph and the parsed
canonical SMILES. This identifies disagreement between aromaticity models.
It does not establish the bound chemical state or justify replacing any flags.

The [interpreter](../../../molsysmt/_private/ccd_descriptor.py) compares all
five atom criteria on each graph match. It retains exact per-field map
counts and up to 32 distinct examples with the original indices. A search
without graph matches has a separate reason. Input declarations, the
correspondence budget and strict assignment requirements remain unchanged.
The [guards](../../../tests/physchem/test_ccd_reference_chemistry.py) use a
local alternating ring, verify the original atom flags and reopen Recorda
after limiting the number of witnesses.

## Reception on 27 December 2026

[BindingMT confirmed](https://git.uibcdf.org/MolI/molsysmt/issues/802#issuecomment-19418)
the [implementation](https://git.uibcdf.org/MolI/molsysmt/commit/565e1b08d0770f8f766c68dd5599190052f2c94b)
against XR7 and 7LA9 assembly 3. All eight source atoms were identified on
each of the eight maps in each run. Seven of the flagged atoms participate
in 18 of 115 observed protein contacts. The guard requires disagreement at
each declared source row even for symmetric maps. It also checks that
sanitized values never overwrite the reference. The diagnostic closes the
request. Ligand preparation remains a separate BindingMT decision.
