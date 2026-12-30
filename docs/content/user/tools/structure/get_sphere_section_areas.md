(Tutorial_Get_sphere_section_areas)=
# Measure sphere sections

{func}`molsysmt.structure.get_sphere_section_areas` measures how much
of a finite plane patch lies inside at least one atomic sphere. Specify
the corner and two edge vectors in length units. The vectors span a
parallelogram and may be oblique. The result gives one area and two
numerical bounds per selected structure and plane.

## Check a known area

Cut a sphere of radius 1 nm at a distance of 0.5 nm from its center.
The section has area $3\pi/4$ nm². A second plane misses the sphere.

```python
import numpy as np
import molsysmt as msm
from molsysmt import pyunitwizard as puw

molsys = puw.quantity([[[0, 0, 0.5]]], "nm")
origins = puw.quantity([[-1, -1, 0], [-1, -1, 3]], "nm")
vectors = puw.quantity([[2, 0, 0], [0, 2, 0]], "nm")
result = msm.structure.get_sphere_section_areas(
    molsys, origins, vectors, "1 nm", grid_spacing="0.2 angstrom"
)
lower, area, upper = (
    puw.get_value(result[key], to_unit="nm**2")
    for key in ("lower_bound", "area", "upper_bound")
)
assert lower[0, 0] <= 3 * np.pi / 4 <= upper[0, 0]
assert upper[0, 1] == 0
assert result["grid_shape"].tolist() == [[[100, 100], [100, 100]]]
```

Each tile contributes once. The estimate counts covered centers.
The lower bound counts tiles guaranteed to be covered by a sphere.
The upper bound includes every tile that could intersect a sphere.
The distance from a tile center to its farthest corner bounds the change
in the distance to any sphere center. Refining the grid reduces this
distance. The bounds describe sampling resolution for the supplied radii.

## Measure an assembly

Select heavy atoms in the bundled alanine dipeptide and use their
van der Waals radii. Sample parallel planes through the molecule.
The shaded band shows the lower and upper area limits.

```python
import matplotlib.pyplot as plt

molsys = msm.convert(msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"])
atoms = msm.select(molsys, 'atom_type != "H"')
radii = msm.physchem.get_atomic_radius(molsys, selection=atoms, definition="vdw")
xyz = puw.get_value(msm.get(molsys, selection=atoms, coordinates=True), to_unit="nm")[0]
center = xyz.mean(axis=0)
depths = np.linspace(-0.6, 0.6, 25)
origins = center - [1, 1, 0] + depths[:, None] * [0, 0, 1]
result = msm.structure.get_sphere_section_areas(
    molsys, puw.quantity(origins, "nm"), vectors, radii,
    selection=atoms, structure_indices=[0], grid_spacing="0.025 nm"
)
low, values, high = (
    puw.get_value(result[key], to_unit="nm**2")[0]
    for key in ("lower_bound", "area", "upper_bound")
)
fig, ax = plt.subplots()
ax.fill_between(depths, low, high, alpha=0.25, label="Grid bounds")
ax.plot(depths, values, label="Covered area")
ax.set(xlabel="Offset from center (nm)", ylabel="Area (nm²)")
ax.legend()
plt.show()
```

## Choose a periodic domain

Set `pbc=True` to use the shortest distance to the periodic images
in the source cell. You can supply an explicit `box` with length units.
A patch spanning two cell vectors measures one lateral cell. An oblique
patch measures the area inside its own boundary. If the patch spans
several cells, each distinct point in the patch contributes separately.

Supply an origin for each plane or a leading axis of selected
structures for moving planes. A shared pair of edge vectors works for
all planes. Repeated structure positions keep their requested order.
A radius vector follows the atom selection. The report gives the
effective geometry and grid spacing. Use `return_recorda=True` to
capture the calculation and its selected axes.
