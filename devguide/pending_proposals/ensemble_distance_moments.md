---
summary: Reduce distances to per-pair counts and moments in bounded memory.
issue: MolI/molsysmt#791
status: partial
opened: 2026-12-27
closed:
verification: measured
area: [structure]
guard: tests/structure/test_ensemble_moments.py
normative: devguide/recorda_provenance.md
blocked_by: []
supersedes: []
---

# Reducing distances across selected structures

## What

Requested by [ElastNetMT #10](https://git.uibcdf.org/MolI/elastnetmt/issues/10).

The consumer currently reduces ordered blocks of distances. A reusable
operation can own accumulation and unit handling while ElastNetMT owns the
subsequent network and calibration.

## How

Run from MolSysMT `d39313d85` with Linux and Python 3.14.10.

```python
import molsysmt as msm
import numpy as np
from molsysmt.native import MolSys

molsys = MolSys(n_atoms=2)
xyz = np.zeros((2, 2, 3))
xyz[:, 1, 0] = [1, 3]
molsys.structures.append(coordinates=msm.pyunitwizard.quantity(xyz, "nm"))
for rows in [[0, 1], [1, 0, 1]]:
    values = msm.structure.get_distances(
        molsys, selection=[[0, 1]], pairs=True, structure_indices=rows, pbc=False
    )
    nm = msm.pyunitwizard.get_value(values, to_unit="nm")
    print(nm.shape, nm.mean(axis=0), nm.var(axis=0, ddof=0))
```

With a single pair the mean and population variance are 2 nm and 1 nm².
Repeating the 3 nm observation gives 7/3 nm and 8/9 nm². This tiny eager
example supplies a reference only. The standard distance operation still
produces one value per requested observation.

## Why

Use the shared chunk executor and a mergeable centered sum for each mapped
pair. Preserve explicit pairs, two-population orientation and source axes.
Declare the denominator and missing-data policy. Report coverage separately
from variance, especially for empty and singleton inputs. Compare constant,
permuted and repeated requests across block sizes, units and minimum-image
boxes. Admit accumulator and output storage before reading blocks.

## Experimental implementation on 31 December 2026

`msm.structure.get_distance_statistics` has [provider controls](../../tests/structure/test_ensemble_moments.py).
Uses the chunk executor and the shared Rust minimum-image kernel. Ordered repeats give the 7/3 and 8/9 control. The budget check precedes Cartesian expansion.
Use `return_recorda=True` to recover the operation and inspect its
bounded outputs. The [user contract](../../docs/content/user/tools/structure/distance_family.md#ensemble-distances-and-directions)
defines the effective axes and limitations. Independent receipt in
[ElastNetMT #10](https://git.uibcdf.org/MolI/elastnetmt/issues/10)
remains separate.
