"""Generate four matching files from a short GROMACS run of solvated 187L."""

import argparse
import json
import os
import re
import subprocess
from hashlib import file_digest
from pathlib import Path

import numpy as np

from devtools.scripts.replay_gromacs_pme_cpu_20261220 import _mdp
from devtools.scripts.replay_gromacs_solvated_181l_20261221 import (
    _MANIFEST,
    _input_paths,
    _particle_table,
)
from devtools.scripts.replay_gromacs_trajectory_187l_20261221 import _SYSTEM

STEM = "187l"
_NSTEPS = 20
_STRIDE = 10
_RELAX_STEPS = 350


def _sha256(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _settings(path, **changes):
    settings = dict(
        (name.strip(), value.strip())
        for name, value in (line.split("=", 1) for line in _mdp(80).splitlines())
    )
    settings.update({"DispCorr": "EnerPres", "continuation": "yes", "ld-seed": 732})
    settings.update({name.replace("_", "-"): value for name, value in changes.items()})
    path.write_text("".join(f"{name} = {value}\n" for name, value in settings.items()))
    return path


def _run(gmx, work, *command, selection=None):
    completed = subprocess.run(
        [gmx, *command],
        cwd=work,
        env=dict(os.environ, OMP_NUM_THREADS="1", LC_ALL="C", GMX_MAXBACKUP="-1"),
        input=selection,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=120,
    )
    tag = command[command.index("-deffnm") + 1] if "-deffnm" in command else command[-1]
    log = work / f"{command[0]}-{tag}.txt"
    log.write_text(completed.stdout)
    if completed.returncode:
        raise RuntimeError(f"GROMACS failed. See {log}.\n{completed.stdout[-4000:]}")


def _mdrun(gmx, work, tpr, prefix, final):
    _run(
        gmx,
        work,
        "mdrun",
        "-s",
        tpr,
        "-deffnm",
        prefix,
        "-c",
        final,
        "-ntmpi",
        "1",
        "-ntomp",
        "1",
        "-nb",
        "cpu",
        "-pme",
        "cpu",
        "-bonded",
        "cpu",
        "-update",
        "cpu",
        "-notunepme",
    )


def _relaxed_positions(path, atom_names, box):
    """Read the one orthorhombic final G96 record emitted by this recipe."""
    lines = path.read_text().splitlines()
    start = lines.index("POSITION") + 1
    rows = [line.split() for line in lines[start : lines.index("END", start)]]
    assert all(len(row) == 7 for row in rows)
    np.testing.assert_array_equal([row[2] for row in rows], atom_names)
    np.testing.assert_array_equal(
        [int(row[3]) for row in rows], np.arange(1, len(rows) + 1)
    )
    diagonal = np.fromstring(lines[lines.index("BOX") + 1], sep=" ")
    np.testing.assert_allclose(np.diag(diagonal), box, atol=5.1e-10, rtol=0)
    positions = np.array([row[4:] for row in rows], dtype=np.float64)
    assert np.isfinite(positions).all()
    return positions


def main():
    import molsysmt as msm
    from molsysmt.native.trr_file_handler import TrrFileHandler
    from molsysmt.third_party.gromacs._write_topology import write_topology

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bindingmt-data", required=True, type=Path)
    parser.add_argument("--gmx", required=True, type=Path)
    parser.add_argument("--workdir", required=True, type=Path)
    options = parser.parse_args()
    gmx = options.gmx.absolute()
    work = options.workdir
    work.mkdir()
    assets = work / "demo"
    assets.mkdir()
    puw = msm.pyunitwizard
    carrier_file, preparation, prmtop = _input_paths(options.bindingmt_data, "187L")
    carrier = msm.h5msm.read(carrier_file)
    maps = json.loads(preparation.read_text())["atom_maps"]
    amber = msm.third_party.openmm.amber
    dry = amber.import_amber_model(
        carrier, prmtop, maps["complex"], structure_indices=[0]
    )
    wet = amber.build_solvated_amber_model(carrier, dry, random_seed=732, n_anions=9)
    source = wet["molecular_system"]
    table = _particle_table(wet["system"], prmtop, expected_system_sha256=_SYSTEM)
    assert source.topology.n_atoms == 38280
    provider = msm.third_party.gromacs

    relax = _settings(
        work / "relax.mdp",
        integrator="steep",
        nsteps=_RELAX_STEPS,
        emstep=0.005,
        emtol=1000,
        nstxout=0,
        nstfout=0,
        nstenergy=25,
        nstcalcenergy=1,
    )
    relaxed = provider.prepare_tpr(
        source, work / "relax.tpr", relax, table, executable=gmx
    )
    _mdrun(gmx, work, "relax.tpr", "relax", "relaxed.g96")
    atom_map = relaxed["atom_map"]
    positions = _relaxed_positions(
        work / "relaxed.g96",
        source.topology.atoms.atom_name.to_numpy()[
            atom_map["output_to_source_atom_indices"]
        ],
        puw.get_value(source.structures.box, to_unit="nm")[0],
    )
    source.structures.coordinates = puw.quantity(
        positions[None, atom_map["source_to_output_atom_indices"]], "nm"
    )

    recipe = _settings(
        work / "trajectory.mdp",
        nsteps=_NSTEPS,
        nstxout=_STRIDE,
        nstfout=_STRIDE,
        nstxout_compressed=_STRIDE,
        compressed_x_precision=1000,
        nstenergy=_STRIDE,
        comm_mode="Linear",
        nstcomm=_STRIDE,
        lincs_iter=2,
    )
    target = assets / f"{STEM}.tpr"
    prepared = provider.prepare_tpr(source, target, recipe, table, executable=gmx)
    topology = assets / f"{STEM}.top"
    exported = write_topology(source, topology, table)
    assert (
        exported["topology_sha256"]
        == prepared["report"]["topology_export"]["topology_sha256"]
    )
    assert (
        exported["atom_map_sha256"]
        == relaxed["report"]["topology_export"]["atom_map_sha256"]
    )
    # Archive the same TOP records with a single final line break.
    topology.write_bytes(topology.read_bytes().rstrip(b"\n") + b"\n")
    _mdrun(gmx, work, str(target.absolute()), "trajectory", "final.g96")
    log = (work / "trajectory.log").read_text()
    assert "LINCS WARNING" not in log and "SETTLE WARNING" not in log
    assert "Using 1 MPI thread" in log and "Using 1 OpenMP thread" in log
    with TrrFileHandler(work / "trajectory.trr") as reader:
        native = reader.read()
    assert (
        np.isfinite(native["coordinates"]).all() and np.isfinite(native["forces"]).all()
    )
    assert native["steps"].tolist() == [0, 10, 20]
    assert native["precision_bytes"].tolist() == [8, 8, 8]
    assert np.max(np.abs(native["coordinates"][2] - native["coordinates"][0])) > 0

    # Keep the distributed TRR small while retaining the double-precision
    # positions, steps, times and boxes. Benchmark the original files in work.
    with TrrFileHandler(work / "trajectory.trr") as reader:
        retained = reader.read_structures()
    trr = assets / f"{STEM}.trr"
    msm.convert(retained, to_form=trr)
    xtc = assets / f"{STEM}.xtc"
    (work / "trajectory.xtc").replace(xtc)
    xtc_values = msm.convert(xtc, to_form="molsysmt.Structures")
    xtc_error = float(
        np.max(
            np.abs(
                puw.get_value(xtc_values.coordinates, to_unit="nm")
                - native["coordinates"]
            )
        )
    )
    assert xtc_error < 0.00051
    report = {
        "schema": "molsysmt.gromacs_187l_demo@1",
        "source": "PDB 187L, full L99A lysozyme and p-xylene prepared by BindingMT",
        "input_manifest_sha256": _MANIFEST,
        "openmm_system_sha256": _SYSTEM,
        "gromacs": prepared["report"]["provider"],
        "preparation_map_sha256": exported["atom_map_sha256"],
        "n_atoms": source.topology.n_atoms,
        "steps": native["steps"].tolist(),
        "time_ps": native["time"].tolist(),
        "xtc_max_coordinate_error_nm": xtc_error,
        "relaxed_g96_sha256": _sha256(work / "relaxed.g96"),
        "relax_max_force_kj_mol_nm": float(
            re.search(
                r"Maximum force\s+=\s+([\d.eE+-]+)", (work / "relax.log").read_text()
            )[1]
        ),
        "relax_mdp": relax.read_text(),
        "trajectory_mdp": recipe.read_text(),
        "files": {
            path.name: {"bytes": path.stat().st_size, "sha256": _sha256(path)}
            for path in sorted(assets.iterdir())
        },
    }
    (work / "receiving.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    main()
