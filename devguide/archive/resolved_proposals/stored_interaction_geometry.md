---
summary: Recompute stored interaction geometry on an explicitly mapped molecular system.
issue: MolI/molsysmt#788
status: resolved
opened: 2026-12-27
closed: 2026-12-31
verification: measured
area: [interactions, structure]
guard: tests/interactions/test_saved_observations.py
normative:
blocked_by: []
supersedes: []
---

# Recomputing geometry for explicitly linked occurrences

## What

Requested by [MolSysSketcher #67](https://git.uibcdf.org/MolI/molsyssketcher/issues/67).

Comparing the archived values with a supplied structure requires the original
occurrence identity and a verified mapping to the current source axes. The
host owns file admission and presentation. The detector owns the choice and
ordering of the reference atoms.

## How

Run from MolSysMT `d39313d85` with Linux and Python 3.14.10.

```python
import molsysmt as msm
import numpy as np
from molsysmt.native import MolSys

def pair(distance):
    molsys = MolSys(n_atoms=2)
    molsys.topology.atoms["atom_type"] = ["Na", "Cl"]
    msm.set(molsys, element="atom", formal_charge=[1, -1])
    xyz = np.zeros((1, 2, 3))
    xyz[0, 1, 0] = distance
    molsys.structures.append(coordinates=msm.pyunitwizard.quantity(xyz, "nm"))
    return molsys

model = pair(0.30)
page = msm.interactions.ionic.get_ionic_interactions(
    model, "0.4 nm", pbc=False, assume_complete_connectivity=True,
).to_page(limit=1)
for source in [model, pair(0.32)]:
    _, distances = msm.structure.get_minimum_distances(
        source, selection=[0], selection_2=[1], structure_indices=[0], pbc=False
    )
    print(page["measurements"]["distance"], msm.pyunitwizard.get_value(distances, to_unit="nm"))
```

The stored distance is 0.30 nm. The public minimum-distance operation gave
0.30 and 0.32 nm in the respective copies. Both pass the same 0.40 nm cutoff.
The [declaration check](saved_interaction_limits.md) alone therefore misses
the changed geometry.

### Receiving checks on 29 December 2026

Use [the mapped check](../../../molsysmt/interactions/check_stored_geometry.py)
with the caller's explicit correspondence. For the example above, use
the identity because both atoms keep their indices in the two models.

```python
maps = dict(atom_map={0: 0, 1: 1}, structure_map={0: 0}, chemical_state_index=0)
check = msm.interactions.check_stored_geometry
assert check(model, page, **maps)["status"] == "consistent"
changed = check(pair(0.32), page, **maps)
assert changed["status"] == "mismatch"
assert np.isclose(changed["rows"][0]["residuals"]["distance"], 0.02)
```

For the consumer controls, use the two files and hashes in
[MolSysSketcher's receipt](https://git.uibcdf.org/MolI/molsyssketcher/src/commit/9937c15378b85f1d1d4a55e45758a618a2a66018/devguide/evidence/stored_geometry_20261227.json).
Under the site's `molsyssketcher/local_data/native/structures-20261212`,
the archives are `three-references.zip` and `4g0c-water-bridge.zip`.
Read the original `1brs-ionic.h5msm` and `4g0c-water-bridge.h5msm`
with `msm.h5msm.read`. In each unedited file, the analysis and the
stored coordinates share a local axis. Only for that established
correspondence, invert `page["atom_source_indices"]` to obtain the
source-to-model dictionary. Structure and state indices are both 0.

| Source | Original measurements | Copy with one x coordinate increased by 0.02 nm |
| --- | --- | --- |
| 1BRS | Minimum at model atoms 10 and 17 | Moving atom 10 changes the minimum distance |
| 4G0C | Both indexed legs agree | Moving atom 34 changes the first leg's D–H, H–A, D–H–A and H–D–A |

Using an identity map on the 35-atom model of 4G0C correctly returned
`unavailable`. The original source axis has 4,509 positions. Both
controls passed in nm and pm with a maximum absolute length residual
below 1e-15 nm before the edits. The tests include a separately
permuted model and a two-water path. Absolute tolerances are 1e-6 nm
and 1e-6 radians. The comparison of formal charges in e is exact.

The first version requires explicit nonperiodic evidence. Periodic
replay is unsupported. No new detector run, chemistry assignment or
coordinate edit is performed. The Recorda view retains the mapped
scope and bounded discrepancies. Use `return_recorda=True` and inspect
the operation with `recorda.inspect_operation`.

## Why

Recompute only supplied occurrences and retain the closest ionic atom pair,
ordered hydrogen-bond vertices and each indexed bridge leg. Require explicit
mapping, state and image evidence. Preserve both axes and unit-bearing
residuals and state the numerical comparison rule. Test permuted copies and
repeated relations. Missing evidence and zero occurrences must remain distinct
from agreement. A new detector search could reorder or omit the very rows
under review.

## Resolution

Accepted the experimental operation implemented in `1d38b9c22`.
[Independent reception](https://git.uibcdf.org/MolI/molsysmt/issues/788#issuecomment-23384)
used MolSysMT `2c39e89a5` and MolSysSketcher `60cbb8f1` on Linux,
Python 3.14.10 and PyUnitWizard 0.29.8+1.g0185077 on 31 December 2026.
The [receipt](https://git.uibcdf.org/MolI/molsyssketcher/src/commit/60cbb8f1b26ccee84a2e2ea35e0768bcbb51ec87/devguide/evidence/receiving_20261231.json)
identifies the existing native extension separately from the source.

MolSysSketcher verified the nearest 1BRS atoms 10 and 17 and both
4G0C source-to-local deuterium maps (4394 to 34 and 4076 to 31).
The records reopened in Recorda. Signed residuals let the consumer
apply its own tighter tolerance. The guard independently permutes
the atom axis and moves a site within the declared distance limit.
It would fail if replay used unverified positions or only checked
the method declaration. Periodic replay remains outside this profile.
