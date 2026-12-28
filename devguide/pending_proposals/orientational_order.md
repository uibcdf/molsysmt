---
summary: Report second moments of mapped directions on a declared common axis.
issue: MolI/molsysmt#794
status: open
opened: 2026-12-27
closed:
verification: measured
area: [structure]
guard:
normative:
blocked_by: []
supersedes: []
---

# Reducing mapped unit directions to second-rank order

## What

Requested by [ElastNetMT #10](https://git.uibcdf.org/MolI/elastnetmt/issues/10).

The proposed structural statistic reduces site directions over structures
supplied in a common reference. The consumer owns the elastic model, timescale
interpretation and comparison to NMR.

## How

Run from MolSysMT `d39313d85` with Linux and Python 3.14.10.

```python
import molsysmt as msm
import numpy as np
from molsysmt.native import MolSys

molsys = MolSys(n_atoms=2)
xyz = np.zeros((2, 2, 3))
xyz[:, 1, 0] = [1, -3]
molsys.structures.append(coordinates=msm.pyunitwizard.quantity(xyz, "nm"))
v = msm.structure.get_vectors(molsys, selection=[[0, 1]], pairs=True, pbc=False)
nm = msm.pyunitwizard.get_value(v, to_unit="nm")[:, 0]
u = nm / np.linalg.norm(nm, axis=1, keepdims=True)
for directions in (u, np.eye(3)):
    moment = directions.T @ directions / len(directions)
    print(1.5 * np.sum(moment**2) - 0.5)
```

The public vectors have lengths 1 and 3 nm in opposite directions. A separate
unit-vector calculation gives order 1 for those observations and 0 for three
orthogonal axes. The short calculation is an acceptance example for equal
weights.

## Why

Retain the second-moment tensor, normalization, support counts, weight totals
and site and structure axes. Specify how alignment, imaging, empty axes, zero
lengths and missing directions are handled. Test rotations of the whole set,
reordering, repeated structures and nonstandard units. Confirm the requested
estimator and its historical attribution with Ackredit before implementation.
A result on supplied coordinates alone cannot establish a relaxation time.

The proposed operation and its Recorda coverage remain pending.
