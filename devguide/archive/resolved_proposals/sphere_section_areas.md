---
summary: Measure union areas of molecular sphere sections over finite plane patches.
issue: MolI/molsysmt#823
status: resolved
opened: 2026-12-29
closed: 2026-12-31
verification: measured
area: [structure, pbc, geometry]
guard: tests/structure/test_get_sphere_section_areas.py::test_oblique_triclinic_patch_against_explicit_periodic_images
normative:
blocked_by: []
supersedes: []
---

# Measuring the union of molecular sphere sections

## What

[MembraneMT](https://git.uibcdf.org/MolI/molsysmt/issues/823) needs a
general measurement for supplied planes and radii. The experimental
[public operation](../../../molsysmt/structure/get_sphere_section_areas.py)
in `ca5f32148` returns areas and numerical bounds for the selected
structures and patches. The consumer chooses the leaflet planes, the
radius convention and the interpretation of occupied area.

## How

A corner and two full edge vectors define the finite measurement domain.
For a periodic section, use the nearest image in the three-dimensional
cell. Two cell edges give a lateral repeat. An oblique plane uses the
specified parallelogram, even when the plane itself has no finite repeat.
Shared origins and vectors can be broadcast along the selected structure
axis. The radius vector follows the selected atom order.

The [reducer](../../../molsysmt/structure/_sphere_sections.py) uses the
Rust neighbor list on at most 16,384 centers at a time. For each center,
the maximum over atoms of radius minus distance is a signed margin.
This maximum changes by at most the distance traveled. Let $d$ be the
farthest tile corner distance. Margins at least $d$ establish full coverage.
Margins below $-d$ establish absence. The estimate counts margins at
least zero. This gives a lower bound, estimate and upper bound in
squared length units. A single row contributes at most once to each count.
These bounds concern sampling for the supplied spheres.

## Reproduction

The [tests](../../../tests/structure/test_get_sphere_section_areas.py)
compare the known area of a sphere cut at half its radius, the intersection
of two disks, a clipped disk and a finite oblique patch against explicitly
enumerated triclinic images. Other controls exercise a duplicate across two
seams, rigid rotation, empty planes, unit conversion, refinement, selected
structure repetitions, missing cells, memory limits and Recorda reopening.

On Linux with Python 3.14.10 and isolated Recorda `90017534c`, 284 tests
and doctests passed. Eight cases required quantities, one unyt and one
Astropy. The low-budget control deliberately triggers a memory pressure
warning. The two user guide examples and the coincident-copy cookbook
example also executed.

```bash
python -B -m pytest --receptor=llm -q -m "not network" \
    tests/structure/test_get_sphere_section_areas.py tests/structure/test_get_steric_overlaps.py \
    tests/structure/test_get_least_squares_plane.py tests/structure/get_neighbors \
    tests/structure/test_get_circular_statistics.py tests/basic/test_recorda_call_provenance.py \
    tests/pbc/test_unit_bearing_arrays.py --doctest-modules \
    molsysmt/structure/get_sphere_section_areas.py --tb=short
```

### MembraneMT control

The consumer's local 2K9J overlay and preview were read from its
`build/orientation-preview` directory. The inputs are identified by their
SHA-256 digests.

| Input | SHA-256 |
| --- | --- |
| `overlay.h5msm` | `9c1ff016eecfa84c2b609c6e5e65e4ed3ba5676cb0797fc20f3a3a1b96d0e56f` |
| `preview.json` | `31f1715e2db6603537ba75c8d2952be46cb056999671f2dd297f963709004c0a` |

The source map supplies 1,413 protein atoms. The cell is orthogonal
and the 192 phosphates define the midplane. Use the first upper phosphate
for the lateral origin and the signed depths saved by MembraneMT.
Both patches have 324 × 324 tiles. All six values matched the preview
exactly in this replay.

| Plane | Lower bound (nm²) | Area (nm²) | Upper bound (nm²) |
| --- | ---: | ---: | ---: |
| Upper | 1.2849580460295689 | 1.5768805535741506 | 1.8756644875781134 |
| Lower | 1.2101061210181379 | 1.5350882287761014 | 1.8394860571559217 |

```python
from pathlib import Path
import json
import numpy as np
import molsysmt as msm
from molsysmt import pyunitwizard as puw

folder = Path("../membranemt/build/orientation-preview")
overlay = msm.h5msm.read(folder / "overlay.h5msm")
preview = json.loads((folder / "preview.json").read_text())
foot = preview["footprints"]
atoms = [v[1] for v in preview["source_maps"]["protein"]["atom_correspondence"]]
cell = puw.get_value(msm.get(overlay, box=True), to_unit="nm")[0]
xyz = puw.get_value(msm.get(overlay, coordinates=True), to_unit="nm")[0]
phosphates = msm.select(overlay, 'atom_name=="P"')
origin = xyz[phosphates[0]].copy()
origin[2] = xyz[phosphates, 2].mean()
origins = origin + np.asarray(foot["depths"]["values"])[:, None] * [0, 0, 1]
radii = msm.physchem.get_atomic_radius(overlay, selection=atoms, definition="vdw")
result = msm.structure.get_sphere_section_areas(
    overlay, puw.quantity(origins, "nm"), puw.quantity(cell[:2], "nm"),
    radii, selection=atoms, pbc=True, grid_spacing="0.025 nm"
)
for j, side in enumerate(("upper", "lower")):
    low, high = foot["bounds"][side]["values"]
    expected = [low, foot[side]["values"], high]
    measured = [puw.get_value(result[k], to_unit="nm**2")[0, j]
                for k in ("lower_bound", "area", "upper_bound")]
    np.testing.assert_array_equal(measured, expected)
```

## Resolution on 31 December 2026

[MembraneMT verified](https://git.uibcdf.org/MolI/molsysmt/issues/823#issuecomment-22985) both leaflets in one request. Its 88 controls include periodic images and overlapping disks. The provider measures area and uncertainty. MembraneMT retains the inventory decision.
The focused Linux/Python 3.14 replay passed the provider regression tests.
