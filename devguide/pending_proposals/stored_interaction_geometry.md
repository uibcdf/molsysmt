---
summary: Recompute stored interaction geometry on an explicitly mapped molecular system.
issue: MolI/molsysmt#788
status: open
opened: 2026-12-27
closed:
verification: measured
area: [interactions, structure]
guard:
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

## Why

Recompute only supplied occurrences and retain the closest ionic atom pair,
ordered hydrogen-bond vertices and each indexed bridge leg. Require explicit
mapping, state and image evidence. Preserve both axes and unit-bearing
residuals and state the numerical comparison rule. Test permuted copies and
repeated relations. Missing evidence and zero occurrences must remain distinct
from agreement. A new detector search could reorder or omit the very rows
under review.

The proposed operation and its Recorda coverage remain pending.
