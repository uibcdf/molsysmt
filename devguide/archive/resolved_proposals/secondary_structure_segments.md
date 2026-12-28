---
summary: Report complete secondary structure segments on supported peptide paths before selection.
issue: MolI/molsysmt#786
status: resolved
opened: 2026-12-27
closed: 2026-12-27
verification: measured
area: [structure, chemical_states]
guard: tests/structure/get_secondary_structure/test_segments.py::test_181l_segments_require_a_supported_path_for_the_same_labels
normative: devguide/recorda_provenance.md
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
    report = msm.structure.get_secondary_structure_segments(
        molsys, selection=[9, 4, 9], structure_indices=[0], chemical_state="structure"
    )
    print(report["status"], [row["segment_index"] for row in report["selection"]])
```

The native input gives `evaluated` and three references to segment 0.
The second gives `unassessed` and three null references. The
[contract tests](../../../tests/structure/get_secondary_structure/test_segments.py)
exercise both originals, a permuted group inventory, a gap with identical
flanking labels, caps, copies, a branch and an associated cyclic state.
The [independent reference](../../../tests/scientific_truth/structure/test_dssp_reference.py)
compares every segment and endpoint with changes of class in pinned GROMACS
DSSP outputs from 38 structures of 1L2Y, 1TCD B and 181L A. These complete
linear controls do not establish support for cycles or missing links.
The single-structure API remains experimental.

## Why

A local query such as `[9, 4, 9]` must preserve all three occurrences but
identify a single complete segment in the supported case. Only an ordered
path supported by the stored state justifies adjacency. Missing assignments,
unsupported paths, class changes and recognized termini require distinct
evidence. A cycle cannot acquire a fictitious terminus. Retain the original
group, chain, molecule, structure and state positions. Use the existing
DSSP provider and peptide recognizer without inferring additional chemistry.

## Resolution

[The implementation](https://git.uibcdf.org/MolI/molsysmt/commit/7d59dbccd27ce2d188df9533259d072278a8a6f0)
uses the original assignments and resolves whole runs before projection.
The guard requires identical DSSP labels in both copies yet refuses a
segment on the unsupported path. This catches grouping by adjacent labels
alone and splitting a run at the selection boundary.

[ProteinMT received this revision](https://git.uibcdf.org/MolI/molsysmt/issues/786#issuecomment-18574).
With local grouping disabled, all 62 reports agreed on 28,072 group labels
and 490 segments including their boundaries, overlaps and requested positions.
That is consumer agreement with shared DSSP evidence. Independent comparison
uses the GROMACS reference above.
