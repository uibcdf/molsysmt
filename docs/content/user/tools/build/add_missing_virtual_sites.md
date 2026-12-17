(Tutorial_Add_missing_virtual_sites)=
# Add missing virtual sites

Some explicit water models place charges at positions defined by the oxygen
and hydrogen coordinates. Prepare those sites before parameterizing a system
whose water groups already contain O, H and both O–H bonds.

:::{admonition} API documentation
{func}`molsysmt.build.add_missing_virtual_sites`
:::

:::{versionadded} 1.0.0
This operation is experimental and requires OpenMM.
:::

## Preparing existing waters

Choose the force field and water model that you will use for parameterization.
Select one structure if your system contains several. The input needs one
chemical state and whole water groups in the supplied periodic image.

| Force field | Water model | Added site names |
| --- | --- | --- |
| `AMBER14` | [TIP4P-EW](https://doi.org/10.1063/1.1683075) | `M` |
| `CHARMM36` | [TIP5P](https://doi.org/10.1063/1.481505) | `LP1`, `LP2` |

```python
import numpy as np
import molsysmt as msm

# Use the bundled three-point water geometry as a starting configuration.
box = msm.pyunitwizard.quantity(np.eye(3), "nm")
molsys = msm.build.make_water_box(box)

result = msm.build.add_missing_virtual_sites(
    molsys, water_model="TIP4P-EW", forcefield="AMBER14", return_report=True
)
prepared = result["molecular_system"]
report = result["report"]
```

The result is an independent `MolSys`. Only water groups are submitted to
OpenMM's `Modeller.addExtraParticles`. The geometry is determined by the
selected template and the supplied O/H positions. Existing sites are kept
when their names and coordinates match within $10^{-6}$ nm. Correct
incompatible sites or split waters before retrying.

## What is kept and what is dropped

The retained atoms keep their IDs, coordinates and chemical assignments.
Their positions in the atom inventory may change. Use
`report["atom_map"]["source_to_output_atom_indices"]` to locate them in
`prepared`. Each new site has an elementless inventory entry, no covalent
bonds and a value of `-1` in the inverse map. The report also gives the
original structure index and the group indices examined. Adding unbonded
sites preserves the input's declaration of chemical connectivity completeness.

The prepared copy can be temporary. Pass `atom_maps=[report["atom_map"]]`
to {func}`molsysmt.third_party.openmm.build_parameterized_system` and use
`reference_molecular_system=molsys` when reading the particle table.
The {ref}`water pair example <Cookbook_OpenMM_virtual_sites>` keeps the
extra sites in the mechanical model of the original six atoms.

Adding sites invalidates evaluated interaction coverage on the result.
Atom-aligned observations and parameters that cannot cover the new sites
are dropped with a diagnostic. Use `attribute_policy="strict"` to require
that those attributes be preserved or decline the addition.

## Saving and parameterizing the result

H5MSM 1.0 saves the added inventory, positions and historical report,
including the template resources and the software that performed the
calculation. Use the same force field and model to recreate the mechanical
rules after loading.

```python
msm.h5msm.write(prepared, "water-tip4pew.h5msm")
restored = msm.convert("water-tip4pew.h5msm", to_form="molsysmt.MolSys")

system = msm.convert(
    restored, to_form="openmm.System", forcefield="AMBER14", water_model="TIP4P-EW"
)
```

The saved site coordinates describe the selected structure. If you change
the O/H positions, the virtual-site positions must be recomputed from the
template before use.

:::{seealso}
- {ref}`Tutorial_Make_water_box`
- {ref}`Tutorial_Get_engine_forcefield`
:::
