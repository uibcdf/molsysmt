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

The arrays follow Interchange order. Use `table["particle_to_atom"]` to
place native coordinates in that order. Interaction indices refer to
particles. Masses use Da, charges elementary charge, lengths nm, angles
radians and energies kJ/mol.

Check `report["working_partial_charges"]`. The reader compares available
native values with mapped particle charges and counts absolute differences
above 1e−12 elementary charge. A difference can indicate a different charge
model or a mistaken permutation. Zero comparisons mean no independent
working charges were available. Neither input is edited.

The supported model has one massive particle per atom, preset charges,
direct Coulomb interactions, Lorentz–Berthelot 12–6 mixing, harmonic
bonds and angles, and periodic proper and improper torsions. The reader
excludes 1–2 and 1–3 pairs and applies the two reported 1–4 scales.
It refuses periodic cells, virtual sites, charge increments,
plugins and unsupported interaction expressions. The potential and the
effective Interchange charge must agree at each atom. A neutral sum can
hide a unit error after editing charge quantities in place.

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
