(user-foundations-native-world-classes-molsysmt-molecularmechanicsdict)=
# MolecularMechanicsDict

The registered form `molsysmt.MolecularMechanicsDict` accepts two representations.
Use a plain Python dictionary for individual settings and working values.
Request `format_version="1.0"` to carry the complete native mechanics collection
in an experimental `msm.MolecularMechanicsDict` wrapper. Both representations
can contain arrays and quantities. Use H5MSM for file storage.

## Preserving a collection

Start from the mechanical domain when you want to check the transfer with
`strict=True`. Converting the entire parent can also report the loss of
its topology, chemistry or analyses.

```python
import molsysmt as msm
from molsysmt.native import MolSys

source = MolSys(n_atoms=2)
msm.set(source, formal_charge=[0, 0], partial_charge=[0.1, -0.1])
first = source.save_mechanical_parameters()
msm.set(source, partial_charge=[0.2, -0.2])
second = source.save_mechanical_parameters()

payload = msm.convert(source.molecular_mechanics,
                      to_form="molsysmt.MolecularMechanicsDict",
                      format_version="1.0", strict=True)
assert payload.get(n_parameter_sets=True) == 2
msm.set(payload, partial_charge=[0.0, 0.0])
recipient = MolSys(n_atoms=2)
msm.set(recipient, formal_charge=[0, 0])
combined = msm.convert([recipient, payload])
assert list(msm.get(combined, partial_charge=True)) == [0.0, 0.0]
assert list(combined.get_mechanical_parameters(first).partial_charge) == [0.1, -0.1]
assert list(combined.get_mechanical_parameters(second).partial_charge) == [0.2, -0.2]
```

