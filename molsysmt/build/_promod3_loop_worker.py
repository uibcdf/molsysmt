"""Generate a bounded fragment shortlist in an isolated process."""

import argparse
import json
import os
import sys
from hashlib import file_digest, sha256
from pathlib import Path
from time import perf_counter


def package(name):
    matches = []
    for record in (Path(sys.prefix) / "conda-meta").glob(f"{name}-*.json"):
        data = json.loads(record.read_text())
        if data["name"] == name:
            matches.append(data)
    if len(matches) != 1:
        raise ValueError(f"Expected one Conda record for {name}, found {len(matches)}.")
    (data,) = matches
    return {key: data[key] for key in ("name", "version", "build")}


def database_hashes():
    data = Path(os.environ["PROMOD3_SHARED_DATA_PATH"]) / "loop_data"
    hashes = {}
    for name in ("frag_db.dat", "structure_db.dat"):
        with (data / name).open("rb") as stream:
            hashes[name] = file_digest(stream, "sha256").hexdigest()
    return hashes


def load_staged_model(directory):
    from ost import io, seq
    from promod3 import modelling

    plan_bytes = (directory / "plan.json").read_bytes()
    plan = json.loads(plan_bytes)
    template_path = directory / "observed.pdb"
    schemas = {
        "molsysmt.loop_benchmark_plan@1": "molsysmt.loop_benchmark_candidates@1",
        "molsysmt.promod3_loop_input@1": "molsysmt.promod3_loop_candidates@1",
    }
    schema = schemas.get(plan["schema"])
    if (
        schema is None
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
    return plan, sha256(plan_bytes).hexdigest(), schema, model


def backbone_scores(model, candidates, left):
    from promod3 import modelling

    modelling.SetupDefaultBackboneScoring(model)
    scores = modelling.ScoreContainer()
    candidates.CalculateBackboneScores(scores, model, ["cbeta", "clash"], left)
    return scores.LinearCombine({"cbeta": 1, "clash": 1})


def candidate_coordinates(model, backbone, left, right):
    from promod3 import modelling

    candidate = model.Copy()
    modelling.InsertLoopClearGaps(candidate, backbone, candidate.gaps[0])
    modelling.ReconstructSidechains(
        candidate.model, keep_sidechains=True, build_disulfids=False
    )
    residues = {
        residue.number.GetNum(): {
            atom.name: (atom.pos.x, atom.pos.y, atom.pos.z) for atom in residue.atoms
        }
        for residue in candidate.model.residues
    }
    return {
        "residue_coordinates_angstrom": [residues[i] for i in range(left + 1, right)],
        "flank_backbone_angstrom": [
            residues[i][atom] for i in (left, right) for atom in ("N", "CA", "C", "O")
        ],
    }


def fragment_identity(candidates, index, structure_db):
    info = candidates.GetFragmentInfo(index)
    donor = structure_db.GetCoordInfo(info.chain_index)
    return {
        "chain_index": int(info.chain_index),
        "offset": int(info.offset),
        "length": int(info.length),
        "structure_id": donor.id,
        "chain_name": donor.chain_name,
    }


def run(directory, limit, filter_donors=None):
    share = Path(sys.prefix) / "share"
    for variable, package_name in (
        ("OST_SHARED_DATA_PATH", "openstructure"),
        ("PROMOD3_SHARED_DATA_PATH", "promod3"),
    ):
        packaged_data = share / package_name
        if packaged_data.is_dir():
            os.environ.setdefault(variable, str(packaged_data))

    from promod3 import loop, modelling

    started = perf_counter()
    plan, plan_hash, schema, model = load_staged_model(directory)
    (gap,) = model.gaps
    left, right = gap.before.number.GetNum(), gap.after.number.GetNum()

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
    search_indices = range(found)
    donor_screen = None
    if filter_donors is not None and "reference_pdb_id" in plan:
        search_indices, donor_screen = filter_donors(candidates, structure_db, plan)
        candidates = candidates.Extract(search_indices)
    indices = (
        candidates.ApplyCCD(gap.before, gap.after, max_iterations=500, rmsd_cutoff=0.1)
        if candidates
        else ()
    )
    rows = []
    if candidates:
        ranking = backbone_scores(model, candidates, left)
        for index in sorted(range(len(candidates)), key=lambda i: (ranking[i], i))[
            :limit
        ]:
            rows.append(
                {
                    "candidate_id": int(search_indices[indices[index]]),
                    "fragment_info": fragment_identity(candidates, index, structure_db),
                    "backbone_score": float(ranking[index]),
                    **candidate_coordinates(model, candidates[index], left, right),
                }
            )
    return {
        "schema": schema,
        "plan_sha256": plan_hash,
        "provider": "ProMod3",
        "receipt": "executed_fragment_shortlist",
        "method": "FillFromDatabase + ApplyCCD + ReconstructSidechains",
        "packages": [package(name) for name in ("promod3", "openstructure", "python")],
        "options": {
            "extended_search": True,
            "ccd_max_iterations": 500,
            "ccd_rmsd_cutoff_angstrom": 0.1,
            "ccd_seed": None,
            "backbone_scoring_weights": {"cbeta": 1, "clash": 1},
            "candidate_limit": limit,
        },
        "database_sha256": databases,
        "found": found,
        "eligible": len(search_indices),
        "closed": len(candidates),
        "donor_screen": donor_screen,
        "elapsed_seconds": perf_counter() - started,
        "candidates": rows,
    }


def main(filter_donors=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--limit", type=int, default=12)
    args = parser.parse_args()
    if args.limit <= 0:
        parser.error("--limit must be positive")
    try:
        result = run(args.directory, args.limit, filter_donors)
    except ModuleNotFoundError as error:
        if error.name not in {"promod3", "ost"}:
            raise
        result = {"status": "missing_library", "library": error.name}
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
