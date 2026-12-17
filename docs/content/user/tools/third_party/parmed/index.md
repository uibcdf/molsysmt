(Tutorial_ParmEd_particle_transfer)=
# ParmEd

Use {func}`molsysmt.third_party.parmed.get_particle_parameters` to read
an existing AMBER potential for one chemical state. This experimental
operation requires ParmEd. You can inspect or store the table without
running an energy engine.

## Matching your atoms

Supply a native `MolSys` and either a local, uncompressed ASCII prmtop
or a populated `parmed.amber.AmberParm`. The native system supplies
the atom inventory and bonds. Coordinates are optional. For a prepared
peptide and a dry parameter file, use

```python
table, report = msm.third_party.parmed.get_particle_parameters(
    molsys, "peptide.prmtop", chemical_state=0, return_report=True
)
```

Both inputs must have the same groups in the same order. The reader
matches unique atom names within each group and checks elements, bond
endpoints and any formal charges known on both sides. Review
`report["n_formal_charges_checked"]`. Zero means there was no independent
formal charge comparison. Matching endpoints alone cannot establish
protonation, bond orders or stereochemistry.

If the only differences are methyl names on ACE or NME, inspect the
{ref}`cap example <Cookbook_ParmEd_particle_transfer>`. Enable
`match_terminal_caps=True` only for the complete, recognized layouts.
The reader uses methyl numbers and checks the internal bonds. It preserves
both sets of names. `report["label_translations"]` identifies each changed
label by group, atom and particle index.

## Reading the table

Use `table["atom_to_particle"][i]` to locate native atom `i` in a
particle column. Use `table["particle_to_atom"]` to put native coordinates
in particle order. Interaction indices always refer to particles.

The supported potential has one massive particle per atom, additive
Coulomb and Lorentz–Berthelot 12–6 interactions, explicit pair exceptions,
harmonic bonds and angles, and periodic torsions. A torsion with zero
amplitude can still determine a scaled 1–4 interaction. The reader requires
explicit SCEE and SCNB scale factors for such pairs. The transferred model
has no distance constraints or virtual sites. Periodic boxes, pair
overrides outside the rounding allowance, polarization and unreviewed
AMBER sections cause a refusal.

Lengths use nm, masses Da, charges elementary charge, angles radians
and energies kJ/mol. The table omits coordinates, atom type labels,
formal charges, implicit solvent and execution settings. For the
nonperiodic direct potential use the
{ref}`OpenMM bridge <Tutorial_OpenMM_particle_transfer>` with
`non_bonded_method="no cutoff"`. A calculation with implicit solvent
requires a separate model. See the
{ref}`OBC2/ACE example <Tutorial_Import_Amber_Model>`.

## Checking the 12–6 coefficients

AMBER stores a repulsive coefficient A and an attractive coefficient B
for each type pair. The pair energy is $A/r^{12} - B/r^6$. A native
particle table reconstructs ordinary pairs from sigma and epsilon.
Before accepting that reduction, the reader checks the entire stored
matrix, including types left unused after stripping solvent.

Inspect `report["lennard_jones"]`. The fields `a` and `b` each include

- `max_relative_error`, the largest absolute relative difference over
  positive coefficients.
- `max_error_fraction`, the largest ratio of a difference to the
  rounding allowance for that pair. A ratio above one rejects the model.
- `amber_type_ids`, the **one-based AMBER type numbers** for the pair
  with the largest ratio. These can differ from the pair with the largest
  relative error. An all-zero matrix has no limiting pair.

The allowance accounts for writing the self terms and the mixed pair
with the precision of the AMBER columns. An intended pair modification
smaller than this allowance can be indistinguishable from rounding.
An exact zero must remain zero. A negative pair index can refer to an
empty 10–12 entry. The reader checks that reference and requires the
reconstructed 12–6 pair to vanish too.

This comparison concerns the stored type table. For live data,
`n_atoms_differing_from_types` counts atoms whose ordinary radius or
well depth differs from its type. Review those differences before reuse.
The output retains the effective atom values. The 1–4 exceptions have
their own parameters. A small coefficient error alone provides no
absolute bound on the energy or force at arbitrary separation.

## Keeping enough information for reuse

Keep the original prmtop when you need AMBER output. The particle table
stores the effective interactions, including the charge product and
Lennard-Jones parameters of every exceptional pair. It omits the original
AMBER type definitions and the association between each 1–4 interaction
and a particular torsion row. Ordinary conversion to `parmed.Structure`
does not export this table.

Two checks illustrate the limit. A zero-amplitude torsion may still
carry the only 1–4 interaction for its endpoints. Also, ParmEd represents
an exception charge product as a scale factor times the two atomic
charges. If either charge is zero, no finite factor can reproduce a
nonzero product. After an edit, review the affected exceptions before
transferring the model.

## Checking the source

A file read reports the SHA-256 digest of the bytes parsed by ParmEd.
A live object supplies the current coefficients, including edits to
particle charges. It must still agree with its stored atom and interaction
assignments. Changing raw arrays alone can leave live values unchanged.
The report identifies the live object as the source and makes no claim
about the file it came from.

Compare `particle_parameters_sha256` to identify the effective table
and maps. Check `chemical_graph_sha256` and `chemical_state_index`
separately. Moving atoms leaves these checks unchanged. With Recorda,
request `return_recorda=True` and inspect the `particle_transfer` output
as shown in the cookbook. Keep the report for the individual translations.

Ordinary conversion retains its existing scope. This reader leaves the
working table and saved sets untouched. If you want to keep the parameters,
use the same atom inventory and state when
[saving a set](../../../foundations/native_world/classes/molsysmt_MolecularMechanics.md#saving-several-parameter-sets).