The wrapper can also hold [particle parameters](molsysmt_MolecularMechanics.md#particle-parameters)
in the working domain and in individual snapshots. Each table preserves
its own [combining rule and exceptions](molsysmt_MolecularMechanics.md#nonbonded-pairs),
[bonded terms](molsysmt_MolecularMechanics.md#bonded-terms) and
[particle geometry](molsysmt_MolecularMechanics.md#particle-geometry) when supplied.
Repeated torsions, their source classifications and the spatial periodicity
of each row survive conversion. Pass the typed wrapper directly to
{func}`molsysmt.molecular_mechanics.get_non_bonded_pair_parameters` to
inspect its working table without compiling a model. An older reader that
does not recognize this extension will reject the payload. A flat dictionary
cannot carry this table. Use `strict=True` when converting to catch that loss.

`payload.to_dict()` copies the typed data, including units, column dtypes,
missing-value codes, named assignment reports and the original bindings.
Rewrap that data with `msm.MolecularMechanicsDict(data)`. Convert the wrapper
to `molsysmt.MolecularMechanics` to validate and restore the native domain.
Retrieve a set on its parent to check its chemistry. A saved set can be stale
even when the payload is internally consistent.

A full dictionary-to-dictionary conversion preserves the representation.
A flat input can be upgraded if its values satisfy the native schema.
This cannot recover previously omitted reports. To flatten a typed collection,
convert it to `molsysmt.MolecularMechanics` first and inspect the loss report
when exporting the flat form. Use `msm.permute_atoms` on the parent to
transport saved sets to a new atom order.

## Flat dictionary fields

Keys are drawn from the parameter registry; values can be absent or `None`.
Per-atom parameter arrays share one atom-index axis.

| Keys | Stored values | Meaning |
| :--- | :--- | :--- |
| `forcefield`, `water_model` | Names or lists of names | Prepared force-field and water-model settings. |
| `partial_charge`, `atom_ff_type` | Per-atom arrays | Partial charges in elementary charge and force-field typing labels. `atom_ff_type` is not the element-symbol attribute `atom_type`. |
| `formal_charge` | Legacy per-atom array | Compatibility field; `MolSys.chemical_states` remains the chemical-assignment authority. |
| `non_bonded_method`, `cutoff_distance`, `switch_distance` | Method and length quantities | Non-bonded settings; native lengths use nm. |
| `dispersion_correction`, `ewald_error_tolerance` | Boolean and dimensionless tolerance | Non-bonded controls. |
| `hydrogen_mass` | Mass quantity | Hydrogen-mass setting, in Da in native units. General atom masses are not stored under a `mass` key. |
| `constraints`, `flexible_constraints`, `rigid_water` | Constraint settings | Prepared bond/water controls. |
| `implicit_solvent`, `solute_dielectric`, `solvent_dielectric` | Solvent name and dimensionless values | Implicit-solvent settings. |
| `salt_concentration`, `kappa` | Concentration and inverse-length quantities | Salt and screening settings. |

There are no generic `charge` or `mass` keys. This projection carries the
working fields alone. H5MSM 1.0 retains named assignment reports and
saved parameter sets. Converting a native collection with `return_report=True`
identifies the `parameter_sets` omission. Use `strict=True` to reject it.

## Applying settings

Start with a recognized key such as `{"forcefield": None}`. An empty
dictionary does not identify a mechanics provider. Read and edit the same
settings and atom vectors with {func}`molsysmt.get` and {func}`molsysmt.set`.

```python
import molsysmt as msm

settings = {"forcefield": "AMBER14"}
msm.set(settings, partial_charge=[0.25, 0.0, -0.25], rigid_water=True)
model = msm.convert(settings, to_form="molsysmt.MolecularMechanics")
subset = msm.convert(model, selection=[2, 0], to_form="molsysmt.MolecularMechanicsDict")
assert list(msm.get(subset, partial_charge=True)) == [-0.25, 0.25]
assert msm.get(subset, rigid_water=True)
```

Standalone vector selections preserve order and repetitions. For a
`MolSys` with topology, selection retains inventory order and each atom
once. Project a named assignment through its parent so the chemical
context and map remain available. Request `return_report=True` to see
which reports a flat dictionary omits or `strict=True` to reject that loss.

Pass a dictionary of settings to `mechanics.set_parameters(**parameters)`
on a {ref}`native container <user-foundations-native-world-classes-molsysmt-molecularmechanics>`.
The dictionary form recognizes keys. The update additionally validates
values and requires a single text label for each model. A list of XML
filenames can be copied in a dictionary but cannot serve as that label.
Omit a key to keep its previous value. Applying a full `to_dict()` projection
also applies its `None` values and replaces any included atom assignments.
Keep the native domain or a versioned payload when assignment reports matter.

## Independent Copies

For the typed wrapper, `copy()`, `copy.copy` and `msm.copy` detach the payload.
For a plain dictionary, `parameters.copy()` and `copy.copy(parameters)` retain references to
nested values, as for any plain dictionary. Use `msm.copy(parameters)` or
`copy.deepcopy(parameters)` for independent nested lists, arrays and quantities:

```python
import copy
import numpy as np
import molsysmt as msm

parameters = {
    'forcefield': ['amber14-all.xml'],
    'partial_charge': np.array([0.1, -0.1]),
    'cutoff_distance': msm.pyunitwizard.quantity(1.0, 'nm'),
}
independent = msm.copy(parameters)
independent['forcefield'].append('amber14/tip3p.xml')
independent['partial_charge'][0] = 0.9
assert parameters['forcefield'] == ['amber14-all.xml']
assert parameters['partial_charge'][0] == 0.1
assert copy.copy(parameters)['forcefield'] is parameters['forcefield']
assert msm.pyunitwizard.get_value(independent['cutoff_distance'], to_unit='nm') == 1.0
```

The conversion `msm.convert(mechanics, to_form='molsysmt.MolecularMechanicsDict')`
projects stored parameters. Copying the resulting dictionary does not calculate
charges or parameterize a force field. See
{ref}`Native Copying <user-foundations-resident-copying>`.

## API Documentation

Use {func}`molsysmt.basic.convert` for conversion and the
{doc}`form tools reference </api/form/api_form>` for form discovery and capabilities.
