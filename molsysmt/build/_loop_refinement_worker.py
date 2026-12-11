"""Minimize one graft in a local OpenMM subprocess."""

import json
import sys
from hashlib import sha256
from pathlib import Path


def refine(directory):
    import numpy as np

    from molsysmt import h5msm
    from molsysmt import pyunitwizard as puw
    from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
    from molsysmt.build._loop_refinement import (
        STEREOCHEMISTRY_MODE,
        graft_sha256,
        prepare,
        relax,
    )

    payload = (directory / "request.json").read_bytes()
    request = json.loads(payload)
    graft_path = directory / "graft.h5msm"
    if graft_sha256(graft_path) != request["graft_sha256"]:
        return {
            "status": "provider_error",
            "message": "The staged graft does not match the request.",
        }
    assembled = h5msm.read(graft_path)
    generated = np.asarray(request["generated_atom_indices"], dtype=np.int64)
    report = {
        "generated_atom_indices": generated,
        "geometry": {
            "atom_quartets": np.asarray(request["atom_quartets"], dtype=np.int64),
            "omega": np.asarray(request["omega"], dtype=float),
        },
    }
    try:
        prepared = prepare(assembled, generated, complete_fixed_termini=True)
        refined, minimization, resources, _, _ = relax(
            assembled, report, prepared, STEREOCHEMISTRY_MODE, 350
        )
    except (ArgumentError, StructuralInconsistencyError, ValueError) as error:
        return {"status": "not_prepared", "message": str(error)}

    coordinates = puw.get_value(refined.structures.coordinates, to_unit="nm")
    force_unit = "kJ/(mol*nm)"
    return {
        "status": "refined",
        "request_sha256": sha256(payload).hexdigest(),
        "coordinates_nm": coordinates[0, generated].tolist(),
        "software": {"openmm": minimization["engine_version"]},
        "forcefield_resources": resources,
        "iterations": minimization["iterations"],
        "minimizer_stop_reason": minimization["stop_reason"],
        "minimizer_converged": minimization["converged"],
        "minimizer_force_rms": float(
            puw.get_value(minimization["force_rms"], to_unit=force_unit)
        ),
        "minimizer_force_tolerance": float(
            puw.get_value(minimization["force_tolerance"], to_unit=force_unit)
        ),
        "minimizer_force_unit": force_unit,
    }


if __name__ == "__main__":
    # Import the parent checkout or installation even in an editable workspace.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    path = Path(sys.argv[1])
    result = refine(path)
    (path / "result.json").write_text(
        json.dumps(result, allow_nan=False), encoding="utf-8"
    )
