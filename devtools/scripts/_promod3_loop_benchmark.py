"""Generate a bounded fragment shortlist in a separate ProMod3 environment."""

import argparse
import json
import os
import sys
from hashlib import file_digest, sha256
from pathlib import Path
from time import perf_counter


def package(name):
    (record,) = (Path(sys.prefix) / "conda-meta").glob(f"{name}-*.json")
    data = json.loads(record.read_text())
    return {key: data[key] for key in ("name", "version", "build")}


def database_hashes():
    data = Path(os.environ["PROMOD3_SHARED_DATA_PATH"]) / "loop_data"
    hashes = {}
    for name in ("frag_db.dat", "structure_db.dat"):
        with (data / name).open("rb") as stream:
            hashes[name] = file_digest(stream, "sha256").hexdigest()
    return hashes


def run(directory, limit):
    from ost import io, seq
    from promod3 import loop, modelling

    started = perf_counter()
    plan_bytes = (directory / "plan.json").read_bytes()
    plan = json.loads(plan_bytes)
    template_path = directory / "observed.pdb"
    if (
        plan["schema"] != "molsysmt.loop_benchmark_plan@1"
        or sha256(template_path.read_bytes()).hexdigest() != plan["template_pdb_sha256"]
    ):
        raise ValueError("The PDB does not match the staged plan.")
    template = io.LoadPDB(str(template_path))
    observed = "".join(residue.one_letter_code for residue in template.residues)
    if observed != plan["template_sequence"].replace("-", ""):
        raise ValueError("ProMod3 input sequence differs from the exported sequence.")
    alignment = seq.CreateAlignment(
        seq.CreateSequence("target", plan["model_sequence"]),
        seq.CreateSequence("observed", plan["template_sequence"]),
    )
    alignment.AttachView(1, template.CreateFullView())
    model = modelling.BuildRawModel(alignment, aln_preprocessing=False)
    (gap,) = model.gaps
    left, right = gap.before.number.GetNum(), gap.after.number.GetNum()
    if left != plan["position"] or right - left != len(plan["missing"]) + 1:
        raise ValueError("ProMod3 resolved a different gap than the staged plan.")

    databases = database_hashes()
    structure_db, fragment_db = loop.LoadStructureDB(), loop.LoadFragDB()
    candidates = modelling.LoopCandidates.FillFromDatabase(
        gap.before,
        gap.after,
        gap.full_seq,
        fragment_db,
        structure_db,
        extended_search=True,
    )
    found = len(candidates)
    indices = candidates.ApplyCCD(
        gap.before, gap.after, max_iterations=500, rmsd_cutoff=0.1
    )
    rows = []
    if candidates:
        modelling.SetupDefaultBackboneScoring(model)
        scores = modelling.ScoreContainer()
        candidates.CalculateBackboneScores(scores, model, ["cbeta", "clash"], left)
        ranking = scores.LinearCombine({"cbeta": 1, "clash": 1})
        for index in sorted(range(len(candidates)), key=lambda i: (ranking[i], i))[
            :limit
        ]:
            candidate = model.Copy()
            modelling.InsertLoopClearGaps(
                candidate, candidates[index], candidate.gaps[0]
            )
            modelling.ReconstructSidechains(
                candidate.model, keep_sidechains=True, build_disulfids=False
            )
            residues = {
                residue.number.GetNum(): {
                    atom.name: (atom.pos.x, atom.pos.y, atom.pos.z)
                    for atom in residue.atoms
                }
                for residue in candidate.model.residues
            }
            info = candidates.GetFragmentInfo(index)
            rows.append(
                {
                    "candidate_id": int(indices[index]),
                    "fragment_info": {
                        key: int(getattr(info, key))
                        for key in ("chain_index", "offset", "length")
                    },
                    "backbone_score": float(ranking[index]),
                    "residue_coordinates_angstrom": [
                        residues[i] for i in range(left + 1, right)
                    ],
                    "flank_backbone_angstrom": [
                        residues[i][atom]
                        for i in (left, right)
                        for atom in ("N", "CA", "C", "O")
                    ],
                }
            )
    return {
        "schema": "molsysmt.loop_benchmark_candidates@1",
        "plan_sha256": sha256(plan_bytes).hexdigest(),
        "provider": "ProMod3",
        "receipt": "executed_fragment_shortlist",
        "method": "FillFromDatabase + ApplyCCD + ReconstructSidechains",
        "packages": [package(name) for name in ("promod3", "openstructure", "python")],
        "options": {
            "extended_search": True,
            "ccd_max_iterations": 500,
            "ccd_rmsd_cutoff_angstrom": 0.1,
            "backbone_scoring_weights": {"cbeta": 1, "clash": 1},
            "candidate_limit": limit,
        },
        "database_sha256": databases,
        "found": found,
        "closed": len(candidates),
        "elapsed_seconds": perf_counter() - started,
        "candidates": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--limit", type=int, default=12)
    args = parser.parse_args()
    if args.limit <= 0:
        parser.error("--limit must be positive")
    result = run(args.directory, args.limit)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
