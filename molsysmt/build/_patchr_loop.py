"""Transfer a ranked PATCHR shortlist into the observed molecular system."""

import sys
from hashlib import sha256
from pathlib import Path
from time import monotonic

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    ArgumentError,
    LibraryNotFoundError,
    StructuralInconsistencyError,
)

from ._loop_provider import run
from ._loop_template import stage_chain

_CALLER = "molsysmt.build.model_missing_loop"


def stage(directory, source, chain, position, names):
    plan = stage_chain(directory, source, chain, position, names, provider="PATCHR")
    observed_groups = plan["export_group_to_source_group_indices"]
    return {
        "schema": "molsysmt.patchr_loop_input@1",
        **plan,
        "template_group_names": source.topology.groups.group_name.iloc[
            observed_groups
        ].tolist(),
    }


def _transfer(directory, source, gaps, detection, row, seed):
    from molsysmt.basic import convert

    from .get_missing_residue_coordinates_from_template import (
        get_missing_residue_coordinates_from_template,
    )

    entry = {key: value for key, value in row.items() if key != "plddt"}
    entry["seed"] = seed
    if row["status"] != "modelled":
        return entry
    pdb = directory / f"candidate-{row['rank']}.pdb"
    try:
        if sha256(pdb.read_bytes()).hexdigest() != row["pdb_sha256"]:
            raise ValueError("The predicted PDB does not match the provider result.")
        donor = convert(pdb, to_form="molsysmt.MolSys", get_missing_bonds=False)
        transfer = get_missing_residue_coordinates_from_template(
            source,
            gaps,
            donor,
            detection_report=detection,
            template_source={
                "provider": "PATCHR",
                "backend": "Boltz-2",
                "rank": row["rank"],
                "modelcif_sha256": row["modelcif_sha256"],
                "pdb_sha256": row["pdb_sha256"],
            },
            template_confidence={"plddt": row["plddt"]},
        )
    except (
        OSError,
        ValueError,
        KeyError,
        ArgumentError,
        StructuralInconsistencyError,
    ) as error:
        return {**entry, "status": "invalid_provider_candidate", "message": str(error)}

    report = transfer["report"]
    return {
        **entry,
        "software": report["software"],
        "template_transfer": {
            "status": report["status"],
            "fit_rmsd": report["fit_rmsd"],
            "fit_group_pairs": report["fit_group_pairs"],
            "template_group_indices": report["template"]["group_indices"],
            "confidence": report["template"]["confidence"],
        },
        "residues": [
            {
                name: puw.get_value(point, to_unit="nm").tolist()
                for name, point in group.items()
            }
            for group in transfer["residue_coordinates"][next(iter(gaps))]
        ],
        "coordinate_unit": "nm",
    }


def attempts(directory, limit, deadline, progress, *, source, gaps, detection, seed):
    remaining = deadline - monotonic()
    if remaining <= 0:
        progress["stop_reason"] = "time_budget"
        return
    worker = Path(__file__).with_name("_patchr_loop_worker.py")
    request_sha256 = sha256((directory / "plan.json").read_bytes()).hexdigest()
    result = run(
        [
            sys.executable,
            "-I",
            str(worker),
            str(directory),
            str(directory / "result.json"),
            "--limit",
            str(limit),
            "--seed",
            str(seed),
        ],
        directory,
        remaining,
    )
    if result["status"] == "missing_library":
        raise LibraryNotFoundError(
            "patchr",
            caller=_CALLER,
            message=(
                "Install PATCHR studio-v1.2.7 in the CUDA-enabled Conda environment "
                "running MolSysMT, following the instructions in the "
                "MolSysMT loop modeling user guide."
            ),
        )
    rows = result.get("candidates")
    if result["status"] == "modelled" and (
        result.get("schema") != "molsysmt.patchr_loop_candidates@1"
        or result.get("plan_sha256") != request_sha256
        or not isinstance(rows, list)
        or len(rows) > limit
        or not isinstance(result.get("packages"), dict)
        or any(
            not isinstance(row, dict)
            or type(row.get("rank")) is not int
            or not 0 <= row["rank"] < limit
            or row.get("status") not in {"modelled", "invalid_provider_candidate"}
            for row in rows
        )
        or [row["rank"] for row in rows] != sorted({row["rank"] for row in rows})
    ):
        result = {
            "status": "provider_error",
            "message": "The provider result does not match the request.",
        }
    if result["status"] != "modelled":
        progress["stop_reason"] = result["status"]
        yield {**result, "seed": seed}
        return

    del result["candidates"]
    progress["provider_search"] = result
    progress["software"].update(result["packages"])
    if not rows:
        progress["stop_reason"] = "provider_error"
        yield {
            "status": "provider_error",
            "seed": seed,
            "message": "PATCHR did not produce any predicted structures.",
        }
        return
    if len(rows) < limit:
        progress["stop_reason"] = "search_exhausted"
    for row in rows:
        yield _transfer(directory, source, gaps, detection, row, seed)
