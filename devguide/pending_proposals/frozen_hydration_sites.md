---
summary: Support assignment of explicit waters to frozen spatial hydration sites across trajectory intervals.
issue: MolI/molsysmt#816
status: partial
opened: 2026-12-28
closed:
verification: measured
area: [structure, pbc, physchem]
guard: devtools/tests/test_replay_galectin_hydration_sites.py
normative:
blocked_by: []
supersedes: []
---

# Assigning water oxygens to frozen centers

## What

[PharmacophoreMT #204](https://git.uibcdf.org/MolI/pharmacophoremt/issues/204)
asks whether a hydration position stays occupied as specific hydrogen
bonds change. `msm.physchem.get_water_sites` identifies neutral molecules
with explicit O–H–H triples. The first column of `water_atom_indices`
identifies the oxygen on the source atom axis. A spatial position has
its own identity and can have different occupants at different times.

In [the galectin example](https://git.uibcdf.org/MolI/pharmacophoremt/src/commit/2e7115490f0f48be07db72682befb5e7f484596e/docs/content/validation/galectin_hydration_sites.md),
the aligned observations and frozen centers are already available.
MolSysMT can calculate the full center-by-oxygen distance matrix for
these data. The conflict rules below belong to this comparison. They
remain separate from chemical recognition and the interpretation of
directed paths.

## How

Use the [fixed inputs](https://git.uibcdf.org/MolI/molsysmt/issues/816#issuecomment-21544)
in a single directory. Run the following Python code there with
[3421b2690](https://git.uibcdf.org/MolI/molsysmt/commit/3421b269031b2cb2afd8d941aadc22a7a6537d2c).
The original observation columns are structure position, oxygen atom
index, three aligned coordinates in millionths of a nanometer and
three image offsets. Select rows on the first column to retain the
source positions and offsets together. The archived coordinates already
include imaging and alignment. Applying a second periodic operation in
this coordinate system could change assignments.

Use an inclusive radius. Preserve all candidate hits. In this particular
archive, −1 means an assessed center with no water in range. A null
assignment means several waters are in range or a single water can
occupy more than one center. Missing geometry or a missing observation
set stops this replay. In a general analysis an unassessed structure
must remain distinct from an empty site.

```python
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import molsysmt as msm
from molsysmt.native import Structures

def points(xyz_nm, box_nm=None):
    xyz = msm.pyunitwizard.quantity(np.asarray(xyz_nm, dtype=float)[None], "nm")
    if box_nm is None:
        return Structures(coordinates=xyz)
    box = msm.pyunitwizard.quantity(np.asarray(box_nm, dtype=float)[None], "nm")
    return Structures(coordinates=xyz, box=box)

def distances_nm(a, b, box_nm=None):
    out = msm.structure.get_distances(
        points(a, box_nm), molecular_system_2=points(b, box_nm),
        pbc=box_nm is not None,
    )
    return msm.pyunitwizard.get_value(out, to_unit="nm")[0]

def occupants(d_nm, oxygen_ids, radius_nm):
    assert np.isfinite(d_nm).all() and 0 < radius_nm < np.inf
    assert d_nm.shape[1] == len(set(oxygen_ids)) == len(oxygen_ids)
    hits = d_nm <= radius_nm
    rows = []
    for row in hits:
        ids = oxygen_ids[row]
        if ids.size == 0:
            rows.append(-1)
        elif ids.size == 1 and hits[:, row].sum() == 1:
            rows.append(int(ids[0]))
        else:
            rows.append(None)
    return rows, hits

ids = np.array([13, 41])
centers = [[0, 0, 0], [0.5, 0, 0]]
xyz = [[0.04, 0, 0], [0.54, 0, 0]]
d0 = distances_nm(centers, xyz, np.eye(3))
d1 = distances_nm(centers, np.asarray(xyz) + [1, 0, 0], np.eye(3))
np.testing.assert_allclose(d0, d1, atol=1e-12, rtol=0)
assert occupants(d0, ids, 0.12)[0] == [13, 41]
assert occupants(d1, ids[::-1], 0.12)[0] == [41, 13]
assert occupants(np.array([[0.12, 1], [1, 1]]), ids, 0.12)[0] == [13, -1]
assert occupants(np.array([[0.1, 0.1], [0.1, 1]]), ids, 0.12)[0] == [None, None]

npz = Path("galectin_water_positions_20261228.npz")
report = Path("galectin_hydration_sites_20261228.json")
assert sha256(npz.read_bytes()).hexdigest() == "33c4397f8f249f105e4c14cdcaa6ef05ca3ee8abcd62e440dd2ab0cc6ba59130"
assert sha256(report.read_bytes()).hexdigest() == "8dbab39309c37f5a6ad3b93e354ced1ccd81d2ca2f0aa955ad92d68d679865aa"
data = json.loads(report.read_text())
assert data["first_reserved"] == 21 and len(data["time_ps"]) == 41
totals = {"fit": Counter(), "reserved": Counter()}
with np.load(npz, allow_pickle=False) as archive:
    for fit_name in ("local", "all"):
        fit = data["fits"][fit_name]
        observations = archive[fit_name]
        for i, time_ps in enumerate(data["time_ps"]):
            selected = observations[observations[:, 0] == i]
            assert len(selected), (fit_name, i, time_ps)
            oxygen_ids = selected[:, 1]
            xyz = selected[:, 2:5] * 1e-6
            pocket = distances_nm(xyz, archive["ligand_nm"]).min(axis=1) <= 0.45
            assert pocket.sum() == fit["pocket_counts"][i]
            total = totals["fit" if i < data["first_reserved"] else "reserved"]
            for model in fit["maps"].values():
                d = distances_nm(model["centers_nm"], xyz)
                for cutoff, trial in model["trials"].items():
                    rows, hits = occupants(d, oxygen_ids, float(cutoff))
                    assert rows == trial["frames"][i]
                    outside = pocket & ~hits.any(axis=0)
                    assert outside.sum() == trial["unassigned"][i]
                    total["ambiguous"] += rows.count(None)
                    total["empty"] += rows.count(-1)
                    total["unique"] += len(rows) - rows.count(-1) - rows.count(None)

assert totals["fit"] == {"unique": 8117, "empty": 3329, "ambiguous": 83}
assert totals["reserved"] == {"unique": 4173, "empty": 6769, "ambiguous": 38}
```

### Fit from the original trajectory

The [source replay](../../devtools/scripts/replay_galectin_hydration_sites.py)
fits the maps independently of the saved observations. It reads the two
evidence files above only after freezing all eight maps. It never reads
the contact labels. Use the [original input and sample](https://git.uibcdf.org/MolI/pharmacophoremt/src/commit/2e7115490f0f48be07db72682befb5e7f484596e/devguide/archive/galectin_hydration_sites.md#evidence-and-replay)
and place the two fixed evidence files in `$evidence`. Run from the
MolSysMT checkout in an environment with OpenMM and SciPy.

```bash
root=/fast_data_2/MolI/pharmacophoremt/local_data
python -B -m devtools.scripts.replay_galectin_hydration_sites \
    --inputs "$root/phmt-galectin-inputs-20261228.RYN6154E/input" \
    --sample "$root/phmt-galectin-interval-20261228.BmIZ8Tl4/sample" \
    --evidence "$evidence"
```

1. Check all five SHA-256 values. Match atom names, elements and group
   indices between the PDB reference and the AMBER topology. This
   PRMTOP lacks the explicit formal charges required by
   `get_water_sites`. For this particular input only, verify the
   declared water groups, O–H–H inventory and every incident bond.
   This identifies 7,164 oxygen indices. It does not infer formal charges.
2. Keep the original step, time and structure index. Wrap each oxygen
   about the centroid of the 23 reference ligand heavy atoms with
   `msm.pbc.wrap_to_mic(..., compact=False)`. Store integer row-vector
   offsets so that `original + offset @ box` gives the imaged position
   before fitting. Use the same offset for both H atoms if needed.
   A separate translation of every oxygen by one box vector must change
   the offsets by exactly the opposite vector and restore the positions.
3. Use `msm.structure.least_rmsd_fit` on the eight declared local or
   all 138 protein alpha carbons and move the imaged oxygens with them.
   Keep the reference separate from the trajectory clock. Compare
   aligned positions rounded to six decimal places in nm. At this stage
   the distances are Cartesian. A second wrapping would change the map.
4. Fit only structures 0–20. Keep positions within 0.45 nm of a reference
   ligand heavy atom. For this comparison the two grids use 0.05 and
   0.075 nm spacing with a Gaussian width of 0.06 nm. The two complete
   linkage fits use `msm.structure.get_distance_clusters` with medoids
   at diameters 0.20 and 0.24 nm. Retain candidates within the pocket
   supported by at least five **distinct** structures within 0.12 nm,
   separated by at least 0.20 nm. Preserve center order, support indices
   and coordinates for each fit. These settings belong to the example.
5. Use all imaged oxygen positions on structures 21–40. Compare
   `msm.structure.get_distances` to each inclusive radius in nm.
   A missing or incomplete observation matrix returns no assessment for
   the structure. A complete matrix can yield an empty center, a single
   occupant or competing candidates. Preserve every competing index and
   every oxygen outside all spheres. The replay stops on missing evidence.
   A consumer that continues must exclude unassessed rows from its
   denominators.

To inspect an individual rigid fit in Recorda, pass `return_recorda=True`
to `least_rmsd_fit` and inspect the returned view with
`recorda.inspect_operation(view.journal_path, view.operation_id)`. Keep
the input hashes, offsets, support and assignments separately. The recipe
has no single end-to-end Recorda operation.

## Why

On Linux with Python 3.14, the two alignments, four maps and three radii
reproduced every recorded center assignment and all 984 counts of
unassigned pocket observations. The first 21 structures contributed
11,529 center observations across these alternatives. The last 20
contributed 10,980, including 4,173 single occupants, 6,769 empty centers
and 38 ambiguous assignments. These totals include repeated analyses of
the same structures. They cannot be used as independent sample counts.
The separate cubic control verifies the minimum-image distance after a
one-box translation. Swapping oxygen identities changes the occupants
while both centers stay occupied.

On 29 December the original trajectory reproduced all 3,756 archived
oxygen positions and image offsets, eight center sets and their support
indices. All 480 held-out counts of unassigned pocket observations and
all competing source lists agreed. Across the twelve alternatives per
alignment, the held-out results were as follows.

| Alignment | Single occupant | Empty | Ambiguous |
| --- | ---: | ---: | ---: |
| Local | 1,899 | 3,609 | 12 |
| All protein alpha carbons | 2,274 | 3,160 | 26 |

The [offline controls](../../devtools/tests/test_replay_galectin_hydration_sites.py)
exercise missing data, distinct support, conflicts, identity exchange,
image offsets and radius equality. Independent consumer reception remains
open. The consumer owns the pharmacophore interpretation.
