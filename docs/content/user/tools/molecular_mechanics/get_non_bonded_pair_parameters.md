(Tutorial_Get_non_bonded_pair_parameters)=
# Inspecting pair parameters

Use {func}`molsysmt.molecular_mechanics.get_non_bonded_pair_parameters` to
inspect a native particle table or ask how an OpenMM model treats a pair
of **prepared atoms**. A geometric overlap depends on radii and distance.
The mechanical model can suppress a pair or replace its ordinary nonbonded
parameters.

## Inspecting native pairs

This example supplies three particles and two atoms. Particle 1 has no
atom. The model excludes its interaction with particle 2. We can still
inspect this pair even though it has no entry on the atom axis.

```python
import molsysmt as msm
from molsysmt.native import MolecularMechanics

q = msm.pyunitwizard.quantity
inspect_pairs = msm.molecular_mechanics.get_non_bonded_pair_parameters
model = MolecularMechanics(particle_parameters={
    "atom_to_particle": [2, 0],
    "mass": q([1., 0., 16.], "Da"),
    "charge": q([0.4, -0.8, 0.4], "elementary_charge"),
    "sigma": q([0.2, 0., 0.4], "nm"),
    "epsilon": q([1., 0., 4.], "kJ/mol"),
    "combining_rule": "lorentz-berthelot",
    "exceptions": {
        "particle_pairs": [[2, 1]],
        "charge_product": q([0.], "elementary_charge**2"),
        "sigma": q([0.3], "nm"),
        "epsilon": q([0.], "kJ/mol"),
    },
})
report = inspect_pairs(model, particle_pairs=[[1, 2], [2, 0]])
assert report["status"] == "evaluated"
assert report["excluded_particle_pairs"] == [[1, 2]]
assert report["excluded_pairs"] == [] and report["n_unmapped_exceptions"] == 1
excluded, normal = report["pairs"]
assert excluded["atom_indices"] == [-1, 0] and excluded["exception_index"] == 0
assert normal["atom_indices"] == [0, 1] and normal["epsilon_kj_mol"] == 2.
assert inspect_pairs(model, atom_pairs=[[0, 1]])["pairs"] == [normal]
```

Choose one input axis per call. A `-1` in a returned atom pair means the
particle has no atom. Never use that value to index coordinates. A native
report gives all excluded and modified particle pairs in
`excluded_particle_pairs` and `exception_particle_pairs`. The two atom
inventories include only pairs with two mapped atoms. Requested rows keep
their order and direction. `exception_index` points into the supplied table.

`MolSys`, `MolecularMechanics` and the typed `MolecularMechanicsDict` use
the working particle table. For a saved set, call
`inspect_pairs(source.get_mechanical_parameters(index))` after checking
its binding. Missing particles or missing pair data yield `unevaluated`
and null inventories. Supplying `exceptions={}` with an explicit rule
certifies an empty inventory. See [Nonbonded pairs](../../foundations/native_world/classes/molsysmt_MolecularMechanics.md#nonbonded-pairs)
for both supported rules. Native inspection works without OpenMM.

## Comparing exclusions

This example uses the prepared indices before the OpenMM export. Each
requested pair retains its orientation, even if the particles are reordered.
Alternatively supply `particle_pairs` in OpenMM order. Omit both pair
arguments to obtain just the two atom inventories.

```python
import molsysmt as msm

peptide = msm.build.build_peptide("AceAlaNme")
model = msm.third_party.openmm.build_parameterized_system(peptide, {})
inspect_pairs = msm.molecular_mechanics.get_non_bonded_pair_parameters
report = inspect_pairs(model, atom_pairs=[[1, 0], [0, 1]])
assert report["status"] == "evaluated"
assert report["pairs"][0]["atom_indices"] == [1, 0]
screen = msm.structure.get_steric_overlaps(
    peptide, structure_index=report["structure_index"],
    excluded_pairs=report["excluded_pairs"],
    exception_pairs=report["exception_pairs"],
    exclude_bonded_within=0,
)
assert screen["n_pairs_excluded"] == len(report["excluded_pairs"])
```

For the same pair domain, run a second screen with only a bond-path exclusion
to compare that convention with the model. A modified exception can still
contribute to the interaction. Passing it as `exception_pairs` marks the
witness while preserving its geometric evaluation.

## Interpreting parameters

| Classification | Effective OpenMM parameters |
| --- | --- |
| `normal` | Product of the particle charges, arithmetic mean of sigma and geometric mean of epsilon. A zero interaction is possible. |
| `excluded` | The force explicitly assigns both zero charge product and zero epsilon. Sigma can still have a stored value. |
| `modified` | The exception supplies the three parameters directly. This includes scaled 1–4 pairs. |

`charge_product_e2`, `sigma_nm` and `epsilon_kj_mol` use squared elementary
charges, nanometers and kilojoules per mole. Sigma is a Lennard-Jones length.
The steric screen continues to use its own atomic radii. This inspection does
not compute an energy, apply cutoffs or decide whether to accept a pose.

## Checking coverage

Only use the lists when `status == "evaluated"`. Incomplete atom maps,
unsupported forces, multiple nonbonded forces or parameter offsets leave
the lists null and supply a reason. The immediate map in
`model["report"]["atom_map"]` covers all prepared atoms, including generated
hydrogens. An earlier experimental atom axis may lack some of them.

With Recorda installed, request `report, record = inspect_pairs(model,
atom_pairs=[[1, 0]], return_recorda=True)`. Inspect
`record.operations[0]["outputs"]["non_bonded_pairs"]` for the status and
model fingerprints. Keep the full report with the model. See
{ref}`Cookbook_Permuting_Export_Order` for mapped coordinates.
