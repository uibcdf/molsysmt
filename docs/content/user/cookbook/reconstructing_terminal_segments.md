(cookbook-reconstructing-terminal-segments)=
# Reconstruct missing terminal segments

When a reference sequence specifies missing residues at one terminus, resolve
the insertion site on the input chain and record the source of the closest
flank. Distinguish observed coordinates from a flank reconstructed by an
earlier template transfer.

If transferring from a homologous donor, pass `max_alignments` to
{func}`molsysmt.build.get_missing_residue_coordinates_from_template` to check
regional agreement across tied alignments. Check `alignment_region` before
using the transfer. A conflict or an incomplete search requires review.

1. Request a candidate from {func}`molsysmt.build.model_terminal_segment`.
   Inspect the report for internal and junction peptide geometry, Cα
   handedness and contacts with the fixed surroundings. Review contacts
   with atoms whose elements are missing. For a side-chain clash, try
   `max_attempts=6` to assess up to five alternatives with the flank and
   backbone fixed. Inspect `result["report"]["search"]["passing_candidate_indices"]`.
   Keep the case under review if the list is empty. Otherwise evaluate
   `result["candidates"][index]` for each listed index against your protocol
   and record which proposal you choose. The top-level status always refers
   to the initial fit.
2. Insert the selected candidate using {func}`molsysmt.build.add_missing_residues`
   and keep its atom map. Compare retained coordinates through the map and
   review any terminal atom removals or discarded attributes. To keep
   measured occupancies and B factors, pass
   `attribute_policy={"occupancy": "preserve", "b_factor": "preserve"}`.
   Store the result in H5MSM to retain missing entries for modeled atoms.
   With a loaded MolSysViewer view, the
   {ref}`expert add-on <user-tools-molsysviewer-reconstructing-peptide-gaps>`
   can run the same insertion and return a separate system for comparison.
3. If the chemistry supports a parameterized model, optionally minimize
   only the selected generated atoms. Recheck peptide geometry and close
   contacts after relaxation and record the decision with the original
   coordinate and anchor provenance. Record the mobile force RMS and its
   tolerance with the minimization result.

[Candidate construction](../tools/build/model_terminal_segment.md) ·
[Alpha-carbon measurement](../tools/structure/get_alpha_carbon_chirality.md) ·
[Fixed-environment minimization](../tools/molecular_mechanics/local_energy_minimization.md)
