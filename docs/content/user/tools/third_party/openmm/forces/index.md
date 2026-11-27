# Custom External Forces

## Building an RMSD collective variable

Use {func}`molsysmt.third_party.openmm.forces.build_rmsd_force` with a reference
molecular system, its selected atoms and the total particle count of the target
OpenMM System. When preparation changed the order or size, supply
`particle_indices` in the same order as `reference_selection`.

The function returns a detached OpenMM `RMSDForce`. Add it with
`CustomCVForce.addCollectiveVariable` to define the bias energy. OpenMM computes
the aligned, unweighted RMSD in nanometers and its derivatives. Make the
molecule whole beforehand when coordinates span periodic images. Use
`return_report=True` to keep the index correspondence and reference metadata.

(Tutorial_OpenMM_Distance_restraints)=
## Building distance restraints between selections

Use {func}`molsysmt.third_party.openmm.forces.build_distance_restraint` to
restrain the distance between two weighted centers. An atom selection
can contain a single atom. The harmonic method penalizes deviations on
either side of `distance`. The flat-bottom method allows free movement
up to that radius and adds a quadratic penalty beyond it.

```python
restraint = msm.third_party.openmm.forces.build_distance_restraint(
    molsys,
    n_particles=system.getNumParticles(),
    selection=selection_A,
    selection_2=selection_B,
    distance="0.7 nm",
    force_constant="200 kJ/(mol*nm**2)",
    method="flat_bottom",
    pbc=True,
    force_group=7,
)
force_index = system.addForce(restraint)
```

The example assumes that `molsys` and `system` share the same positional atom
axis. If preparation changed the order or particle count, supply
`particle_indices` and `particle_indices_2` in the order of the source
selections. With `return_report=True`, the result retains the full
correspondence and the effective weights.

Equal weights give a geometric center. Use `weights="masses"` and
`weights_2="masses"` to assign standard atomic masses to the source atoms, or
provide arrays for weights from another model. With periodicity, keep the atoms of each
selection whole in one image. OpenMM applies the minimum-image convention
to the separation of the resulting centers. Add the detached force
before creating the Context and query its force group to isolate the
restraint energy.

The flat-bottom potential follows the [OpenMMTools reference](https://openmmtools.readthedocs.io/en/stable/api/generated/openmmtools.forces.FlatBottomRestraintForce.html).
OpenMM computes energies and forces through `CustomCentroidBondForce`.

## Force and restraint tools

| Force / Restraint | Description |
| :--- | :--- |
| [add_allowed_plane_region](add_allowed_plane_region.ipynb) | Constraining atoms to a half-space bounded by a 3D plane using custom OpenMM forces |
| [add_allowed_z_region](add_allowed_z_region.ipynb) | Constraining atoms within a specific Z-coordinate slab using custom OpenMM forces |
| [add_constant_force](add_constant_force.ipynb) | Applying constant pulling or pushing force vectors to target atoms in OpenMM simulations |
| [add_forbidden_plane_region](add_forbidden_plane_region.ipynb) | Preventing atoms from entering a half-space bounded by a 3D plane in OpenMM |
| [add_forbidden_z_region](add_forbidden_z_region.ipynb) | Repelling atoms from entering a specific Z-coordinate slab in OpenMM simulations |
| [add_harmonic_bond_force](add_harmonic_bond_force.ipynb) | Adding harmonic bond interaction potentials between specific atom pairs in OpenMM |
| [add_plane_harmonic_restraint](add_plane_harmonic_restraint.ipynb) | Restraining atoms to lie on a 2D plane with harmonic potential wells in OpenMM |
| [add_point_harmonic_restraint](add_point_harmonic_restraint.ipynb) | Tethering atoms to target 3D Cartesian coordinates with harmonic positional restraints |
| {ref}`build_distance_restraint <Tutorial_OpenMM_Distance_restraints>` | Restraining the distance between two weighted centers with an OpenMM force |
| [pin_atoms](pin_atoms.ipynb) | Freezing atom positions by setting their masses to zero in OpenMM simulation systems |

```{eval-rst}
.. toctree::
   :maxdepth: 2
   :hidden:

   add_allowed_plane_region.ipynb
   add_allowed_z_region.ipynb
   add_constant_force.ipynb
   add_forbidden_plane_region.ipynb
   add_forbidden_z_region.ipynb
   add_harmonic_bond_force.ipynb
   add_plane_harmonic_restraint.ipynb
   add_point_harmonic_restraint.ipynb
   pin_atoms.ipynb
```
