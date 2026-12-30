# Periodic boundary conditions

Box calculations accept length quantities. An array with attached
units keeps its physical scale. Where a function accepts a plain
NumPy array, its lengths are in nanometers. See
{ref}`checking a box scale <cookbook-box-scale>` and
{ref}`the optional backend guidance <user-foundations-governance-quantities-and-units>`.

|      |      |
| :--- | :--- |
| [Get angles from box](get_angles_from_box.ipynb) | Getting the angles of a PBC box |
| [Get box from lengths and angles](get_box_from_lengths_and_angles.ipynb) | Getting the PBC box defined by its lengths and angles |
| [Get box with shape](get_box_with_shape.ipynb) | Constructing a PBC box matrix for a given shape |
| [Crystal symmetry and neighbors](crystal_neighbors.md) | Reading crystallographic operations and mapping neighboring images |
| [Get lengths and angles from box](get_lengths_and_angles_from_box.ipynb) | Getting the lengths and angles of a PBC box |
| [Get lengths from box](get_lengths_from_box.ipynb) | Getting the lengths of a PBC box |
| [Get shape from angles](get_shape_from_angles.ipynb) | Classifying the mean angles across structures |
| [Get shape from box](get_shape_from_box.ipynb) | Classifying the mean angles derived from box vectors |
| [Get volume from box](get_volume_from_box.ipynb) | Getting the volume of a PBC box |
| [Get volume from lengths and angles](get_volume_from_lengths_and_angles.ipynb) | Getting the volume of a PBC box defined by its lengths and angles |
| [Has PBC](has_pbc.ipynb) | Checking if a molecular system has PBC |
| {ref}`Reduce a triclinic box <Tutorial_Reduce_triclinic_box>` | Changing to an equivalent lattice basis with smaller tilt |
| [Unwrap](unwrap.ipynb) | Unwrapping coordinates across periodic boundaries to restore spatial continuity |
| [Wrap to MIC](wrap_to_mic.ipynb) | Wrapping coordinates into the Minimum Image Convention (MIC) box |
| [Wrap to PBC](wrap_to_pbc.ipynb) | Wrapping coordinates into the primary periodic unit cell |

(Tutorial_Reduce_triclinic_box)=
## Reducing a triclinic box

Use {func}`molsysmt.pbc.reduce_triclinic_box` when a receiving program
requires smaller tilt components. The rows must already form a lower
triangular matrix with a positive diagonal. The integer basis change
preserves all periodic translations, the cell volume and the Cartesian axes.
The returned quantity follows your active PyUnitWizard length standard.

```python
import molsysmt as msm

box = msm.pbc.get_box_from_lengths_and_angles(
    "[2, 2, 3] nm", "[90, 90, 30] degrees"
)
result = msm.pbc.reduce_triclinic_box(box, return_report=True)
reduced_box = result["box"]
old_to_new = result["report"]["inverse_basis_transform"]
```

The original second row is approximately `[1.732051, 1, 0] nm`.
Subtracting the first row gives `[-0.267949, 1, 0] nm`. The lengths and
angles measured from these rows can change, while the lattice represented
by them stays equivalent.

Use `basis_transform` to construct the new rows from the old rows.
For a row of fractional coordinates or integer image coefficients, multiply
on the right by `inverse_basis_transform` to express the same point or
translation in the new basis. Coordinate and velocity vectors already in
Cartesian units stay in their original axes. A tilted orientation requires
a coordinated rotation of the cell, positions and vector quantities before
basis reduction. See {ref}`Exporting a periodic box to OpenMM <Tutorial_OpenMM_periodic_box_export>`.

```{eval-rst}
.. toctree::
   :maxdepth: 2
   :hidden:

   get_angles_from_box.ipynb
   get_box_from_lengths_and_angles.ipynb
   get_box_with_shape.ipynb
   crystal_neighbors.md
   get_lengths_and_angles_from_box.ipynb
   get_lengths_from_box.ipynb
   get_shape_from_angles.ipynb
   get_shape_from_box.ipynb
   get_volume_from_box.ipynb
   get_volume_from_lengths_and_angles.ipynb
   has_pbc.ipynb
   unwrap.ipynb
   wrap_to_mic.ipynb
   wrap_to_pbc.ipynb
```
