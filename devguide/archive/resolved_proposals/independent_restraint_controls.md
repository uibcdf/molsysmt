---
summary: Control mapped restraint strengths without unintended changes to other forces.
issue: MolI/molsysmt#798
status: resolved
opened: 2026-12-27
closed: 2026-12-27
verification: measured
area: [openmm, molecular_mechanics]
guard: tests/third_party/openmm/forces/test_restraint_scale.py::test_independent_controls_and_checkpoint
normative:
blocked_by: []
supersedes: []
---

# Releasing OpenMM restraints independently in a live context

## What

Requested by [MembraneMT](https://git.uibcdf.org/MolI/membranemt).

Plane restraints and pinning use the same global parameter k. Energy queries
by force group isolate the contributions but a context parameter update
reaches all forces sharing that name. Multiple planes can also share normal
components.

## How

Run from MolSysMT `0df47e273` with Linux and Python 3.14.10.

```python
import molsysmt as msm
import numpy as np
import openmm as mm
from molsysmt import pyunitwizard as puw
from molsysmt.native import Structures
from molsysmt.third_party.openmm import forces

source = Structures(coordinates=puw.quantity(np.zeros((1, 2, 3)), "nm"))
k = puw.quantity(200.0, "kJ/mol/nm**2")
plane = forces.add_plane_harmonic_restraint(
    source, selection=[0], force_constant=k, return_force=True
)
plane.setForceGroup(1)
pin = forces.pin_atoms(
    source, selection=[1], force_constant=k, pbc=False, force_group=2, return_force=True
)
system = mm.System()
system.addParticle(10.0)
system.addParticle(10.0)
system.addForce(plane)
system.addForce(pin)
ctx = mm.Context(system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference"))
ctx.setPositions([[0, 0, 0.1], [0.2, 0, 0]])

def energies():
    return [float(puw.get_value(msm.molecular_mechanics.get_potential_energy(
        ctx, force_groups=[i]), to_unit="kJ/mol")) for i in (1, 2)]

print(energies())
ctx.setParameter("k", 50.0)
print(energies())
ctx.setParameter("k", 200.0)
print(energies())
```

OpenMM Reference returned group energies [1, 4], [0.25, 1] and [1, 4] kJ/mol.
The initial values returned on restoration. An independent first update would
have preserved the second energy at 4 kJ/mol. This is a minimal context check
without dynamics. It does not establish a failure in the single-plane
preparation.

## Why

Do not use the shared k to release just one force. Preserve deliberate sharing
for current callers. Design an opt-in namespace or dimensionless scale for
each independently controlled force, including its normal and other
parameters. Verify particle mapping, force identity, context ownership, units
and the complete term inventory before writing. Test different defaults,
independent zeroing, force and energy recovery, unchanged positions,
velocities, time, step and box, and rejection without partial edits. Keep the
wrapped torsion targets, widths, particles and PBC from [the restraint
contract](../../pending_proposals/wrapped_harmonic_restraints.md) independent of the release schedule.

## Provider check on 27 December 2026

In the [two-force recipe](../../../docs/content/user/tools/third_party/openmm/forces/index.md),
build each point or plane with `build_position_restraint`. Supply the full
source-to-particle map when needed, a unique scale suffix, and
`return_report=True`. Planes use the projection onto the unit normal
through each atom's own reference. Reference coordinates and normal components
are internal term values. Only the dedicated multiplier is global.
After installing the forces, call `set_restraint_scale(context, plane, 0.25)`.
In OpenMM Reference 8.6.1.dev-b399af4 the group energies changed from
[1, 4] to [0.25, 4] kJ/mol.

The same operation accepts the result of `build_dihedral_restraint` with
`potential="wrapped_harmonic"`, a unique `scale_parameter` and
`return_report=True`. Each update checks ownership on the live System,
the complete force XML digest, declared particle count and uniqueness
of the global name. It reads back the scale and attempts restoration on
write failure. Existing calls without this option retain their behavior.

```bash
python -m pytest --receptor=llm -m "not network" tests/third_party/openmm/forces \
    tests/third_party/openmm/test_build_parameterized_system.py \
    molsysmt/third_party/openmm/forces/{build_position_restraint,set_restraint_scale,build_dihedral_restraint}.py
```

On Linux with Python 3.14.10 all 156 selected checks passed. The
[control](../../../tests/third_party/openmm/forces/test_restraint_scale.py)
covers two normals, a pin, two torsions, an unrelated bond, a permuted
particle axis, Context and Simulation, independent force and energy changes,
checkpoint restoration, rejected inputs and a simulated write failure.
See [Recorda](../../recorda_provenance.md#changing-one-restraint-scale).
MembraneMT owns the release schedule and the independent receiving check.

## Receiving check on 27 December 2026

[MembraneMT confirmed the provider](https://git.uibcdf.org/MolI/molsysmt/issues/798#issuecomment-19805)
at [8fead3756](https://git.uibcdf.org/MolI/molsysmt/commit/8fead3756059bd212283ee652a9dd43bde17d86b)
with its local working tree based on `605a7d57`. On 18 POPC molecules,
the six stages released the phosphate planes before the 36 torsional
terms. The restraint energy reached zero on final release and remained
zero on restart. A separate Reference pin held 40 kJ/mol through all
plane changes. Two older checkpoints also resumed with their original
force layout. The receiving checks cover independent control and restart.
The choice of release schedule and its physical assessment stay with
MembraneMT.
