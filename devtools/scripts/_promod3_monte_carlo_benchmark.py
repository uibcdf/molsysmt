"""Sample de novo loop torsions against both staged protein flanks."""

import argparse
import json
import os
from hashlib import file_digest
from pathlib import Path
from runpy import run_path
from time import perf_counter

import numpy as np

_STEM_RMSD_ANGSTROM = 0.1
_DUPLICATE_DISPLACEMENT_ANGSTROM = 0.001
_WEIGHTS = {"cbeta": 1.0, "clash": 1.0}
_COOLING = (100, 5.0, 0.9)


def run(directory, attempts, steps, seed):
    from promod3 import loop, modelling

    start = perf_counter()
    worker_path = (
        Path(__file__).resolve().parents[2] / "molsysmt/build/_promod3_loop_worker.py"
    )
    worker = run_path(str(worker_path))
    _, plan_hash, schema, staged_model = worker["load_staged_model"](directory)
    if schema != "molsysmt.loop_benchmark_candidates@1":
        raise ValueError("The staged input must be a loop benchmark case.")
    torsion_path = (
        Path(os.environ["PROMOD3_SHARED_DATA_PATH"])
        / "loop_data/torsion_sampler_coil.dat"
    )
    with torsion_path.open("rb") as stream:
        torsion_table_sha256 = file_digest(stream, "sha256").hexdigest()

    ledger, rows, backbones = [], [], []
    for run_seed in range(seed, seed + attempts):
        # The Monte Carlo scorer mutates its environment. Start each run with
        # a fresh scoring environment over the same observed chain.
        model = staged_model.Copy()
        (gap,) = model.gaps
        left, right = gap.before.number.GetNum(), gap.after.number.GetNum()
        torsions = loop.LoadTorsionSamplerCoil()
        modelling.SetupDefaultBackboneScoring(model)
        sampler = modelling.PhiPsiSampler(gap.full_seq, torsions, seed=run_seed)
        closer = modelling.CCDCloser(
            gap.before, gap.after, gap.full_seq, torsions, run_seed
        )
        scorer = modelling.LinearScorer(
            model.backbone_scorer,
            model.backbone_scorer_env,
            left,
            len(gap.full_seq),
            0,
            _WEIGHTS,
        )
        cooler = modelling.ExponentialCooler(*_COOLING)
        attempt = {"seed": run_seed}
        ledger.append(attempt)
        try:
            candidates = modelling.LoopCandidates.FillFromMonteCarloSampler(
                gap.full_seq, 1, steps, sampler, closer, scorer, cooler, run_seed
            )
        except RuntimeError as error:
            attempt.update(status="sampling_error", error=str(error))
            continue

        if len(candidates) != 1:
            raise ValueError("An attempt must return exactly one ProMod3 candidate.")
        (stem_rmsd,) = candidates.CalculateStemRMSDs(gap.before, gap.after)
        attempt["stem_rmsd_angstrom"] = float(stem_rmsd)
        if not 0 <= stem_rmsd <= _STEM_RMSD_ANGSTROM:
            attempt["status"] = "stem_geometry_rejected"
            continue
        points = worker["candidate_coordinates"](model, candidates[0], left, right)
        backbone = np.asarray(
            [
                residue[atom]
                for residue in points["residue_coordinates_angstrom"]
                for atom in ("N", "CA", "C", "O")
            ]
        )
        duplicate = next(
            (
                row["candidate_id"]
                for row, other in zip(rows, backbones, strict=True)
                if np.max(np.linalg.norm(backbone - other, axis=1))
                <= _DUPLICATE_DISPLACEMENT_ANGSTROM
            ),
            None,
        )
        if duplicate is not None:
            attempt.update(status="duplicate", candidate_id=duplicate)
            continue
        attempt.update(status="closed", candidate_id=run_seed)
        backbones.append(backbone)
        rows.append({"candidate_id": run_seed, **points})

    return {
        "schema": schema,
        "plan_sha256": plan_hash,
        "provider": "ProMod3",
        "receipt": "executed_torsion_monte_carlo",
        "method": "PhiPsiSampler + CCDCloser + ReconstructSidechains",
        "packages": [
            worker["package"](name) for name in ("promod3", "openstructure", "python")
        ],
        "torsion_table_sha256": torsion_table_sha256,
        "options": {
            "attempts": attempts,
            "steps_per_attempt": steps,
            "first_seed": seed,
            "stem_rmsd_cutoff_angstrom": _STEM_RMSD_ANGSTROM,
            "backbone_duplicate_cutoff_angstrom": _DUPLICATE_DISPLACEMENT_ANGSTROM,
            "backbone_scoring_weights": _WEIGHTS,
            "cooling_frequency_start_temperature_and_factor": _COOLING,
        },
        "elapsed_seconds": perf_counter() - start,
        "attempts": ledger,
        "candidates": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--attempts", type=int, required=True)
    parser.add_argument("--steps", type=int, required=True)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    if min(args.attempts, args.steps, args.seed) <= 0:
        parser.error("attempts, steps and seed must be positive")
    result = run(args.directory, args.attempts, args.steps, args.seed)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
