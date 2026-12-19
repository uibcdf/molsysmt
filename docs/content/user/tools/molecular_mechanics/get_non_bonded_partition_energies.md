(Tutorial_Get_non_bonded_partition_energies)=
# Resolving nonbonded energy by partition

Use {func}`molsysmt.molecular_mechanics.get_non_bonded_partition_energies`
to measure the interaction between sets of atoms at one geometry. Use
atom indices from the supplied MolSys or from the **prepared** system
for a parameterized OpenMM model. A partition can be a group, a molecule
or any nonempty set of atoms. Include the hydrogens of interest. Each
atom can appear only once across the entire request.

## Splitting a crossed total

```python
import molsysmt as msm
import numpy as np

molsys = msm.build.build_peptide("AceAlaNme")
model = msm.third_party.openmm.build_parameterized_system(molsys, {}, remove_cm_motion=False)
groups = msm.get(molsys, element="group", atom_index=True)
evaluate = msm.molecular_mechanics.get_non_bonded_partition_energies
report = evaluate(model, [groups[0], groups[1]], groups[2], return_cell_coverage=True)
assert report["status"] == "evaluated"
matrix = np.asarray(report["energies"]["total_kj_mol"])
assert matrix.shape == (2, 1)
flat = evaluate(model, np.concatenate(groups[:2]), groups[2])
np.testing.assert_allclose(matrix.sum(), flat["totals"]["total_kj_mol"])
```

Rows follow `selection` and columns follow `selection_2`. A flat list is
one partition. The result contains Coulomb, Lennard-Jones and total energy
in kJ/mol. Each term in `energies` has a corresponding scalar in `totals`.
The matrices cover all requested combinations, up to one million cells.
The evaluator processes particle pairs in bounded blocks.

## Using a native MolSys

The peptide above has one particle per atom. Transfer the potential once
and check the same two interactions on the native structure.

```python
table = msm.third_party.openmm.get_particle_parameters(molsys, model)
native = evaluate(
    molsys, groups[:2], groups[2], particle_parameters=table,
    non_bonded_method="no cutoff", return_cell_coverage=True,
)
assert native["status"] == "evaluated"
assert native["coverage"] == report["coverage"]
for term in report["energies"]:
    np.testing.assert_allclose(
        native["energies"][term], report["energies"][term], atol=1e-10, rtol=0
    )
```

Once you have a table, the native calculation runs without OpenMM.
Supply one structure and `non_bonded_method="no cutoff"`. Use either
a detached table matching the atom order and reference chemical state
or `parameter_set_index` for a saved set bound to the structure's state.
The calculation leaves the working table and saved sets unchanged.

Declare `combining_rule`, `exceptions` and `virtual_sites`. Use `{}`
for no exceptions and `[]` for no sites. The native sum supports
Lorentz–Berthelot and geometric mixing. It uses direct Coulomb and
12–6 terms at the given coordinates. It neither adds bonded terms
nor moves atoms to satisfy distance constraints.

An extra site enters the partition containing all its parents. Splitting
its parents across sets raises an error. A site mapped to an atom follows
that atom. Positions of both kinds of site are recomputed. See the
{ref}`TIP5P example <Cookbook_Native_partition_energies>` for a case
where nine atom pairs expand to 25 particle pairs.

## Reading coverage

For an evaluated request, `coverage["n_pairs"]` equals the sum of
`n_evaluated`, `n_outside_cutoff` and `n_excluded`. The evaluated count
includes `n_modified`. Read the oriented exception lists on the correct axis.

| Input | Pairs counted in `coverage` | Excluded and modified pairs |
| --- | --- | --- |
| MolSys | `particle_selection` × `particle_selection_2` | `excluded_particle_pairs` and `exception_particle_pairs` |
| Prepared model | `selection` × `selection_2` | `excluded_pairs` and `exception_pairs` |

Only pairs crossing the two axes appear in these lists. Native reports
also retain the requested atom sets in `selection` and `selection_2`
and the size of their cross product in `n_atom_pairs`.

Use `return_cell_coverage=True` to distinguish three possible sources of
zero energy. All pairs may be excluded, all ordinary pairs may lie at or
beyond the cutoff, or evaluated terms may sum to zero. Each count matrix
uses the energy axes. A cell can contain several kinds of pairs.

```python
counts = report["cell_coverage"]
for name, values in counts.items():
    assert np.sum(values) == report["coverage"][name]
for i, group in enumerate(groups[:2]):
    assert sum(counts[name][i][0] for name in (
        "n_evaluated", "n_excluded", "n_outside_cutoff"
    )) == len(group) * len(groups[2])
```

`n_modified` counts a subset of `n_evaluated`, including modified
exceptions beyond the cutoff. The default call omits `cell_coverage`
and allocates no count matrices. When requested on an unevaluated model,
the field is `None`. Check `status` and `reason` before reading the result.

For native calculations, missing pair parameters, sites in fractional
coordinates and undefined local directions give an unevaluated report.
An incomplete atom map or a missing position rule prevents construction
of the particle axes and raises an error.

## Interpreting a prepared model

One standard OpenMM NonbondedForce supplies Lorentz–Berthelot parameters
for ordinary pairs. NoCutoff uses direct Coulomb interactions.
CutoffNonPeriodic uses a reaction field inside the cutoff. An active
switch tapers the ordinary Lennard-Jones term only. Modified exceptions
replace both parameters and remain effective beyond the cutoff with
direct electrostatics. The calculation omits bonded terms. Periodic
methods, implicit solvent, virtual sites, offsets and extra unsupported
forces are outside this profile.

Check the energy report's own `status`. For example, you can inspect
pair parameters for a standard PME force while its partition energy
remains unevaluated. The pair inventory alone cannot assign the
reciprocal-space contribution to your cells.

## Checking a calculation

For a MolSys, check `particle_model` for the table source and state
binding. Compare `atom_coordinates_nm_sha256` for the input and
`coordinates_nm_sha256` for the entire particle geometry used in the sum.
These digests can differ even when the two arrays have the same length.

For a prepared model, coordinates have shape `(1, n_particles, 3)` with length units, in particle
order. Only the input selections use prepared indices. The three hashes
cover the immediate map, coordinates converted to little-endian float64 nm
in particle order, and the supplied OpenMM System XML. They identify current
inputs. The force-field name comes from model metadata. The effective cutoff,
dielectric and switching distance come from the force. Retain the owning
prepared system for the chemical identities of the partitions.

Use {func}`molsysmt.molecular_mechanics.get_non_bonded_potential_energy`
on an OpenMM Reference context and mapped particle indices for an independent
crossed total. The reported tolerance is for numerical comparison on the
tested profile. Cancellation can affect a difference of large energies.
A crossed potential at fixed coordinates does not establish a binding free
energy. With `return_recorda=True`, the accompanying operation records
`partition_energies` with coverage, totals, input identities and a report
digest. Keep the complete matrices in the scientific report. If you also
need a record of the full exception inventory, call
{func}`molsysmt.molecular_mechanics.get_non_bonded_pair_parameters`
separately with `return_recorda=True`.
