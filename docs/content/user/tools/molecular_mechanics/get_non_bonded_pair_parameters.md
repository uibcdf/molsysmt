(Tutorial_Get_non_bonded_pair_parameters)=
# Inspecting pair parameters

Use {func}`molsysmt.molecular_mechanics.get_non_bonded_pair_parameters` to
ask how one OpenMM model treats a pair of **prepared atoms**. A geometric
overlap depends on radii and distance. The compiled model can suppress a
pair or replace its ordinary nonbonded parameters.

## Comparing exclusions

This example uses the prepared indices before the OpenMM export. Each
requested pair retains its orientation, even if the particles are reordered.
Omit `atom_pairs` to obtain just the two exception inventories.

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
