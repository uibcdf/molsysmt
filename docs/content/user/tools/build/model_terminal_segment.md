(Tutorial_Model_terminal_segment)=
# Model a terminal peptide segment

Use {func}`molsysmt.build.model_terminal_segment` to propose coordinates for
a known sequence extending one end of an existing peptide or protein.
Biopython supplies internal coordinates for the missing segment and the
adjacent amino acid. MolSysMT fits the three backbone anchors to the
receiver. Install Biopython in the same environment as MolSysMT.

The receiver needs one coordinate structure and one chemical state. A
{ref}`Bio.PDB structure <Tutorial_Form_biopython_PDBStructure>` supplies
coordinates and atom labels but no bond graph. If you start from that
form, provide a chemical state with the verified connectivity of the
observed segment before modeling the extension.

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

## Inspect alternative side chains

If a modeled side chain clashes with its surroundings, set `max_attempts`
above one. The budget includes the original fit and unsuccessful proposals.

```python
result, record = msm.build.model_terminal_segment(
    receiver, gap, max_attempts=6, return_recorda=True,
    anchor_source={"origin": "synthetic"},
)
search = result["report"]["search"]
for index in search["passing_candidate_indices"]:
    proposal = result["candidates"][index]
    print(index, proposal["report"].get("rotamers", []))
```

Candidate zero and the top-level coordinates and status describe the
original fit, even if another candidate passes. Inspect each proposal's
`report` before passing its `residue_coordinates` to the insertion tool.
MolSysMT keeps the receiver and modeled backbone fixed. It samples Top8000
rotamers of modeled side chains with movable atoms in the original contacts.
Backbone clashes and proline ring adjustments lie outside this search.

Check `search["stop_reason"]`. A single attempt can mean the fit had
`no_contacts`, there was `no_rotatable_contact`, or the fit was
`candidate_unavailable`. A search ends at `attempt_limit` or when all
combinations have been tried (`rotamers_exhausted`). An empty list of
passing indices means every attempted proposal needs review.

[Workflow for evaluating candidates](../../cookbook/reconstructing_terminal_segments.md)
