"""Stage a chain and receive a ranked shortlist from the current Python environment."""

import sys
from hashlib import sha256
from pathlib import Path
from time import monotonic

from molsysmt._private.smonitor import LibraryNotFoundError

from ._loop_provider import run
from ._loop_template import stage_chain

_CALLER = "molsysmt.build.model_missing_loop"


def stage(directory, source, chain, position, names):
    return {
        "schema": "molsysmt.promod3_loop_input@1",
        **stage_chain(directory, source, chain, position, names, provider="ProMod3"),
    }


def attempts(directory, limit, deadline, progress):
    remaining = deadline - monotonic()
    if remaining <= 0:
        progress["stop_reason"] = "time_budget"
        return
    worker = Path(__file__).with_name("_promod3_loop_worker.py")
    result = run(
        [
            sys.executable,
            "-I",
            str(worker),
            str(directory),
            str(directory / "result.json"),
            "--limit",
            str(limit),
        ],
        directory,
        remaining,
    )
    if result["status"] == "missing_library":
        raise LibraryNotFoundError(
            result["library"],
            caller=_CALLER,
            message=f"{result['library']} is unavailable to the loop worker. Install ProMod3 and OpenStructure in the Conda environment running MolSysMT.",
        )
    if result["status"] != "modelled":
        progress["stop_reason"] = result["status"]
        yield {**result, "seed": None}
        return
    if (
        result.get("schema") != "molsysmt.promod3_loop_candidates@1"
        or result.get("plan_sha256")
        != sha256((directory / "plan.json").read_bytes()).hexdigest()
    ):
        progress["stop_reason"] = "provider_error"
        yield {
            "status": "provider_error",
            "message": "The provider result does not match the request.",
            "seed": None,
        }
        return
    rows = result.pop("candidates")
    progress["provider_search"] = result
    progress["software"].update(
        {
            item["name"]: item["version"]
            for item in result["packages"]
            if item["name"] != "python"
        }
    )
    if len(rows) < limit:
        progress["stop_reason"] = "search_exhausted"
    for row in rows:
        yield {
            **{
                key: value
                for key, value in row.items()
                if key != "residue_coordinates_angstrom"
            },
            "status": "modelled",
            "seed": None,
            "residues": row["residue_coordinates_angstrom"],
            "coordinate_unit": "angstrom",
        }
