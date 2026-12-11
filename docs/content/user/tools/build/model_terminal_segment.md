(Tutorial_Model_terminal_segment)=
# Model a terminal peptide segment

Use {func}`molsysmt.build.model_terminal_segment` to propose coordinates for
a known sequence extending one end of an existing peptide or protein.
Biopython supplies internal coordinates for the missing segment and the
adjacent amino acid. MolSysMT fits the three backbone anchors to the
receiver. Install Biopython in the same environment as MolSysMT.

```python
import molsysmt as msm

receiver = msm.build.build_peptide("AlaSerLysPro")
gap = {(0, 0): ["MET"]}
candidate = msm.build.model_terminal_segment(
    receiver, gap, anchor_source={"origin": "synthetic"},
)
report = candidate["report"]
if report["status"] == "passes_geometry_screen":
    inserted = msm.build.add_missing_residues(
        receiver, gap, candidate["residue_coordinates"], return_report=True,
    )
```

The insertion position uses the observed chain order. For a C-terminal
extension, use the position just after the last group. Inspect the report's
trans geometry, chirality, contacts and preparation warnings before inserting.
The fit RMSD describes the anchor fit. Positional uncertainty of the missing
segment remains uncalibrated. A candidate with short contacts still exposes
its coordinates and the atom pairs for inspection.
Atoms with missing elements take part in the contact screen. A short contact
involving one prompts review and reports the affected atom index.
[Workflow for evaluating candidates](../../cookbook/reconstructing_terminal_segments.md)
