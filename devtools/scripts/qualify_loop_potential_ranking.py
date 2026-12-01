"""Compare statistical potentials on a frozen pool of CCD loop candidates."""

import argparse
import json
from math import isfinite
from pathlib import Path

from devtools.scripts.qualify_loop_candidates import (
    CANDIDATE_SCHEMA,
    PLAN_SCHEMA,
    _load_staged_case,
    checksum,
    write_json,
)
from devtools.scripts.qualify_loop_shortlists import compare_frozen_plan
from devtools.scripts.qualify_loop_shortlists import plan as clash_plan
from molsysmt import pyunitwizard as puw

INPUT_SCHEMA = "molsysmt.loop_potential_input@1"
SCORE_SCHEMA = "molsysmt.loop_potential_scores@1"
METHODS = ("dope", "fiser_melo")


def stage(directory, batch_path, references):
    plan_path = directory / "plan.json"
    staged = json.loads(plan_path.read_text())
    batch = json.loads(batch_path.read_text())
    plan_hash = checksum(plan_path)
    if (
        staged.get("schema") != PLAN_SCHEMA
        or batch.get("schema") != CANDIDATE_SCHEMA
        or batch.get("plan_sha256") != plan_hash
        or staged["template_pdb_sha256"] != checksum(directory / "observed.pdb")
    ):
        raise ValueError("The fragment batch does not match the staged source.")
    source, _, _, _, _ = _load_staged_case(staged, references)
    original = puw.get_value(source.structures.coordinates, to_unit="angstrom")[0]
    atoms = source.topology.atoms
    names = source.topology.groups.group_name
    selected_groups = staged["export_group_to_source_group_indices"]
    selected_atoms = staged["export_atom_to_source_atom_indices"]
    observed = {group: {} for group in selected_groups}
    for i, name, group in atoms.iloc[selected_atoms][
        ["atom_name", "group_index"]
    ].itertuples():
        if name in observed[group]:
            raise ValueError(
                "Observed atom names must uniquely identify atoms in their group."
            )
        observed[group][name] = original[i].tolist()
    return dict(
        schema=INPUT_SCHEMA,
        case=staged["case"],
        plan_sha256=plan_hash,
        batch_sha256=checksum(batch_path),
        source_sha256=staged["source_sha256"],
        insertion_position=staged["position"],
        loop_group_names=staged["missing"],
        observed_groups=[
            dict(name=names.iat[group], atoms=observed[group])
            for group in selected_groups
        ],
        observed_system_atoms=source.topology.n_atoms,
        candidates=[
            dict(
                candidate_id=row["candidate_id"],
                atoms=row["residue_coordinates_angstrom"],
            )
            for row in batch["candidates"]
        ],
    )


def potential_order(rows, clash_order):
    scores = {row["candidate_id"]: row for row in rows}
    if len(rows) != len(scores) or not scores.keys() >= set(clash_order):
        raise ValueError(
            "Each eligible candidate needs one statistical-potential result."
        )
    clash_rank = {label: rank for rank, label in enumerate(clash_order)}
    orders = {}
    for method in METHODS:
        values = {label: scores[label][method]["total"] for label in clash_order}
        if any(not isfinite(value) for value in values.values()):
            raise ValueError(f"{method} delivered a nonfinite score.")
        orders[method] = sorted(
            clash_order, key=lambda label: (values[label], clash_rank[label])
        )
    return orders


def plan(
    assessment, diagnosis, score_input, scores_path, *, complete_fixed_termini=False
):
    baseline = clash_plan(
        assessment, diagnosis, complete_fixed_termini=complete_fixed_termini
    )
    raw = json.loads(assessment.read_text())
    staged = json.loads(score_input.read_text())
    scores = json.loads(scores_path.read_text())
    if (
        staged.get("schema") != INPUT_SCHEMA
        or scores.get("schema") != SCORE_SCHEMA
        or scores.get("score_input_sha256") != checksum(score_input)
        or staged["plan_sha256"] != raw["plan_sha256"]
        or any(
            staged[key] != baseline[key] or scores.get(key) != baseline[key]
            for key in ("case", "source_sha256")
        )
    ):
        raise ValueError("Scores and assessment must refer to the same staged loop.")
    assess_coords = {
        row["candidate_id"]: row["residue_coordinates_angstrom"]
        for row in raw["candidates"]
    }
    input_coords = {row["candidate_id"]: row["atoms"] for row in staged["candidates"]}
    if assess_coords != input_coords or len(assess_coords) != len(staged["candidates"]):
        raise ValueError(
            "The assessment and scoring input must contain the same candidate coordinates."
        )
    rows = json.loads(diagnosis.read_text())["ranked_candidates"]
    clash_order = [
        row["candidate_id"] for row in rows if row["non_l_alpha_carbons"] == 0
    ]
    orders = {
        "clash_order": clash_order,
        **potential_order(scores["scores"], clash_order),
    }
    budget = baseline["max_refinements_per_arm"]
    arms = {name: order[:budget] for name, order in orders.items()}
    return dict(
        schema="molsysmt.loop_potential_plan@1",
        **{
            key: baseline[key]
            for key in (
                "case",
                "source_sha256",
                "assessment_sha256",
                "diagnosis_sha256",
                "mode",
                "refinement",
                "max_refinements_per_arm",
            )
        },
        score_input_sha256=checksum(score_input),
        scores_sha256=checksum(scores_path),
        orders=orders,
        arms=arms,
        refine_once=list(
            dict.fromkeys(label for arm in arms.values() for label in arm)
        ),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    staging = commands.add_parser("stage")
    staging.add_argument("directory", type=Path)
    staging.add_argument("batch", type=Path)
    staging.add_argument("output", type=Path)
    staging.add_argument("--reference-directory", required=True, type=Path)
    for name in ("plan", "compare"):
        command = commands.add_parser(name)
        command.add_argument("assessment", type=Path)
        command.add_argument("diagnosis", type=Path)
        command.add_argument("score_input", type=Path)
        command.add_argument("scores", type=Path)
        command.add_argument("output", type=Path)
        if name == "compare":
            command.add_argument("plan", type=Path)
            command.add_argument("receipts", type=Path)
        else:
            command.add_argument("--complete-fixed-termini", action="store_true")
    args = parser.parse_args()
    if args.command == "stage":
        write_json(
            args.output, stage(args.directory, args.batch, args.reference_directory)
        )
        return
    frozen = json.loads(args.plan.read_text()) if args.command == "compare" else None
    complete = (
        args.complete_fixed_termini
        if frozen is None
        else frozen["refinement"].get("complete_fixed_termini", False)
    )
    result = plan(
        args.assessment,
        args.diagnosis,
        args.score_input,
        args.scores,
        complete_fixed_termini=complete,
    )
    if frozen is not None:
        if frozen != result:
            raise ValueError("The frozen shortlist plan does not match the inputs.")
        result = compare_frozen_plan(args.assessment, args.plan, frozen, args.receipts)
    write_json(args.output, result)


if __name__ == "__main__":
    main()
