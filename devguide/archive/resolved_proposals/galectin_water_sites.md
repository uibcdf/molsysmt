---
summary: Qualify public template application and indexed waters on a mapped AMBER subset.
issue: MolI/molsysmt#813
status: resolved
opened: 2026-12-28
closed: 2026-12-28
verification: measured
area: [physchem, chemical_states, form]
guard: devtools/tests/test_galectin_water_sites.py::test_mapped_explicit_waters_across_ten_structures
normative: devguide/forms_and_conversions.md
blocked_by: []
supersedes: []
---

# Checking water recognition on a mapped galectin-3 trajectory subset

## What

[PharmacophoreMT #203](https://git.uibcdf.org/MolI/pharmacophoremt/issues/203)
needs indexed waters for a separate bridge analysis. The original
[J. Choutka v2 deposit](https://zenodo.org/records/20086271) supplies
coordinates, a periodic cell and an AMBER graph. The [partition fix](../resolved_bugs/amber_molecule_partition.md)
keeps protein and ligand disjoint. The original formal charges remain
missing. Mechanical partial charges are independent and cannot supply
them. The water recognizer must still reject the raw input.

## How

Use the [public example](../../../devtools/tests/test_galectin_water_sites.py).
The four files under the shared input directory belong to PharmacophoreMT.
Elsewhere provide the two trajectory files and initial PDB from the
`REST_trajectories/rest_thiolactose_combined` example together with
`structures/thiolactose.sdf`. Put all four in one directory. The test
verifies their SHA-256 digests before reading them.

```bash
export MOLSYS_GALECTIN_INPUTS=/fast_data_2/MolI/pharmacophoremt/local_data/phmt-galectin-inputs-20261228.RYN6154E/input
python -B -m pytest --receptor=llm -q devtools/tests/test_galectin_water_sites.py
```

Select the complete 138-group protein, the 45-atom ligand and the first
and last waters in source order. Keep the extraction array. These
2,281 atoms are closed under connectivity. The [recipe](../../../docs/content/user/cookbook/applying_chemical_templates.md#checking-indexed-waters-in-a-solvated-amber-trajectory)
makes four transfers using `require_same_graph`. Treat the following
choices as hypotheses for this control.

- Use charged termini and explicit H. The source ring hydrogens agree
  with HID at zero-based groups 45, 95 and 104 and HIE at 110. Only
  N-terminal Pro H3 maps to H under a different name. Map the other
  atoms by group position, name and element.
- Use RDKit stereo handling for the V3000 ligand and discard the SD
  property block on this copy. Retain the original SDF. Require unique
  positions against the initial PDB within 0.000050001 nm per coordinate,
  matching labels and elements against PRMTOP, 46 single bonds and
  explicit H. Declare the remaining nonaromatic and hydrogen fields on
  this reference. A duplicate index and a swap of the first two carbons
  both fail before recognition.
- Use neutral `O([H])[H]` for both three-site waters. The extraction axis
  maps the two local oxygen and hydrogen triples to 2275–2277 and
  23764–23766. The check preserves endpoints, IDs, all ten coordinate
  arrays and cells, state 0 and four application records through H5MSM.
  Recorda readback checks the AMBER source count and peptide graph digest.

## Why

A label match cannot establish a bijection or chemical state. Keep
the preparation decision explicit and validate the mapped graph for
each closed component. The test covers two waters and one declared
chemical state. It makes no claim about all solvent molecules, hydrogen
bond geometry, occupancy or statistical weights in REST2.

## Resolution on 28 December 2026

[Implementation](https://git.uibcdf.org/MolI/molsysmt/commit/e44d684d29a89726baec0cca3b2579a654128d00).
[PharmacophoreMT confirmed](https://git.uibcdf.org/MolI/molsysmt/issues/813#issuecomment-21286)
the result on MolSysMT `d02ab6243` with the original deposit. The 18 preparation and partition controls passed. The consumer verified the formal-charge refusal, both solute templates, the two waters and H5MSM readback. The consumer retains responsibility for the chemical model used for contact analysis.
