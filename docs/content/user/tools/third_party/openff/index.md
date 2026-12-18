(Tutorial_OpenFF_particle_transfer)=
# OpenFF

Use {func}`molsysmt.third_party.openff.get_particle_parameters` to read
an assigned SMIRNOFF potential for one chemical state of a native
`MolSys`. The experimental reader requires OpenFF Interchange. It works
without coordinates or a dynamics engine. Ordinary conversions of OpenFF
Molecules and Topologies leave the particle table empty.

## Mapping the particles

Supply `atom_to_particle[i]` as the global, zero-based Interchange atom
index corresponding to native atom `i`. Include every atom exactly once.
Leave virtual sites out of this map, even when they carry charge.
For a system derived from the **same ordered topology**, with no change
in atom order, use

```python
import numpy as np
import molsysmt as msm

table, report = msm.third_party.openff.get_particle_parameters(
    molsys, model, atom_to_particle=np.arange(model.topology.n_atoms),
    chemical_state="reference", return_report=True,
)
```

If you reordered atoms, compose the map with that permutation. Try the
{ref}`methanol exercise <Cookbook_OpenFF_particle_transfer>`. Molecule-local
IDs can repeat. Two chemically equivalent hydrogens can carry different
assigned charges. **You identify equivalent atoms and repeated copies.**
Only use a map you can trace back to the input.

The reader checks molecule membership, elements, formal charges, explicit
hydrogen representation, aromaticity, complete covalent connectivity,
bond orders including fractional values and declared stereochemistry.
For E/Z bonds the OpenFF adapter uses RDKit to recover the reference atoms.
The comparison requires the same stored aromatic bond orders. An alternative
Kekulé representation can therefore fail. An isotope assignment, attached
hydrogen counts outside the graph or declared unpaired electrons also
prevent transfer.

## Inspecting the result

The arrays and interaction indices follow Interchange particle order.
Masses use Da, charges elementary charge, lengths nm, angles radians
and energies kJ/mol. Place the atoms with `table["atom_to_particle"]`.
For each extra site, `table["particle_to_atom"]` contains `-1`. Using
that value as a NumPy index would silently copy the last atom.

Check `report["working_partial_charges"]`. The reader compares available
native values with mapped particle charges and counts absolute differences
above 1e−12 elementary charge. A difference can indicate a different charge
model or a mistaken permutation. Zero comparisons mean no independent
working charges were available. Neither input is edited.

The reader requires direct Coulomb interactions and
Lorentz–Berthelot 12–6 mixing. The reader refuses periodic cells,
plugins and unsupported interaction expressions. It checks the effective
Interchange charge at every particle against the assigned parameters.
A neutral sum can hide a unit error after editing charges in place.

For ordinary molecules the reader accepts one massive particle per atom,
preset charges, harmonic bonds and angles, and periodic proper and
improper torsions. It excludes 1–2 and 1–3 pairs and applies the two
reported 1–4 scales.

## Reading water sites

For pure rigid water, use a dedicated water force field with three
distances per molecule, library charges and `DivalentLonePair` sites.
The reader supports one site on the bisector or two sites on opposite
sides of the molecular plane. The order of the two hydrogen parents
determines the direction of the normal. Interchange appends the sites
after all atoms. They have zero mass and a position defined relative to
their parents.

With `virtual_site_exclusion_policy="parents"`, all pairs inside each
water are excluded, including the pair of sites in TIP5P. The reader
adds each site's charge increments to its parents and assigns their
negative sum to the site. Inspect `charge_source` and `n_virtual_sites`
in the report. The {ref}`water site exercise <Cookbook_OpenFF_water_sites>`
checks charge balance and exclusions.

## Combining a solute and water

For the {ref}`methanol and water example <Cookbook_OpenFF_solute_water>`,
supply preset charges only for the solute. Use one Interchange with
complete bond, angle and torsion collections and the water site rules
above. Keep constraints on the waters within each molecule. The reader
checks the source of each charge and keeps all assigned harmonic terms,
including any on the rigid waters. Check `n_preset_charge_atoms` and
`n_library_charge_atoms` in the report. Their sum counts atoms. Sites
carry the balancing charge from the increments.

The reader rejects preset charges on water with sites, library charges
on solutes, other site types and general charge increment models.
It leaves intermolecular pairs unscaled.

## Reading distance constraints

The reader keeps every distance in the SMIRNOFF `Constraints` collection
and every assigned harmonic term. A target distance fixes geometry.
A harmonic term sets an energy cost for moving away from its equilibrium
value. These two distances can differ.

Inspect `report["n_distance_constraints"]` and the counts of retained
terms. A harmonic bond counts in `n_constrained_harmonic_bonds` when its
pair has a target. A harmonic angle counts in `n_constrained_harmonic_angles`
when all three pairs have targets. Three targets must form a nondegenerate
triangle for that angle. The reader does not certify the feasibility of an
entire constraint network. It rejects separate constraint annotations
on the Toolkit topology because they may describe a different model.

Try the {ref}`rigid water example <Cookbook_OpenFF_constraints>`. To compare
the table with an OpenMM System made by Interchange 0.5.5, request
`model.to_openmm_system(combine_nonbonded_forces=True, add_constrained_forces=True)`.
With the default settings Interchange can omit terms for fixed geometry.
This can shift the absolute energy even at the target distances.
The native OpenMM builder applies every supplied term.

Keep the original Interchange and assignment inputs for parameter IDs
and the model recipe. For optional execution use the
{ref}`OpenMM bridge <Tutorial_OpenMM_particle_transfer>` with
`non_bonded_method="no cutoff"`. The {ref}`worked example <Cookbook_OpenFF_particle_transfer>`
shows how to inspect the Recorda operation and save a set explicitly.
