"""Transport an explicit environment to PDBFixer and bound its execution."""

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

from ._pdbfixer_loop_worker import atom_identity


def stage(directory, source, coordinates, chain_index, position, names):
    from openmm import app, unit

    from molsysmt.form.openmm_Topology._from_native import export_native

    topology = export_native(
        source.topology,
        chemical_states=source.chemical_states,
        chemical_state_index=0,
    )
    # Use transport-only IDs. PDBFixer needs a numeric group label at the gap.
    for chain in topology.chains():
        chain.id = f"C{chain.index}"
        for group in chain.residues():
            group.id = str(group.index + 1)
    atoms = list(topology.atoms())
    xyz = coordinates[[atom.index for atom in atoms]]
    with (directory / "environment.cif").open("w", encoding="utf-8") as stream:
        app.PDBxFile.writeFile(topology, xyz * unit.nanometer, stream, keepIds=True)
    np.save(directory / "environment.npy", xyz, allow_pickle=False)
    (directory / "plan.json").write_text(
        json.dumps(
            {
                "atoms": [atom_identity(atom) for atom in atoms],
                "chain": chain_index,
                "position": position,
                "names": list(names),
            }
        ),
        encoding="utf-8",
    )


def attempt(directory, seed, timeout):
    env = os.environ.copy()
    for key in (
        "OPENMM_CPU_THREADS",
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        env[key] = "1"
    worker = Path(__file__).with_name("_pdbfixer_loop_worker.py")
    log_path = directory / "provider.log"
    try:
        with log_path.open("wb") as log:
            process = subprocess.run(
                [sys.executable, str(worker), str(directory), str(seed)],
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=timeout,
                env=env,
                check=False,
            )
    except subprocess.TimeoutExpired:
        return {"status": "time_budget"}
    if process.returncode:
        with log_path.open("rb") as log:
            log.seek(max(0, log_path.stat().st_size - 2048))
            last_line = log.read().decode(errors="replace").strip().splitlines()
        return {
            "status": "provider_terminated"
            if process.returncode < 0
            else "provider_error",
            "message": last_line[-1]
            if last_line
            else f"Provider exit {process.returncode}.",
        }
    result = json.loads((directory / "result.json").read_text(encoding="utf-8"))
    return {"status": "modelled", **result}
