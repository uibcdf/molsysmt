# Molecular mechanics

MolSysMT provides a unified Pythonic interface for molecular mechanics operations—including potential energy calculations, energy minimizations, atomic force evaluations, and parameter definitions.

:::{note} Molecular Mechanics Backend Philosophy
Native particle charge checks and pair inspection can run directly on stored parameters. Energy and force calculations use simulation engines such as **OpenMM**. Verify that the selected adapter supports your model before executing a calculation.
:::

For AMBER files with a known particle map, see
{ref}`mapped models in the OpenMM bridge <Tutorial_Import_Amber_Model>`.

|      |      |
| :--- | :--- |
| [Get degrees of freedom](get_degrees_of_freedom.ipynb) | Calculating mechanical degrees of freedom for parameterized systems |
| [Get engine forcefield](get_engine_forcefield.ipynb) | Translating force field specifications into engine parameter definitions |
| [Get model recipe](get_model_recipe.md) | Inspecting requested controls and compiled physical settings without an execution context |
| [Check particle charge](check_particle_charge.md) | Comparing the complete particle charge with a declared or chemical reference |
| [Get forces](get_forces.ipynb) | Extracting atomic force vectors and magnitudes from force fields |
| [Resolve partition energies](get_non_bonded_partition_energies.md) | Summing Coulomb and Lennard-Jones terms between disjoint native or prepared atom sets |
| [Inspect pair parameters](get_non_bonded_pair_parameters.md) | Mapping OpenMM nonbonded exceptions and effective parameters to prepared atoms |
| [Get non-bonded potential energy](get_non_bonded_potential_energy.ipynb) | Calculating non-bonded interaction energies across selections or group sets |
| [Get potential energy](get_potential_energy.ipynb) | Evaluating total potential energy and force field energy components |
| [Potential energy minimization](potential_energy_minimization.ipynb) | Relaxing molecular structures to local potential energy minima |
| [Minimize a selection with fixed surroundings](local_energy_minimization.md) | Updating only declared mobile atoms with an explicit physical model |
| [Run dynamics steps](run_steps.md) | Advancing a live OpenMM simulation and capturing its final structure |

```{eval-rst}
.. toctree::
   :maxdepth: 2
   :hidden:

   get_degrees_of_freedom.ipynb
   get_engine_forcefield.ipynb
   get_model_recipe.md
   check_particle_charge.md
   get_forces.ipynb
   get_non_bonded_pair_parameters.md
   get_non_bonded_partition_energies.md
   get_non_bonded_potential_energy.ipynb
   get_potential_energy.ipynb
   potential_energy_minimization.ipynb
   local_energy_minimization.md
   run_steps.md
```
