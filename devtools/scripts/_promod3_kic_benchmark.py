"""Apply ProMod3 kinematic closure to the donors in a frozen CCD ranking plan."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from runpy import run_path
from time import perf_counter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_directory", type=Path)
    parser.add_argument("ccd_assessment", type=Path)
    parser.add_argument("ranking_plan", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    from promod3 import loop, modelling

    started = perf_counter()
    worker_path = (
        Path(__file__).resolve().parents[2] / "molsysmt/build/_promod3_loop_worker.py"
    )
    worker = run_path(str(worker_path))
    plan, plan_hash, schema, model = worker["load_staged_model"](args.case_directory)
    (gap,) = model.gaps
    left, right = gap.before.number.GetNum(), gap.after.number.GetNum()
    assessment_bytes = args.ccd_assessment.read_bytes()
    assessment = json.loads(assessment_bytes)
    ranking_plan_bytes = args.ranking_plan.read_bytes()
    ranking_plan = json.loads(ranking_plan_bytes)
    database_hashes = worker["database_hashes"]()
    if (
        schema != "molsysmt.loop_benchmark_candidates@1"
        or assessment["provider"] != "ProMod3"
        or assessment["plan_sha256"] != plan_hash
        or assessment["database_sha256"] != database_hashes
        or not assessment["donor_screen"]
        or ranking_plan["schema"] != "molsysmt.loop_ranking_plan@1"
        or ranking_plan["assessment_sha256"] != sha256(assessment_bytes).hexdigest()
        or ranking_plan["case"] != plan["case"]
    ):
        raise ValueError(
            "The ranking plan must identify the source, assessment and donors."
        )

    seeds = [row["candidate_id"] for row in ranking_plan["candidates"]]
    if not seeds or len(seeds) != len(set(seeds)):
        raise ValueError("The comparison requires distinct donor fragments.")
    expected_donors = {
        row["candidate_id"]: row["fragment_info"] for row in assessment["candidates"]
    }
    structures, fragments = loop.LoadStructureDB(), loop.LoadFragDB()
    candidates = modelling.LoopCandidates.FillFromDatabase(
        gap.before, gap.after, gap.full_seq, fragments, structures, extended_search=True
    )
    for index in seeds:
        if (
            worker["fragment_identity"](candidates, index, structures)
            != expected_donors[index]
        ):
            raise ValueError(f"Fragment {index} no longer identifies the CCD donor.")
    chosen = candidates.Extract(seeds)

    # Use the first, middle and last missing positions as the three pivots.
    length = len(gap.full_seq) - 2
    pivots = (1, (length + 1) // 2, length)
    if length < 3:
        raise ValueError("The comparison requires three internal pivot positions.")
    parent_indices = chosen.ApplyKIC(gap.before, gap.after, *pivots)
    if len(parent_indices) != len(chosen):
        raise ValueError("The closure results do not match their parent fragments.")
    rows = []
    counts = Counter()
    if chosen:
        ranking = worker["backbone_scores"](model, chosen, left)
        for index in sorted(range(len(chosen)), key=lambda i: (ranking[i], i)):
            donor = seeds[parent_indices[index]]
            counts[donor] += 1
            rows.append(
                dict(
                    candidate_id=f"{donor}-kic-{counts[donor]}",
                    donor_candidate_id=donor,
                    fragment_info=expected_donors[donor],
                    backbone_score=float(ranking[index]),
                    **worker["candidate_coordinates"](
                        model, chosen[index], left, right
                    ),
                )
            )

    with args.output.open("x") as stream:
        json.dump(
            dict(
                schema=schema,
                plan_sha256=plan_hash,
                ranking_plan_sha256=sha256(ranking_plan_bytes).hexdigest(),
                ccd_assessment_sha256=sha256(assessment_bytes).hexdigest(),
                provider="ProMod3",
                receipt="executed_kinematic_closures",
                method="FillFromDatabase + ApplyKIC + ReconstructSidechains",
                packages=[
                    worker["package"](name)
                    for name in ("promod3", "openstructure", "python")
                ],
                database_sha256=database_hashes,
                pivots=pivots,
                donors=seeds,
                solutions_per_donor={donor: counts[donor] for donor in seeds},
                elapsed_seconds=perf_counter() - started,
                candidates=rows,
            ),
            stream,
            indent=2,
            allow_nan=False,
        )
        stream.write("\n")


if __name__ == "__main__":
    main()
