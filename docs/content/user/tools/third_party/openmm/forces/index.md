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

(Tutorial_OpenMM_Dihedral_restraints)=
## Restraining signed dihedrals

Use {func}`molsysmt.third_party.openmm.forces.build_dihedral_restraint` for
any ordered atom quartets. Supply the target vector in the same order.
With the default cosine, each term contributes $k[1-\cos(\theta-\theta_0)]$ with positive molar
energy $k$. The sign follows {func}`molsysmt.structure.get_dihedral_angles`.
At +179° relative to a target of −179° the shorter angular separation is
2°, even when `pbc=False`. The `pbc` option controls the use of periodic
images for spatial displacements.

Use the **forward** map from the parameterized model. A value of −1
marks an omitted atom and is allowed outside the restrained quartets.
Mapped particles must be unique. Without a map you declare identical
atom and particle positions. Equal counts alone cannot verify that claim.

```python
result = msm.third_party.openmm.forces.build_dihedral_restraint(
    molsys, model["system"].getNumParticles(),
    quartets=[[0, 1, 2, 3], [1, 2, 3, 4]],
    target_angles=msm.pyunitwizard.quantity([60, -120], "degrees"),
    amplitude="5 kJ/mol",
    atom_to_particle=model["report"]["atom_map"]["source_to_output_atom_indices"],
    pbc=False, force_group=30, return_report=True,
)
```

Replace these illustrative indices with quartets from your source. A scalar
angle applies to a single quartet. Each row must have four distinct atoms.
Rows can share atoms. A repeated row or its reversal would count the same
torsion twice and is rejected. The returned `force` is detached. Its
`report` retains both ordered axes, radians and kJ/mol in JSON-compatible
values. Attach the force to a separate System before creating a Context.
See {ref}`cookbook-delivering-coordinates` for a complete mapped example.

### Allowing a flat angular interval

Pass `potential="wrapped_harmonic"` with a stiffness and a half-width per
row. Omit `amplitude`. The signed difference $d$ wraps to $[-\pi,\pi)$,
so the energy is $k\max(|d|-w,0)^2/2$. Here $w$ is the half-width and
$k$ is shared by all terms. To reproduce a coefficient $C$ multiplying
the squared excess directly, pass $k=2C$ in matching angular units.

```python
q = msm.pyunitwizard.quantity
result = msm.third_party.openmm.forces.build_dihedral_restraint(
    molsys, model["system"].getNumParticles(),
    quartets=[[0, 1, 2, 3], [1, 2, 3, 4]],
    target_angles=q([0, 120], "degrees"), half_widths=q([0, 2.5], "degrees"),
    potential="wrapped_harmonic", stiffness="2000 kJ/mol/rad**2",
    atom_to_particle=model["report"]["atom_map"]["source_to_output_atom_indices"],
    force_group=30, return_report=True,
)
```

The first term penalizes any departure from its target. The second has
zero energy and force from 117.5° through 122.5°. Exactly opposite the
target, the derivative generally has two one-sided limits. The implementation
uses the negative-pi branch at equality. The report stores widths in radians
and stiffness in kJ/(mol rad²). Request `return_recorda=True` to inspect
`dihedral_restraint` in the operation record.

(Tutorial_OpenMM_Restraint_scales)=
## Releasing restraints independently

OpenMM shares a global parameter across forces with the same parameter
name. Force groups separate energy queries. If a plane and a pin both
use `k`, changing that parameter changes both energies. Keep the existing
helpers for intentional sharing. For independent changes, build each force
with its own `scale_parameter` suffix before creating the Context.

```python
import molsysmt as msm
import openmm as mm
from molsysmt.native import Structures

forces = msm.third_party.openmm.forces
reference = Structures(coordinates=msm.pyunitwizard.quantity(
    [[[0., 0., 0.], [0., 0., 0.]]], "nm"))
system = mm.System()
for mass in (12., 12.):
    system.addParticle(mass)

plane = forces.build_position_restraint(
    reference, 2, "200 kJ/mol/nm**2", "head", selection=[0],
    normal_vector=[0, 0, 1], force_group=1, return_report=True,
)
pin = forces.build_position_restraint(
    reference, 2, "200 kJ/mol/nm**2", "protein", selection=[1],
    force_group=2, return_report=True,
)
for restraint in (plane, pin):
    system.addForce(restraint["force"])

context = mm.Context(system, mm.VerletIntegrator(0.001),
                     mm.Platform.getPlatformByName("Reference"))
context.setPositions([[0., 0., 0.1], [0.2, 0., 0.]])
change = forces.set_restraint_scale(context, plane, 0.25)
assert context.getParameter(change["scale_parameter"]) == 0.25
assert context.getParameter(pin["report"]["scale_parameter"]) == 1.0
```

The plane energy falls from 1 to 0.25 kJ/mol while the pin stays at
4 kJ/mol. The suffix `head` gives the global parameter `msm_scale_head`.
Zero disables the penalty and one restores its original stiffness. Use
`change["previous_scale"]` to restore another stage. Each plane passes
through its atom's position in `structure_index`. With `pbc=True` the
plane uses periodic distance on the displacement projected onto its normal.

For mapped forces, supply the complete `atom_to_particle` vector. Only
unselected atoms may map to -1. The wrapped harmonic dihedral builder
accepts the same `scale_parameter` option for its entire set of terms.
The cosine profile has no such control. Keep each original force and
report together. The updater verifies force ownership, parameter uniqueness
and the complete force definition before setting a single live parameter.
It leaves System defaults intact. A trusted checkpoint for the same Context
can restore the live values. A newly built System needs its own forces.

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
| {ref}`build_dihedral_restraint <Tutorial_OpenMM_Dihedral_restraints>` | Restraining ordered atom quartets to explicit signed angles |
| {func}`molsysmt.third_party.openmm.forces.build_position_restraint` | Build mapped point or plane restraints with a dedicated scale |
| {func}`molsysmt.third_party.openmm.forces.set_restraint_scale` | Set and verify one live restraint multiplier |
| [pin_atoms](pin_atoms.ipynb) | Biasing selected atoms toward their starting positions with a harmonic force |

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
