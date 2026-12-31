(Cookbook_Permuting_Export_Order)=
# Restoring atom order

*Reordering a known export axis while retaining molecular correspondence.*

A producer may deliberately traverse atoms in a different order. When its exact
bijection is known, apply it to all supported molecular domains with
{func}`molsysmt.basic.permute_atoms`. Do not infer correspondence from matching
counts, coordinates or atom names. This recipe uses a reverse traversal so the
expected mapping is independent of any writer's implementation.

:::{versionadded} 1.0.0
:::

## Recording the traversal

```python
import molsysmt as msm
molsys = msm.convert(msm.systems['caffeine']['caffeine.sdf'])
order = list(range(molsys.get_n_atoms() - 1, -1, -1))
transformed = msm.permute_atoms(molsys, order, return_report=True)
molsys_reordered = transformed['molecular_system']
assert transformed['report']['output_to_source_atom_indices'].tolist() == order
```

This changes the whole molecular atom axis, including stored bond references.
It does not add coordinates, establish chemical equivalence or recalculate a
scientific assignment. Keep the original preparation/export reports; their axes
remain historical. Use {func}`molsysmt.element.atom.compose_atom_maps` to compose the
new transform at its actual position in a workflow.

If only structural data is available, the same permutation accepts native
`Structures` directly. Its reusable conversion to MolSys keeps Topology and
ChemicalStates absent; see
{ref}`user-foundations-native-world-classes-molsysmt-structures`.

## Restoring and saving

```python
from tempfile import TemporaryDirectory
from pathlib import Path
molsys_restored = msm.permute_atoms(molsys_reordered,
    transformed['report']['source_to_output_atom_indices'])
assert molsys_restored.topology.atoms.atom_name.tolist() == molsys.topology.atoms.atom_name.tolist()
with TemporaryDirectory() as directory:
    path = Path(directory) / 'restored.h5msm'
    msm.convert(molsys_restored, to_form=path)
    loaded = msm.convert(path, to_form='molsysmt.MolSys')
    assert loaded.topology.atoms.atom_id.tolist() == molsys.topology.atoms.atom_id.tolist()
    legacy_path = Path(directory) / 'restored_05.h5msm'
    msm.convert(molsys_restored, to_form=legacy_path, format_version='0.5')
    legacy = msm.convert(legacy_path, to_form='molsysmt.MolSys')
    assert legacy.topology.atoms.atom_id.tolist() == molsys.topology.atoms.atom_id.tolist()
```

The first write uses the public H5MSM 1.0 default. The second explicitly requests
0.5 compatibility, retaining supported structural, topological, chemical and
named interaction domains. Version 0.5 does not persist experimental
MolecularMechanics; this example has no mechanical parameters. The returned map
is a sidecar, not a new molecular-file domain. Reordering a complete result
requires resident output memory even though coordinates are read in blocks.
Unsupported native extensions fail before publication of an output.

## Returning OpenMM coordinates to the prepared axis

This example requires OpenMM. Put a peptide's hydrogens at the end to
simulate a prepared inventory with interleaved groups. The builder handles
the export order, so the caller can keep using the prepared atom indices.

```python
import numpy as np

peptide = msm.build.build_peptide("AceAlaNme")
heavy = msm.select(peptide, 'atom_type != "H"')
hydrogens = msm.select(peptide, 'atom_type == "H"')
prepared = msm.permute_atoms(peptide, [*heavy, *hydrogens])
model = msm.third_party.openmm.build_parameterized_system(
    prepared, group_templates={}, forcefield="AMBER14",
    constraints=None, rigid_water=False, remove_cm_motion=False,
)
check = msm.third_party.openmm.verify_parameterized_system(prepared, model)
assert check["status"] == "verified"
mapping = model["report"]["atom_map"]
to_particle = mapping["source_to_output_atom_indices"]
to_prepared = mapping["output_to_source_atom_indices"]
assert model["report"]["particle_order"] == "group_index"
assert np.array_equal(to_prepared[to_particle], np.arange(len(to_particle)))
positions = msm.pyunitwizard.get_value(model["coordinates"], to_unit="nm")
initial = msm.pyunitwizard.get_value(prepared.structures.coordinates, to_unit="nm")
np.testing.assert_array_equal(positions[:, to_particle, :], initial)
pairs = msm.molecular_mechanics.get_non_bonded_pair_parameters(model, [[1, 0]])
assert pairs["status"] == "evaluated"
assert pairs["pairs"][0]["particle_indices"] == to_particle[[1, 0]].tolist()
cross = msm.molecular_mechanics.get_non_bonded_partition_energies(
    model, selection=[[0], [1]], selection_2=[2, 3], return_cell_coverage=True
)
assert cross["status"] == "evaluated" and cross["shape"] == [2, 1]
for digest in ("system_sha256", "atom_map_sha256"):
    assert pairs[digest] == cross[digest]
for name, counts in cross["cell_coverage"].items():
    assert np.sum(counts) == cross["coverage"][name]
for digest in ("system_sha256", "coordinates_nm_sha256", "atom_map_sha256"):
    assert check["observed"][digest] == cross[digest]
np.testing.assert_allclose(sum(sum(row) for row in cross["energies"]["total_kj_mol"]),
                           cross["totals"]["total_kj_mol"])
```

