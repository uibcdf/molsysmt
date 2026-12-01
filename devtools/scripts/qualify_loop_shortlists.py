"""Compare equal refinement budgets with and without a backbone diversity filter."""

import argparse
import json
from pathlib import Path

from devtools.scripts.qualify_loop_candidates import checksum, write_json
from devtools.scripts.qualify_loop_ranking import PROFILE, backbone, rmsd

BUDGET = 6
DIVERSITY_ANGSTROM = 0.75
MODE = "omega_restraints"


def shortlists(candidates, diagnosis):
    by_id = {row["candidate_id"]: row for row in candidates}
    diagnosed = {row["candidate_id"] for row in diagnosis}
    usable = {
        label for label, row in by_id.items() if row["status"] != "rejected_input"
    }
    if (
        len(by_id) != len(candidates)
        or len(diagnosed) != len(diagnosis)
        or diagnosed != usable
    ):
        raise ValueError("Diagnosis must cover each candidate with usable coordinates.")
    eligible = [
        row["candidate_id"] for row in diagnosis if row["non_l_alpha_carbons"] == 0
    ]
    coordinates = {
        label: backbone(by_id[label]["residue_coordinates_angstrom"])
        for label in eligible
    }
    diverse, close = [], []
    for label in eligible:
        if any(
            rmsd(coordinates[label], coordinates[prior]) < DIVERSITY_ANGSTROM
            for prior in diverse
        ):
            close.append(label)
        else:
            diverse.append(label)
        if len(diverse) == BUDGET:
            break
    diversified = set((diverse + close)[:BUDGET])
    return {
        "clash_order": eligible[:BUDGET],
        "diverse_clash_order": [label for label in eligible if label in diversified],
    }


def plan(assessment, diagnosis, *, complete_fixed_termini=False):
    batch = json.loads(assessment.read_text())
    clash = json.loads(diagnosis.read_text())
    identity = dict(
        case=batch["case"],
        source_sha256=batch["source_sha256"],
        assessment_sha256=checksum(assessment),
    )
    if any(clash.get(key) != value for key, value in identity.items()):
        raise ValueError("The diagnosis is from a different assessment.")
    arms = shortlists(batch["candidates"], clash["ranked_candidates"])
    refinement = PROFILE.copy()
    if complete_fixed_termini:
        refinement["complete_fixed_termini"] = True
    return dict(
        schema="molsysmt.loop_shortlist_plan@1",
        **identity,
        diagnosis_sha256=checksum(diagnosis),
        max_refinements_per_arm=BUDGET,
        minimum_backbone_rmsd_angstrom=DIVERSITY_ANGSTROM,
        mode=MODE,
        refinement=refinement,
        arms=arms,
        refine_once=list(
            dict.fromkeys(label for arm in arms.values() for label in arm)
        ),
    )


def compare(assessment, diagnosis, plan_path, receipts):
    frozen = json.loads(plan_path.read_text())
    if frozen != plan(
        assessment,
        diagnosis,
        complete_fixed_termini=frozen["refinement"].get(
            "complete_fixed_termini", False
        ),
    ):
        raise ValueError("The frozen shortlist plan does not match the inputs.")
    return compare_frozen_plan(assessment, plan_path, frozen, receipts)


