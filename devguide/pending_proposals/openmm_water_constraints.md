---
summary: Inspect water distance constraints and harmonic angles on an existing OpenMM particle axis.
issue: MolI/molsysmt#814
status: partial
opened: 2026-12-28
closed:
verification: measured
area: [third_party, molecular_mechanics, openmm]
guard: tests/third_party/openmm/test_get_water_constraints.py::test_tip3p_effective_terms_ignore_a_conflicting_request
normative: devguide/recorda_provenance.md
blocked_by: []
supersedes: []
---

# Inspecting effective water constraints

## What

[PharmacophoreMT #203](https://git.uibcdf.org/MolI/pharmacophoremt/issues/203)
needs the water terms present in an existing model. The construction
request alone cannot establish them. [7d2b45ed7](https://git.uibcdf.org/MolI/molsysmt/commit/7d2b45ed772de48aec7dab40d23a8479f013a37d)
adds [the OpenMM inspection](../../docs/content/user/tools/third_party/openmm/index.md#inspecting-water-constraints-in-a-supplied-system).
No Context, coordinate read or parameter reassignment occurs.
The caller supplies the paired Topology, including virtual sites, in
particle order. An OpenMM System by itself cannot prove this pairing.

## How

The [pinned original check](../../devtools/tests/test_galectin_water_sites.py)
uses only `solvated_system.prmtop` from the
[galectin-3 inputs](../archive/resolved_proposals/galectin_water_sites.md). Its SHA-256 is
`d508d0332104472d67fc4dba03800a46cf70bd48de47491a62426e66eeb156e5`.

```bash
export MOLSYS_GALECTIN_INPUTS=/fast_data_2/MolI/pharmacophoremt/local_data/phmt-galectin-inputs-20261228.RYN6154E/input
python -B -m pytest --receptor=llm -q \
  tests/third_party/openmm/test_get_water_constraints.py \
  devtools/tests/test_galectin_water_sites.py::test_original_amber_water_constraints_and_recorda
```

Use the original topology reader from the same construction.

```python
report, view = msm.third_party.openmm.get_water_constraints(
    system, reader.topology, constraints="hbonds", rigid_water=True,
    return_recorda=True,
)
```

The two optional settings describe the caller's request. Leave them
unset for unknown provenance. `effective` gives counts and independent
distance and angle classifications. Each row in `groups` identifies the
group, all particles and the inspected O,H,H triplet when available.
`groups_sha256` hashes the complete ordered rows. Reopen the
[Recorda evidence](../recorda_provenance.md#implemented-coverage)
to compare both the request and measurements.

## Why

On Linux, Python 3.14.10 and OpenMM 8.6.1, each AMBER model had 23,767
particles and 15,472 constraints. The original test checks every water
and reopens both Recorda journals. The first water occupies particles
2275, 2276 and 2277. Its H–O–H angle is 1.82421813 rad with a spring
constant of 836.8 kJ/(mol rad²). Each O–H target is 0.09572 nm.

| Provider with HBonds | Requested rigidWater | Waters | Constrained distances per water | Harmonic H–O–H terms per water |
| --- | --- | ---: | --- | ---: |
| Original AMBER file | True | 7,164 | O–H, O–H | 1 |
| Original AMBER file | False | 7,164 | O–H, O–H | 1 |
| amber14/tip3p.xml | True | 1 | O–H, O–H, H–H | 0 |
| amber14/tip3p.xml | False | 1 | O–H, O–H | 1 |

The AMBER reader in this OpenMM version uses the supplied bonds involving
hydrogen for HBonds. In this input it adds no H–H distance and retains
the harmonic term. The XML control has an H–H target of about 0.15139 nm
when rigid water is enabled. These observations do not certify all
AMBER or water models. Mixed and unassessed populations, zero-strength
terms, reordered particles and incomplete waters have separate controls.
Inspection covers direct constraints and explicit harmonic angles.
A decision about the simulation protocol stays with the consumer.
Independent reception is pending.
