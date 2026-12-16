(Tutorial_Check_particle_charge)=
# Checking particle charge

Use {func}`molsysmt.molecular_mechanics.check_particle_charge` to compare a
whole model with a known charge total. The operation reads the native
particle table without loading a simulation engine. It leaves every
assignment unchanged.

## Counting extra particles

The two atoms in this example map to particles 2 and 0. They contribute
1.25 elementary charges together. Particle 1 supplies the remaining
−0.25 elementary charge needed for a total of +1.

```python
import molsysmt as msm
from molsysmt.native import MolSys

q = msm.pyunitwizard.quantity
check = msm.molecular_mechanics.check_particle_charge
molsys = MolSys(n_atoms=2)
msm.set(molsys, formal_charge=[1, 0])
msm.set(molsys, particle_parameters={
    "atom_to_particle": [2, 0],
    "mass": q([1., 0., 16.], "Da"),
    "charge": q([0.5, -0.25, 0.75], "elementary_charge"),
    "sigma": q([0., 0., 0.3], "nm"),
    "epsilon": q([0., 0., 0.5], "kJ/mol"),
})
index = molsys.save_mechanical_parameters()
report = check(molsys, charge_convention="formal", parameter_set_index=index)
assert report["binding_status"] == "matched"
assert report["status"] == "consistent"
assert report["n_extra_particles"] == 1
assert report["total_charge_e"] == report["expected_charge_e"] == 1.

table = msm.get(molsys, particle_parameters=True)
table["charge"] = q([0.5, -0.375, 0.75], "elementary_charge")
msm.set(molsys, particle_parameters=table)
working = check(molsys, charge_convention="formal")
assert working["status"] == "mismatch"
assert working["residual_e"] == -0.125
assert check(molsys, charge_convention="formal", parameter_set_index=index) == report
```

## Choosing the reference

Choose `charge_convention="formal"` when the model should reproduce the net
formal charge. The parent supplies its reference chemical state unless
you select another one with `chemical_state`. A saved set uses its own
bound state. A stale set withholds the result even if its original sum
was correct. Use `expected_total_charge` to supply independent evidence
when formal assignments are incomplete or you only have a standalone
mechanical domain or a typed dictionary. A conflict between two available
references leaves the comparison unevaluated.

Choose `charge_convention="effective"` when the model has its own target,
for example a scaled charge. Supply that target as an integer in elementary
charge or a scalar charge quantity. For a known target of 0.75 elementary
charge, use `expected_total_charge=q(0.75, "elementary_charge")`. A formal
charge alone cannot establish the scale.
Use unmasked numeric magnitudes for both the reference and the tolerance.
When the reference is unknown, omit it. A boolean cannot express a charge.

The signed residual is the sum of all particle charges minus the reference.
The absolute tolerance defaults to 0.000001 elementary charge. This is a
numerical check for high-precision input. For rounded inputs choose
`charge_tolerance` from the precision of the source. For example, rounding
each of 100 independent entries to six decimal places can accumulate up
to 0.00005 elementary charge in the worst case. Keep the chosen tolerance
with your result.

## Interpreting results

| Status | Meaning |
|---|---|
| `consistent` | The absolute residual is within tolerance, including the boundary. |
| `mismatch` | A usable reference exists and the residual exceeds tolerance. |
| `unevaluated` | A required table, reference or verified binding is unavailable, or the references conflict. Inspect `reason`. |
| `invalid` | The supplied inventory, stored evidence or numerical result failed a consistency check. |

Only the declared inventory is checked. A missing particle in the original
source cannot be discovered from a sum alone. Compare individual magnitudes,
particle identity and force terms separately. The function never adds
atom partial charges to the particle sum or infers charges from a chemical
assignment. See the [particle mapping example](../../cookbook/delivering_coordinates.md#checking-particle-order-after-changing-atom-order).

With Recorda installed, request `report, record = check(molsys,
charge_convention="formal", return_recorda=True)`. The bounded report is
available in `record.operations[0]["outputs"]["particle_charge"]`. Retain
the original model to inspect the individual values behind its digest.
