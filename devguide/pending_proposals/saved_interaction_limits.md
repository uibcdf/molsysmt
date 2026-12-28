---
summary: Check stored measurements against the exact detector definition without a molecular system.
issue: MolI/molsysmt#787
status: open
opened: 2026-12-27
closed:
verification: measured
area: [interactions, ionic, hbonds]
guard:
normative:
blocked_by: []
supersedes: []
---

# Checking declared limits on a saved interaction page

## What

Requested by [MolSysSketcher #67](https://git.uibcdf.org/MolI/molsyssketcher/issues/67).

MolSysSketcher needs to check an occurrence on a bounded page. Detector
definitions, units and inequality rules belong with the detector. A complete
and well-shaped result can still have a contradictory external declaration.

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
changed = dict(page, parameters=dict(
    page["parameters"], distance_threshold={"value": 0.2, "unit": "nm"}
))
for p in [page, changed]:
    print(p["occurrence_indices"], p["measurements"]["distance"],
          p["parameters"]["distance_threshold"])
```

The original and the changed copy both carry occurrence 0 at 0.30 nm. The
original limit of 0.40 nm admits it. The changed limit of 0.20 nm contradicts
it. The detector returned the correct original observation. The current public
page reader exposes these values but does not perform this comparison.

## Why

Dispatch by exact method definition. Preserve row order, occurrence IDs, units
and affected field or bridge leg. Separate invalid declarations and
unsupported definitions from consistent and contradictory observations. Retain
the ionic one-binary64-step allowance and strict Baker–Hubbard limits at the
correct vertices, including indexed water paths. Test equality and its
neighbors under both nm and pm presentation. An empty page can establish
declaration validity only. [Geometry replay](stored_interaction_geometry.md)
needs a separate input and decision.

The proposed operation and its Recorda coverage remain pending.