def compare_frozen_plan(assessment, plan_path, frozen, receipts):
    """Evaluate receipts after the caller has verified its frozen selection."""
    batch = json.loads(assessment.read_text())
    by_id = {row["candidate_id"]: row for row in batch["candidates"]}
    evidence = {}
    for label in frozen["refine_once"]:
        receipt_path = receipts / f"{label}.json"
        time_path = receipts / f"{label}.time"
        exit_path = receipts / f"{label}.exit"
        exit_code = int(exit_path.read_text()) if exit_path.is_file() else None
        entry = dict(exit_code=exit_code)
        evidence[label] = entry
        if time_path.is_file():
            seconds, peak = time_path.read_text().splitlines()[-1].split()
            entry.update(wall_seconds=float(seconds), peak_process_rss_kib=int(peak))
        if exit_code:
            entry["status"] = "timeout" if exit_code == 124 else "failed"
            continue
        if not receipt_path.is_file():
            entry["status"] = "no_receipt"
            continue
        receipt = json.loads(receipt_path.read_text())
        expected = dict(
            schema="molsysmt.loop_refinement_benchmark@1",
            candidate_id=label,
            retained_observed_atoms=by_id[label]["retained_atoms"],
            **frozen["refinement"],
            **{
                key: frozen[key]
                for key in ("case", "source_sha256", "assessment_sha256")
            },
        )
        if any(receipt.get(key) != value for key, value in expected.items()):
            raise ValueError(f"Refinement {label} does not match the frozen plan.")
        (result,) = receipt["stages"]
        if result["mode"] != MODE:
            raise ValueError(f"Refinement {label} used a different protocol.")
        entry.update(
            status="accepted" if result["accepted"] else "rejected_geometry",
            receipt_sha256=checksum(receipt_path),
            retained_observed_atoms=receipt["retained_observed_atoms"],
            completed_fixed_atoms=receipt.get("completed_fixed_atoms", 0),
            openmm_version=result["openmm_version"],
            initial_backbone_rmsd_angstrom=receipt["initial"]["backbone_rmsd_angstrom"],
            backbone_rmsd_angstrom=result["backbone_rmsd_angstrom"],
            environment_close_pairs=result["environment_close_pairs"],
            within_gap_close_pairs=result["within_gap_close_pairs"],
            omega_outside_screen=result["omega_outside_screen"],
            non_l_alpha_carbon_group_indices=result["non_l_alpha_carbon_group_indices"],
            terminal_cn_distances_nm=[result["cn_distances_nm"][i] for i in (0, -1)],
        )

    labels = {
        label: entry["backbone_rmsd_angstrom"]
        for label, entry in evidence.items()
        if entry["status"] == "accepted"
    }
    outcomes = {}
    for arm, ids in frozen["arms"].items():
        accepted = [label for label in ids if label in labels]
        outcomes[arm] = dict(
            attempted=len(ids),
            completed=sum(
                evidence[label]["status"] in {"accepted", "rejected_geometry"}
                for label in ids
            ),
            accepted_ids=accepted,
            selected_id=accepted[0] if accepted else None,
            selected_backbone_rmsd_angstrom=labels[accepted[0]] if accepted else None,
            best_backbone_rmsd_angstrom=min(
                (labels[label] for label in accepted), default=None
            ),
            refinement_wall_seconds=sum(
                evidence[label].get("wall_seconds", 0) for label in ids
            ),
        )
    return dict(
        schema="molsysmt.loop_shortlist_comparison@1",
        case=frozen["case"],
        source_sha256=frozen["source_sha256"],
        plan_sha256=checksum(plan_path),
        raw_candidates=len(by_id),
        raw_best_backbone_rmsd_angstrom=min(
            (
                row["backbone_rmsd_angstrom"]
                for row in by_id.values()
                if "backbone_rmsd_angstrom" in row
            ),
            default=None,
        ),
        best_accepted_backbone_rmsd_angstrom=min(labels.values(), default=None),
        arms=outcomes,
        refinements=evidence,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "compare"):
        command = commands.add_parser(name)
        command.add_argument("assessment", type=Path)
        command.add_argument("diagnosis", type=Path)
        command.add_argument("output", type=Path)
        if name == "compare":
            command.add_argument("plan", type=Path)
            command.add_argument("receipts", type=Path)
        else:
            command.add_argument("--complete-fixed-termini", action="store_true")
    args = parser.parse_args()
    result = (
        plan(
            args.assessment,
            args.diagnosis,
            complete_fixed_termini=args.complete_fixed_termini,
        )
        if args.command == "plan"
        else compare(args.assessment, args.diagnosis, args.plan, args.receipts)
    )
    write_json(args.output, result)


if __name__ == "__main__":
    main()
