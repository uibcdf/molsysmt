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
It refuses periodic cells, constraints, virtual sites, charge increments,
plugins and unsupported interaction expressions. The potential and the
effective Interchange charge must agree at each atom. A neutral sum can
hide a unit error after editing charge quantities in place.

Keep the original Interchange and assignment inputs for parameter IDs
and the model recipe. For optional execution use the
{ref}`OpenMM bridge <Tutorial_OpenMM_particle_transfer>` with
`non_bonded_method="no cutoff"`. The {ref}`worked example <Cookbook_OpenFF_particle_transfer>`
shows how to inspect the Recorda operation and save a set explicitly.