These checks establish that both queries used the same System and
atom map. Only the energy calculation also needs the particle positions.
Keep the two reports separately when you need both the model-wide
exceptions and the pairs crossing your selections.

You can check the crossed total with a live OpenMM Context. Map each
selection to particle indices and keep the same coordinates and force
settings. If you later change a global parameter, the Context query
uses its current value.

```python
import openmm

context = openmm.Context(
    model["system"], openmm.VerletIntegrator(0.001),
    openmm.Platform.getPlatformByName("Reference"),
)
context.setPositions(positions[0] * openmm.unit.nanometer)
energy = msm.molecular_mechanics.get_non_bonded_potential_energy(
    context, selection=to_particle[[0, 1]], selection_2=to_particle[[2, 3]],
)
np.testing.assert_allclose(
    msm.pyunitwizard.get_value(energy, to_unit="kJ/mol"),
    cross["totals"]["total_kj_mol"], atol=1e-5, rtol=1e-9,
)
```

With {ref}`Recorda <Cookbook_Recording_Molecular_Operations>` installed and
output capture enabled, you can replace the energy call above with the
following check. Verify the System and positions before comparing the
energies. The recorded selections refer to the particles in the Context.

```{code-block} python
:caption: Checking the live measurement with Recorda

energy, operation = msm.molecular_mechanics.get_non_bonded_potential_energy(
    context, selection=to_particle[[0, 1]], selection_2=to_particle[[2, 3]],
    return_recorda=True,
)
outputs = operation.operations[0]["outputs"]
live = outputs["non_bonded_model"]
for key in ("system_sha256", "coordinates_nm_sha256"):
    assert live[key] == cross[key]
measured = outputs["non_bonded_energy"]
assert measured["rows"]["particle_indices"] == [to_particle[[0, 1]].tolist()]
np.testing.assert_allclose(measured["scalar_kj_mol"], cross["totals"]["total_kj_mol"],
                           atol=1e-5, rtol=1e-9)
```

You can now check whether four other measurements refer to this model.
Read the recipe and count from the supplied System. For energy and forces
use its initialized Context. Both evaluations cover the whole model even
though we keep the forces on only two particles.

```{code-block} python
:caption: Comparing model and state evidence with Recorda

mechanics = msm.molecular_mechanics
recipe, model_op = mechanics.get_model_recipe(model["system"], return_recorda=True)
count, count_op = mechanics.get_degrees_of_freedom(model["system"], return_recorda=True)
total, energy_op = mechanics.get_potential_energy(context, return_recorda=True)
forces, force_op = mechanics.get_forces(
    context, selection=to_particle[[0, 1]], return_recorda=True,
)
declared = model_op.operations[0]["outputs"]["model_recipe"]
degrees = count_op.operations[0]["outputs"]["degrees_of_freedom"]
potential = energy_op.operations[0]["outputs"]["potential_energy"]
force_model = force_op.operations[0]["outputs"]["force_model"]
assert count == degrees["count"]
for evidence in (declared, degrees, potential, force_model):
    assert evidence["system_sha256"] == live["system_sha256"]
for key in ("coordinates_nm_sha256", "box_nm", "global_parameters_sha256"):
    assert potential[key] == force_model[key]
```

These checks can detect different inputs. They cannot establish whether
every edit to a force has reached an existing Context. After editing the
System, synchronize the Context before
comparing results. The two live measurements report
`parameter_synchronization="unverified"`.

