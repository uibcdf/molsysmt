(Tutorial_Local_energy_minimization)=
# Minimize a selection with fixed surroundings

Give {func}`molsysmt.molecular_mechanics.potential_energy_minimization` a
single prepared native structure and declare its mobile atoms. Use a physical
recipe or pass a prepared OpenMM model with its coordinates and atom map.
The first local profile supports unconstrained OpenMM systems without
virtual sites. A known preparation map can connect the native source to a
permuted particle axis. A model prepared after adding hydrogens can also
retain the correspondence to the precursor. The minimizer verifies the
matching map on the supplied source. The context uses the model's box.

```python
import molsysmt as msm

source = msm.convert(
    msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"], structure_indices=0,
)
result = msm.molecular_mechanics.potential_energy_minimization(
    source,
    mobile_selection=[0, 1],
    recipe={"forcefield": "AMBER14", "constraints": None, "rigid_water": False},
    max_iterations=25,
    return_report=True,
)
print(result["report"]["stop_reason"], result["report"]["force_rms"])
```

With a recipe, supported controls on the input apply unless explicitly
overridden. The minimizer raises an error for stored controls it cannot
apply. Supply a selection expression, explicit source atom indices or a
complete boolean selection. Pass `mobile_selection="all"` with
`prepared_model=model` to minimize all prepared atoms using the mapped
profile. The returned MolSys already uses the original atom order. Apply
the forward map yourself only to data read directly in particle order.
See {ref}`Cookbook_Permuting_Export_Order`.

The local report measures force RMS over the mobile Cartesian components
in kJ/(mol·nm). An iteration budget and the force acceptance threshold
describe separate properties. Compare the reported energies, keep the atom
map and measure the geometry again before accepting a reconstructed region.

The lower-level `third_party.openmm.build_system_with_fixed_particles`
copies an OpenMM System and sets the selected masses to zero. For supported
centroid terms it preserves the original mass weights in the copy. A
harmonic pin has finite stiffness and can move under an opposing force.
