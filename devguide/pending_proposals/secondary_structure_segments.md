---
summary: Report complete secondary structure segments on supported peptide paths before selection.
issue: MolI/molsysmt#786
status: active
opened: 2026-12-27
closed:
verification: measured
area: [structure, chemical_states]
guard:
normative:
blocked_by: []
supersedes: []
---

# Secondary structure segments on supported peptide paths

## What

[ProteinMT](https://git.uibcdf.org/MolI/proteinmt/issues/1) currently
groups DSSP assignments on the peptide paths supplied by MolSysMT.
A reusable molecular operation belongs in `structure`. Keep cross-copy
comparison and recurrence decisions with the consumer.

## How

On Linux and Python 3.14.10 at `faa5507b7`, both inputs gave C at groups
1 and 11 and H throughout groups 2 to 10. The H5MSM chain was assessed.
The PDB with inference disabled had an unassessed path in state 0.

```python
import molsysmt as msm

files = msm.systems["T4 lysozyme L99A"]
for source, options in [("181l.h5msm", {}), ("181l.pdb", {"get_missing_bonds": False})]:
    molsys = msm.convert(files[source], structure_indices=[0], **options)
    labels = msm.structure.get_secondary_structure(molsys, structure_indices=[0])
    paths = msm.chemical_states.get_peptide_termini(
        molsys, structure_indices=[0], chemical_state="structure", on_ambiguous="report"
    )
    print(labels[0, 1:12], paths["chemical_state_index"], paths["chains"][0]["status"])
```

## Why

A local query such as `[9, 4, 9]` must preserve all three occurrences but
identify a single complete segment in the supported case. Only an ordered
path supported by the stored state justifies adjacency. Missing assignments,
unsupported paths, class changes and recognized termini require distinct
evidence. A cycle cannot acquire a fictitious terminus. Retain the original
group, chain, molecule, structure and state positions. Use the existing
DSSP provider and peptide recognizer without inferring additional chemistry.
