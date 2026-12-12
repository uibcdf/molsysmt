(Cookbook_Summarizing_Torsions)=
# Summarize backbone torsions across structures

*Keeping one direction and effective denominator per quartet.*

Different backbone torsions can occupy different conformations. Keep each
quartet separate when you summarize an ensemble. This example uses a zero
weight to omit one structure from the average while retaining its measured
angles in the valid counts.

:::{versionadded} Unreleased
:::

## Measure the same quartets across structures

```python
import molsysmt as msm
from molsysmt import pyunitwizard as puw

indices = [0, 7, 14, 21]
system = msm.convert(msm.systems["pentalanine"]["traj_pentalanine.h5msm"],
                     structure_indices=indices)
phi = msm.structure.get_dihedral_angles(system, phi=True, use_gpu=False)
assert phi.shape[0] == len(indices)
```

## Apply weights in structure order

The third selected structure has source index 14. In this example its
weight is zero for every quartet. If a measurement is missing, its NaN
removes the corresponding weight only for that column.

```python
weights = [1, 1, 0, 1]
for column in range(phi.shape[1]):
    report = msm.structure.get_circular_statistics(phi[:, column], weights=weights)
    mean = report["mean_direction"]
    degrees = None if mean is None else puw.get_value(mean, to_unit="degree")
    print(column, report["status"], degrees, report["resultant_length"],
          report["n_valid"], report["weight_sum"])
    assert report["n_valid"] == 4 and report["weight_sum"] == 3
```

Check the status before displaying a direction. When a Recorda journal is
needed, pass `return_recorda=True` and unpack `report, view`. Inspect
`view.operations[0]["outputs"]["circular_statistics"]` with output capture
enabled. Keep the original quartet mapping, structures and weights for replay.

:::{seealso}
:class: dropdown

**Related Tools & References**

- {ref}`Tutorial_Get_dihedral_angles`
- {ref}`Tutorial_Get_circular_statistics`
- {ref}`user-foundations-governance-quantities-and-units`
:::
