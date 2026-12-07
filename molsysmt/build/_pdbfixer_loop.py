"""Transport an explicit environment to PDBFixer and bound its execution."""

import json
import sys
from pathlib import Path
from time import monotonic

import numpy as np

from ._loop_provider import run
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
    worker = Path(__file__).with_name("_pdbfixer_loop_worker.py")
    return run(
        [sys.executable, str(worker), str(directory), str(seed)], directory, timeout
    )


def attempts(directory, start_seed, max_seed, limit, deadline, progress):
    for number in range(limit):
        remaining = deadline - monotonic()
        if remaining <= 0:
            progress["stop_reason"] = "time_budget"
            return
        seed = ((start_seed + number - 1) % max_seed) + 1
        yield {**attempt(directory, seed, remaining), "seed": seed}
