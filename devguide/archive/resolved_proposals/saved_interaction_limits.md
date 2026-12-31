---
summary: Check stored measurements against the exact detector definition without a molecular system.
issue: MolI/molsysmt#787
status: resolved
opened: 2026-12-27
closed: 2026-12-31
verification: measured
area: [interactions, ionic, hbonds]
guard: tests/interactions/test_saved_observations.py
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
it. The detector returned the correct original observation.

### Receiving checks on 29 December 2026

Run the example above followed by the following checks.

```python
check = msm.interactions.check_declared_limits
assert check(page)["status"] == "consistent"
report = check(changed)
assert report["status"] == "contradiction"
assert report["rows"][0]["differences"][0]["field"] == "distance"
```

The [page check](../../../molsysmt/interactions/check_declared_limits.py)
accepts the native typed page. It leaves construction, persistence and
paging unchanged. Rules and measurements stay independent of the active
display units. The [tests](../../../tests/interactions/test_saved_observations.py)
exercise the strict and inclusive boundaries, invalid declarations,
unsupported definitions, query order and Recorda reopening.
The [real controls](stored_interaction_geometry.md#receiving-checks-on-29-december-2026)
also passed with nm and pm. Both original pages met their declarations.
Tightening only their saved distance threshold to 0.01 nm gave a
contradiction while preserving exact participant correspondence.

## Why

Dispatch by exact method definition. Preserve row order, occurrence IDs, units
and affected field or bridge leg. Separate invalid declarations and
unsupported definitions from consistent and contradictory observations. Retain
the ionic one-binary64-step allowance and strict Baker–Hubbard limits at the
correct vertices, including indexed water paths. Test equality and its
neighbors under both nm and pm presentation. An empty page can establish
declaration validity only. [Geometry replay](stored_interaction_geometry.md)
needs a separate input and decision.

Pass `return_recorda=True` for the journal view. The operation records
the rule, count, occurrence scope and bounded differences.

## Resolution

Accepted the experimental operation implemented in `1d38b9c22`.
[Independent reception](https://git.uibcdf.org/MolI/molsysmt/issues/787#issuecomment-23382)
used MolSysMT `2c39e89a5` and MolSysSketcher `60cbb8f1` on Linux,
Python 3.14.10 and PyUnitWizard 0.29.8+1.g0185077 on 31 December 2026.
The [receipt](https://git.uibcdf.org/MolI/molsyssketcher/src/commit/60cbb8f1b26ccee84a2e2ea35e0768bcbb51ec87/devguide/evidence/receiving_20261231.json)
identifies the existing native extension separately from the source.

MolSysSketcher ran 12 cases in each of nm/ps and pm/fs. Both
policies gave four acceptances and eight expected refusals through
the rewritten H5MSM and sealed page. They included rejection of H–A
equality at 250 pm. Accepted and contradictory operations reopened
in Recorda. The guard exercises equality, neighboring values, indexed
bridge legs and the distinction between empty and invalid evidence.
