(Tutorial_Get_non_bonded_partition_energies)=
# Resolving nonbonded energy by partition

Use {func}`molsysmt.molecular_mechanics.get_non_bonded_partition_energies`
with a complete parameterized model and the atom indices of the **prepared**
system. Keep all atoms of interest, including H. A partition can be a
group or any nonempty set of prepared atoms. Each atom can appear only once
across the entire request.

## Splitting a crossed total

```python
import molsysmt as msm
import numpy as np

molsys = msm.build.build_peptide("AceAlaNme")
model = msm.third_party.openmm.build_parameterized_system(molsys, {})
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
The evaluator processes atom pairs in bounded blocks.

## Reading coverage

For an evaluated request, `coverage["n_pairs"]` equals the sum of
`n_evaluated`, `n_outside_cutoff` and `n_excluded`. The evaluated count
includes `n_modified`. The oriented lists `excluded_pairs` and
`exception_pairs` refer only to the requested cross product.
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

Coordinates have shape `(1, n_particles, 3)` with length units, in particle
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