For coordinates read from an OpenMM State with shape `(n_particles, 3)`,
use `particle_positions[to_particle, :]`. The mapped minimizer performs
this projection itself. A short optimization illustrates writeback without
assuming convergence.

```python
result = msm.molecular_mechanics.potential_energy_minimization(
    prepared, prepared_model=model, mobile_selection="all",
    platform="Reference", max_iterations=3, return_report=True,
)
np.testing.assert_array_equal(result["report"]["mobile_particle_indices"], to_particle)
assert result["molecular_system"] is not prepared
```

To try experimental FIRE on the same mapped model, start from the
original prepared structure. Check both the map and the stopping condition.

```python
trial = msm.molecular_mechanics.potential_energy_minimization(
    prepared, prepared_model=model, method="FIRE", mobile_selection=[2, 0],
    platform="Reference", max_iterations=100, return_report=True,
)
info = trial["report"]
np.testing.assert_array_equal(info["mobile_particle_indices"], to_particle[[2, 0]])
print(info["stop_reason"], info["force_rms"])
```

## Comparing two reaction fields

Use the prepared peptide above. Keep the cutoff and atom mapping fixed.
Build both models before creating their independent Contexts.

```python
settings = dict(non_bonded_method="CutoffNonPeriodic", cutoff_distance="1 nm")
build = msm.third_party.openmm.build_parameterized_system
control = build(prepared, {}, **settings)
trial = build(prepared, {}, **settings, reaction_field_dielectric=1.0)
key = "reaction_field_dielectric"
for variant in (control, trial):
    recipe = msm.molecular_mechanics.get_model_recipe(variant["system"])
    force, = recipe["effective"]["nonbonded"]
    assert variant["report"][key]["applicable"]
    assert variant["report"][key]["effective"] == force[key]
assert control["report"][key]["requested"] is None
assert trial["report"][key]["effective"] == 1.0
np.testing.assert_array_equal(
    control["report"]["atom_map"]["source_to_output_atom_indices"],
    trial["report"]["atom_map"]["source_to_output_atom_indices"],
)
```

A value of 1.0 retains the cutoff and the potential shift. Changing the
nonbonded method to `NoCutoff` would also change the range of dispersion
interactions.

## Checking CHARMM force switching

Use a small periodic water box to check a mapped force switch without
starting dynamics. The same profile retains NBFIX and special pairs
when the system provides them.

```python
import numpy as np
import molsysmt as msm

bridge = msm.third_party.openmm
box = msm.pyunitwizard.quantity(2.6 * np.eye(3), "nm")
water = msm.build.make_water_box(box)
model = bridge.build_parameterized_system(
    water, {}, forcefield="CHARMM36", water_model="TIP3P",
    non_bonded_method="PME", rigid_water=True,
    lennard_jones_switch="charmm_force", switch_distance="1 nm", cutoff_distance="1.2 nm",
)
assert bridge.verify_parameterized_system(water, model)["status"] == "verified"
switch = model["report"]["lennard_jones_switch"]
assert (switch["switch_distance_nm"], switch["cutoff_distance_nm"]) == (1.0, 1.2)
assert switch["n_special_pairs"] == 0
```

With Recorda installed, add `return_recorda=True` and unpack `model, record`.
Inspect `openmm_parameterization` in the record to recover the same settings.
For the energy convention see {ref}`Tutorial_CHARMM_Force_Switch`.

:::{admonition} Related Tools & References
:class: dropdown seealso

- {ref}`Tutorial_Permute_Atoms`: full permutation contract and limits.
- {ref}`Tutorial_Compose_Atom_Maps`: composition of declared preparation/export maps.
- {ref}`user-foundations-native-world-classes-molsysmt-molsys`: native domain ownership.
:::

## Checking a pair after particle reordering

For the {ref}`soft-core control <Tutorial_OpenMM_Softcore>`, supply both
selections on the source axis. Confirm the particle correspondence of each
side before constructing a Context. For example, for a compatible model
with at least eleven mapped particles, run the following check.

```python
pair = msm.third_party.openmm.build_softcore_system(source, model, [0], [10])
report = pair["report"]
forward = model["report"]["atom_map"]["source_to_output_atom_indices"]
for side in ("a", "b"):
    assert report["particle_indices_" + side] == [
        forward[i] for i in report["atom_indices_" + side]
    ]
print(report["n_coupled_pairs"], report["n_cross_exceptions"])
```

Read positions from the returned particle-order coordinates. Keep the
verified original and the coupled copy separate.
