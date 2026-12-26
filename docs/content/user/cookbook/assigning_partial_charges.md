(cookbook-assigning-partial-charges)=
# Assigning charges before a bounded export

*Calculating and retaining a named mechanical charge assignment on prepared chemistry.*

:::{versionadded} 1.0.0
:::

## Calculating a prepared ligand

The bundled caffeine SDF already includes all indexed hydrogens and full
covalent orders. This recipe neither adds hydrogens nor changes protonation.

```python
import molsysmt as msm

molsys = msm.build.assign_partial_charges(
    msm.systems['caffeine']['caffeine.sdf'], method='gasteiger_marsili')
report = molsys.molecular_mechanics.partial_charge_assignment
assert report['coverage'] == 'complete'
assert report['parameters']['iterations'] == 12
assert abs(report['total_charge']) < report['total_charge_tolerance']
```

:::{admonition} Demo Systems Catalog
:class: dropdown

See {ref}`user-foundations-entrance-demo-systems` for the bundled datasets.
:::

The native partial-charge array uses elementary charge. Formal charges remain
in ChemicalStates; the total check does not establish electrostatic accuracy.
Stored `formal_charge` edits accept integer counts or aligned charge quantities
with integer values. Unsupported bare inputs such as `1.5` raise `ArgumentError`
before changing the chemical state or its analyses. See
{ref}`ChemicalStates <user-foundations-native-world-classes-molsysmt-chemicalstates>`
for the assignment contract.

Save the report with the result for provenance. H5MSM 0.5 does not persist the
experimental mechanical domain. Explicit experimental 0.6 writing preserves
its bounded values and original reports; see {ref}`user-tools-form-h5msm-06`.
Storage does not rebind or certify the assignment.

Native assignment also works when your unit policy contains no charge standard:

```python
with msm.pyunitwizard.context(standard_units=['pm', 'fs']):
    molsys = msm.build.assign_partial_charges(
        msm.systems['caffeine']['caffeine.sdf'], method='gasteiger_marsili')
    assert molsys.molecular_mechanics.partial_charge_assignment['charge_unit'] == 'elementary_charge'
```

The operation preserves the active policy. To request a quantity through
`get_partial_charges`, configure a charge standard too, such as
`['pm', 'fs', 'coulomb']`; that getter raises `NoStandardsError` if charge is absent.

## Querying a subset

```python
selected = msm.physchem.get_partial_charges(
    molsys, method='gasteiger_marsili', selection=[14, 16], return_report=True)
assert selected['report']['atom_indices'].tolist() == [14, 16]
assert selected['report']['n_atoms'] == 24
```

For querying stored data, the native shortcut keeps the ordinary public
validation boundary too:

```python
assert molsys.get(element='atoms', selection=14, atom_index=True) == [14]
assert molsys.get(n_atoms=True, output_type='dictionary') == {'n_atoms': 24}
```

Stored `partial_charge` queries return detached float64 arrays in elementary
charge. For a partly populated column, `pandas.NA`, `None` and `NaN` become
`numpy.nan`; an absent or entirely missing column returns `None`. Explicit
indices retain their order and repetitions, including an empty array for an
empty selection of a partly populated column. Reading does not replace missing
charges, edit the stored nullable dtype, or certify assignment completeness.

To read base particle charges from an existing OpenMM System, use
`msm.physchem.get_charge(molsys, element="atom", definition="OpenMM")`.
The model must provide one complete `NonbondedForce`. A missing force
cannot establish a neutral total. Base values exclude context-dependent
offsets. For a total, request `element="system"` so rounding to four
decimal places in elementary charge happens after summation.

Keep `skip_digestion=False` for user input. The provider validates attribute
flags and output selectors; `molsys.get` is not an unchecked access to tables.

The full graph is calculated before filtering. Extraction instead retains
the previous numerical charges as a projection, with original source indices.
Neither operation treats a fragment as a newly parameterized isolated molecule.

For a tabulated descriptor, choose its population explicitly. Atomic radius
and electronegativity use atom indices; hydrophobicity, polarity and
transmembrane scores use group indices. Unsupported element levels fail before
a selection is interpreted. With `syntax='MDTraj'`, for example, `name CA`
selects atoms and `resname GLY` can select groups. The optional selector provider
must be installed; the default remains MolSysMT syntax. Reuse the returned
indices to keep descriptors aligned, including nonconsecutive and repeated lists.

`get_charge(..., definition='physical_pH7')` reads an amino-acid group reference
table. It does not retrieve stored formal charges or replace the named
partial-charge calculation above. These are different scientific definitions;
choosing a syntax or scope never switches between them implicitly. See
{func}`molsysmt.physchem.get_atomic_radius`,
{func}`molsysmt.physchem.get_hydrophobicity` and
{func}`molsysmt.physchem.get_charge`.

## Editing manual labels

Mechanical types are independent of the calculated charges. If you have a
justified manual declaration, edit types through the combined system:

```python
charges = molsys.molecular_mechanics.partial_charge.copy()
msm.set(molsys, element='atom', selection=[14, 16], atom_ff_type=['C', 'C'])
assert molsys.molecular_mechanics.atom_ff_type[[14, 16]].tolist() == ['C', 'C']
assert (molsys.molecular_mechanics.partial_charge == charges).all()
assert molsys.molecular_mechanics.atom_type_assignment is None
```

Values follow the explicit index order. A first subset edit retains the entire
atom axis and leaves unselected types unknown. It preserves the independent
charge report and chemical state, but clears any named typing report; arbitrary
labels do not establish AutoDock readiness. An empty selection changes nothing,
and `atom_ff_type=None` clears only the full type column. Explicitly invalidate
dependent named interactions after mechanical edits. See {ref}`Tutorial_Set`
and {ref}`Tutorial_Assign_AutoDock_Types` for manual and calculated assignments.

## Checking a receptor

For an already hydrogenated conventional protein, choose an explicit force field
and declare the expected total if formal charges are absent:

```python
receptor = msm.build.assign_partial_charges(
    msm.systems['chicken villin HP35']['1vii.pdb'], method='forcefield',
    forcefield='AMBER14', expected_total_charge=2)
assert receptor.molecular_mechanics.partial_charge_assignment['coverage'] == 'complete'
```

The +2 e declaration applies to this bundled structure and its supplied H inventory;
it is not a default for another receptor. Model/template matching fails clearly
for unsupported or unprepared chemistry. The calculator does not generate H,
repair residues or substitute a ligand charge scheme for receptor parameters.

Before PDBQT export, independently assign chemically valid AutoDock labels and
choose an explicit torsion tree where required. Charges alone do not establish
docking readiness. The writer checks stored assignment consistency and records
a compact provenance remark plus its three-decimal charge rounding. Reading
the resulting PDBQT does not recover the full chemical state or assignment report.

:::{seealso}
:class: dropdown

- {ref}`Tutorial_Partial_Charge_Assignment`
- {ref}`Tutorial_Assign_Partial_Charges`
- {ref}`Tutorial_Chemical_Readiness`
- {ref}`cookbook-native-pdbqt`
:::

Use the named per-atom assignment for a force-field workflow.
`get_charge(..., definition='collantes')` returns electronic charge index
(ECI) scores for side-chain polarity, using an elementary-charge wrapper for
compatibility. An aggregate of these magnitudes is a descriptor score. Use
signed atomic charges for a net molecular charge. The original definition and
conflicting entries for ASN, GLN and LEU remain under
[review #62](https://git.uibcdf.org/MolI/molsysmt/issues/62).
See the {ref}`group-level comparison <collantes-reference-tables>`.
