(Tutorial_Get_circular_statistics)=
# Summarize periodic angles

*Measuring the mean direction and concentration of one angular series.*

The arithmetic mean of +179° and −179° is zero, almost half a turn away
from both measurements. Represent each angle by a unit vector and average
the vectors. The direction of the average is the circular mean. Its length
describes how closely the directions agree.

:::{admonition} API documentation
:class: dropdown

See {func}`molsysmt.structure.get_circular_statistics` for the return fields.
:::

## Basic usage

Keep the angular unit attached. This example includes an undefined torsion
between two observations close to the wrap boundary.

```python
import numpy as np
import molsysmt as msm
from molsysmt import pyunitwizard as puw

angles = puw.quantity([179, np.nan, -179], "degrees")
summary = msm.structure.get_circular_statistics(angles)
degrees = puw.get_value(summary["mean_direction"], to_unit="degrees")
np.testing.assert_allclose(degrees, 180)
assert summary["n_samples"] == 3 and summary["n_valid"] == 2
assert summary["resultant_length"] > 0.999
```

Pass one scalar, vector or column with explicit degrees or radians.
For multiple quartets, choose a column such as `angles[:, 0]`.
The mean follows your active angular unit and lies in (−180°, 180°] or
the equivalent radian interval. The dimensionless mean resultant length
ranges from zero to one. Near one, angles point in nearly the same direction.
Near zero, opposing clusters can cancel even when each cluster is tight.

## Interpreting missing or opposing observations

| Status | Interpretation | Mean direction | Resultant length |
| --- | --- | --- | --- |
| `evaluated` | Positive weight and length above the tolerance | Quantity | Measured |
| `no_valid_samples` | Empty input or only NaNs | None | None |
| `zero_weight` | All finite angles have zero weight | None | None |
| `undefined_direction` | Length at or below `zero_tolerance` of 1e-12 | None | Measured |

```python
opposite = msm.structure.get_circular_statistics(puw.quantity([0, 180], "degree"))
assert opposite["status"] == "undefined_direction"
assert opposite["mean_direction"] is None and opposite["weight_sum"] == 2
```

Use NaN for missing angles. Infinite angles are invalid. Pass any weights
as a unit-free vector of finite, non-negative numbers in the original
sample order. A NaN angle excludes its weight. A finite angle with zero
weight contributes to `n_valid` and is omitted from `n_used`.
`weight_sum` is the sum over used positions. Equal weighting is the default.

## Checking one pentalanine torsion

Plot the individual structures alongside the mean to see whether a single
direction represents the series well.

```python
import matplotlib.pyplot as plt

indices = list(range(0, 500, 5))
system = msm.convert(msm.systems["pentalanine"]["traj_pentalanine.h5msm"],
                     structure_indices=indices)
phi = msm.structure.get_dihedral_angles(system, phi=True, use_gpu=False)
series = phi[:, 1]
stats = msm.structure.get_circular_statistics(series)
fig, ax = plt.subplots()
ax.scatter(indices, puw.get_value(series, to_unit="degrees"), s=12)
if stats["mean_direction"] is not None:
    ax.axhline(puw.get_value(stats["mean_direction"], to_unit="degrees"),
               color="tab:orange", label="Circular mean")
    ax.legend()
ax.set(xlabel="Source structure index", ylabel="Second phi angle (degrees)",
       ylim=(-180, 180))
plt.show()
```

:::{note}
:class: dropdown

Find the source trajectory in {ref}`Demo Systems <user-foundations-entrance-demo-systems>`.
:::

:::{seealso}
:class: dropdown

**Related Tools & References**

- {ref}`Tutorial_Get_dihedral_angles`
- {ref}`Cookbook_Summarizing_Torsions`
- {ref}`user-foundations-governance-quantities-and-units`
:::
