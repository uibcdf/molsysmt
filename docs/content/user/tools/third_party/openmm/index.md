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

### Setting the reaction field

For a mapped system with one standard OpenMM `NonbondedForce`, use
`reaction_field_dielectric` with `CutoffNonPeriodic` or `CutoffPeriodic`.
Supply a positive finite number. The default `None` leaves the force-field
recipe untouched. An explicit request with implicit solvent, a missing or
ambiguous force, or an incompatible electrostatics method fails.

Inspect `model["report"]["reaction_field_dielectric"]`. The fields
`requested`, `effective` and `applicable` distinguish an omitted argument
from a request equal to the default. An inapplicable setting has
`effective=None` even if OpenMM stores a number on the force. On a
compatible model check the value against the nonbonded entry in
{func}`molsysmt.molecular_mechanics.get_model_recipe` before creating
the Context. See {ref}`Cookbook_Permuting_Export_Order`.

## Export prepared atoms in particle order

Pass the complete native MolSys directly, even when hydrogens appear after
the heavy atoms of every group. The builder exports one selected structure.
It preserves the input, group indices, chain indices and the source order
within each group. An already compatible atom axis uses `particle_order="identity"`.
Otherwise `particle_order="group_index"` records a stable permutation into
declared group order using {func}`molsysmt.basic.permute_atoms`.

Use the returned coordinates with the returned OpenMM System. To process
particle data, read `model["report"]["atom_map"]`.

| Map key | Use |
| --- | --- |
| `source_to_output_atom_indices` | Look up the particle for a prepared atom. Index particle data by this vector to recover the prepared order. |
| `output_to_source_atom_indices` | Look up the prepared atom for a particle. Index prepared data by this vector to obtain particle order. |

The builder verifies the atom labels and membership, coordinates and mapped
bond endpoints of the chosen chemical state. A successful direct export has
one particle per prepared atom, an empty `omitted_atom_indices` and a verified
`n_mapped_bonds`. With `atom_maps`, the separate composed `source_atom_map`
can contain absent correspondences from earlier stages. Check for negative
indices before using a composed map to index an array.

Each prepared group must be nonempty and belong to one chain. Groups must
follow the declared chain order to keep both axes intact. An incompatible
inventory raises `StructuralInconsistencyError`. Repair the designated source
membership before retrying. Matching parameters still requires a compatible
force field. See {ref}`Cookbook_Permuting_Export_Order` for a worked example
and {ref}`Tutorial_Local_energy_minimization` for mapped writeback.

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
