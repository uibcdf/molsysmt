"""Run bounded Remodel sampling in a separate PyRosetta environment."""

import argparse
import json
import os
from hashlib import sha256
from pathlib import Path
from shlex import join
from time import perf_counter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--seed", type=int, default=2145)
    parser.add_argument("--trajectories", type=int, default=1)
    args = parser.parse_args()
    if args.trajectories <= 0:
        parser.error("--trajectories must be positive")

    from pyrosetta import init, pose_from_pdb, version
    from pyrosetta.rosetta.protocols.forge.remodel import RemodelMover
    from pyrosetta.rosetta.protocols.moves import MS_SUCCESS

    case = args.case.resolve()
    plan_bytes = (case / "plan.json").read_bytes()
    plan = json.loads(plan_bytes)
    template = case / "observed.pdb"
    blueprint = case / "remodel.blueprint"
    if (
        plan["schema"] != "molsysmt.loop_benchmark_plan@1"
        or sha256(template.read_bytes()).hexdigest() != plan["template_pdb_sha256"]
    ):
        raise ValueError("The PDB does not match the staged plan.")
    options = [
        "-remodel:blueprint",
        str(blueprint),
        "-remodel:num_trajectory",
        str(args.trajectories),
        "-remodel:quick_and_dirty",
        "-constant_seed",
        "-jran",
        str(args.seed),
    ]
    print(version(), flush=True)
    print(f"plan_sha256={sha256(plan_bytes).hexdigest()}", flush=True)
    print(f"blueprint_sha256={sha256(blueprint.read_bytes()).hexdigest()}", flush=True)
    print(join(options), flush=True)

    # Remodel can also emit numbered PDBs in the process working directory.
    args.directory.mkdir(parents=True, exist_ok=False)
    os.chdir(args.directory)
    started = perf_counter()
    init(options=join(options), silent=False)
    pose = pose_from_pdb(str(template))
    mover = RemodelMover()
    mover.apply(pose)
    status = mover.get_last_move_status()
    print(f"Move status={status}, elapsed_s={perf_counter() - started:.3f}", flush=True)
    if status != MS_SUCCESS:
        raise RuntimeError(f"Remodel did not produce a candidate: {status}")
    if pose.sequence() != plan["model_sequence"]:
        raise RuntimeError("Remodel output differs from the staged sequence.")
    pose.dump_pdb("pose.pdb")


if __name__ == "__main__":
    main()
