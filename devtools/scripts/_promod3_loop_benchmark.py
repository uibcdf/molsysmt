"""Run the same ProMod3 candidate generator used by MolSysMT."""

from pathlib import Path
from runpy import run_path


def screen_donors(candidates, structures, plan):
    from ost import seq
    from ost.seq import alg

    identity_threshold = plan.get("donor_min_identity", 0.90)
    coverage_threshold = 0.80
    reference_id = plan["reference_pdb_id"]
    target_sequence = plan["model_sequence"]
    target = seq.CreateSequence("target", target_sequence)
    exclusions = {}
    included = []
    for index in range(len(candidates)):
        chain_index = candidates.GetFragmentInfo(index).chain_index
        if chain_index not in exclusions:
            entry = structures.GetCoordInfo(chain_index)
            if entry.id[:4].upper() == reference_id:
                exclusions[chain_index] = "source_entry"
            else:
                donor = seq.CreateSequence("donor", structures.GetSequence(chain_index))
                alignment = alg.GlobalAlign(target, donor, alg.BLOSUM62, -11, -1)[0]
                paired = [
                    (a, b)
                    for a, b in zip(
                        alignment.GetSequence(0).GetString(),
                        alignment.GetSequence(1).GetString(),
                        strict=True,
                    )
                    if a != "-" and b != "-"
                ]
                near = len(paired) >= coverage_threshold * len(target_sequence) and sum(
                    a == b for a, b in paired
                ) >= identity_threshold * len(paired)
                exclusions[chain_index] = "high_identity" if near else None
        if exclusions[chain_index] is None:
            included.append(index)
    return included, {
        "reference_pdb_id": reference_id,
        "method": "OpenStructure global alignment, BLOSUM62, gap open -11, extension -1",
        "min_paired_fraction_of_target": coverage_threshold,
        "min_identity_in_paired_columns": identity_threshold,
        "tested_database_entries": len(exclusions),
        "excluded_database_entries": {
            str(index): reason
            for index, reason in exclusions.items()
            if reason is not None
        },
    }


if __name__ == "__main__":
    worker = (
        Path(__file__).resolve().parents[2] / "molsysmt/build/_promod3_loop_worker.py"
    )
    run_path(str(worker))["main"](filter_donors=screen_donors)
