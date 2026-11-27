# OpenMM

MolSysMT provides zero-friction interoperability bridges, custom simulation forces, hardware platform diagnostics, and specialized trajectory reporters for the OpenMM molecular dynamics engine.

## Building a mapped model from prepared chemistry

Use {func}`molsysmt.third_party.openmm.build_parameterized_system` when a
prepared native MolSys needs an explicit OpenMM template for a group. Supply
the group's positional index and the required template name. For example, the
CHARMM36 resources shipped with OpenMM include the CGenFF `BENZ` template for
benzene. The input must already contain all 12 ligand atoms and their bonds,
and the receptor must match the same force-field recipe.

```python
model = msm.third_party.openmm.build_parameterized_system(
    molsys, {benzene_group_index: "BENZ"}, forcefield="CHARMM36",
    chemical_state="structure",
)
context = msm.convert(
    model["system"], to_form="openmm.Context",
    coordinates=model["coordinates"], platform="Reference",
)
```

You can supply compatible XML files through `parameter_files` and choose a
registered solvent model. The report records the selected state and structure,
template names, force-field resources and OpenMM version. Its `atom_map`
connects prepared atom indices to particles. Compose it with the maps from
earlier preparation to locate observed atoms and identify additions.

## Using a configured integrator

Pass an unbound OpenMM Integrator to `msm.convert(..., to_form="openmm.Context")`
when you need exact settings such as the random seed. OpenMM binds that
instance to the returned context. Each additional context needs a separate
unbound integrator.

```python
from openmm import LangevinMiddleIntegrator, unit

integrator = LangevinMiddleIntegrator(
    300 * unit.kelvin, 1 / unit.picosecond, 2 * unit.femtosecond
)
integrator.setRandomNumberSeed(7)
context = msm.convert(molsys, to_form="openmm.Context", structure_indices=0,
                      integrator=integrator, platform="Reference")
```

With a configured instance, supply temperature, friction and time step to
the OpenMM constructor. MolSysMT's convenience arguments for those settings
go with the named integrator route.

| Section | Description |
| :--- | :--- |
| [Forces](forces/index.md) | Custom external forces, geometric half-space constraints, and harmonic restraints for OpenMM Systems |
| [Platforms](platforms/index.md) | Hardware acceleration platform discovery, device properties, and loading diagnostics |
| [Reporters](reporters/index.md) | In-memory, binary disk, and progress bar trajectory reporters for OpenMM Simulations |

```{eval-rst}
.. toctree::
   :maxdepth: 2
   :hidden:

   forces/index.md
   platforms/index.md
   reporters/index.md
```
