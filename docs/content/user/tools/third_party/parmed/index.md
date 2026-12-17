(Tutorial_ParmEd_particle_transfer)=
# ParmEd

Use {func}`molsysmt.third_party.parmed.get_particle_parameters` to read
an existing AMBER potential for one chemical state. This experimental
operation requires ParmEd. You can inspect or store the table without
running an energy engine. To send a potential in the other direction,
see {ref}`Building a parameterized Structure <Tutorial_ParmEd_build_structure>`.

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

(Tutorial_ParmEd_build_structure)=
## Building a parameterized Structure

Use {func}`molsysmt.third_party.parmed.build_structure_from_particle_parameters`
when you want to inspect a native potential in ParmEd. This experimental
operation creates a detached `parmed.Structure` in **native atom order**.
It copies the selected chemistry and potential. Any coordinates and box
vectors stay in the native `molsysmt.Structures` domain.

For a table you supply, choose the state it describes. The builder checks
that the map and terms fit the inventory. You establish whether the
potential belongs to that state.

```python
structure = msm.third_party.parmed.build_structure_from_particle_parameters(
    molsys, table, chemical_state=0,
)
```

Omitting `chemical_state` selects the reference. If the system has several
states and no reference, supply an index.

For a saved set, use the index returned by
`molsys.save_mechanical_parameters()`. The builder checks the stored
association with the chemical state and ordered atoms.

```python
structure = msm.third_party.parmed.build_structure_from_particle_parameters(
    molsys, parameter_set_index=index,
)
```

A stale set fails even if the working table looks compatible. Moving atoms
leaves the binding intact. Both calls preserve the working table, saved
sets and reference state.

### Checking the potential

The native system supplies atom and group names, element assignments,
known formal charges and the selected bonds. Use integer atom and group
IDs in canonical spelling and keep each group's atoms together. Declare
covalent bonds and their numeric orders. The exporter requires one
harmonic stretch for each chemical bond. A stretch alone cannot identify
a single or double bond. Check `connectivity_completeness` in the report.
Matching all supplied edges cannot establish that none are missing.

Supply the complete potential described above, including empty inventories
for distance constraints and virtual sites. Angles must follow bonded
paths. Distinguish proper torsions from AMBER-style impropers with the
central atom third. Include explicit exceptions for all 1–2 and 1–3
pairs, even when the interaction vanishes. ParmEd stores these and other
pair overrides in `adjusts`. Its harmonic constants multiply the squared
displacement directly. MolSysMT converts the native half-prefactor,
lengths to angstroms and energies to kcal/mol. Equilibrium angles and
phases use degrees in ParmEd. Angular stiffness uses kcal/mol/radian².

### Interpreting the result

Request `return_report=True` and inspect `binding_status`. A supplied
table is `unbound` even when you obtained it from a previously verified
file. A saved set reports `matched` and its binding digest. Compare the
chemical graph and particle digests with the reader's report. The latter
includes the map and interaction indices. A match establishes the identity
of the inputs. It cannot validate a later change to the returned object.

The result has no coordinates or cell. Supply any later positions in
native atom order. Keep the native source for stereochemistry, separate
atom force-field columns and execution settings. A list of effective
parameters cannot reconstruct the original AMBER type definitions.
See the {ref}`worked example <Cookbook_ParmEd_build_structure>` for both
sources and the corresponding Recorda evidence.

A structural conversion back to MolSys can recover charges and the
chemical graph without the effective potential. In the
{ref}`return experiment <Cookbook_ParmEd_projection>`, compare
`omitted_parameters` on the ParmEd conversion leg with the source
interaction counts. The 1–4 carrier count describes torsion flags.
When the source defines explicit adjustments, ParmEd uses that table
in preference to scaling the pairs from the torsions.

## Choosing a new model

An untyped water molecule can receive a model on demand, even when
ParmEd supplies the element masses. If you set the oxygen well depth
to zero, automatic OpenMM construction rejects the request. An explicit
zero suppresses that ordinary interaction. A missing assignment leaves
the model free to set it. The check covers the supplied Structure before
selection. Masses alone do not prevent construction, so verify isotope
or mass changes separately.

For a deliberate change, inspect the conversion to a prepared MolSys
and call `msm.third_party.openmm.build_parameterized_system` with the
desired recipe. Inspect the conversion report for omitted terms and the
builder report for unused working assignments.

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
