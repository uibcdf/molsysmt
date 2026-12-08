(Tutorial_Run_steps)=
# Run dynamics steps

*Advancing a prepared OpenMM simulation and capturing its final structure.*

Use `run_steps` when you own the live Context or Simulation and need a bounded
integration interval. Pass an explicit step count. The function advances the
existing engine in place and returns a detached structure and a run report.

```python
import molsysmt as msm

first = msm.molecular_dynamics.run_steps(
    simulation, 50, temperature="300 K", random_seed=923,
)
next_interval = msm.molecular_dynamics.run_steps(simulation, 50)
```

This example draws velocities for the first interval and continues with the
current velocities for the second. To replay a stochastic trajectory, configure
the integrator seed separately and retain the starting state, OpenMM version,
platform and platform properties. Reporters attached to a Simulation run at
their configured steps.

The final `structures` object contains coordinates in nm, velocities in nm/ps,
time in ps, energies in kJ/mol, and the active box for periodic systems.
`report` records the engine and integrator, initial and final step indices,
measured elapsed simulation time, and the velocity initialization settings.
If the integration fails, inspect the underlying engine error and the reported
step count before continuing with the live Context.

## Returning to a native model

Keep the atom map and assigned chemical state from the model preparation.
Reorder the endpoint to the native atom axis using that map before appending
the structure. Assign the preparation state explicitly when the native model
has multiple states. A bare Context supplies particle observations in engine
order. The particle count alone gives no chemical correspondence.

For a one-structure `molsys` whose preparation used the native atom order
and recorded `prepared_state_index`, replace the geometry on an independent
copy and retain that explicit assignment:

```python
endpoint_molsys = msm.copy(molsys)
endpoint_molsys.structures = first["structures"].copy()
msm.set(endpoint_molsys, structure_chemical_state_index=[prepared_state_index])
```

## API reference

```{eval-rst}
.. autofunction:: molsysmt.molecular_dynamics.run_steps
```
