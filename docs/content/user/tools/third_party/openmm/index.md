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
