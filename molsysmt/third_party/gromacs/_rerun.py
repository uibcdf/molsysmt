"""Evaluate a prepared GROMACS model on one engine-ordered snapshot."""

import os
import re
import subprocess
from hashlib import file_digest
from math import isfinite
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from time import monotonic

import numpy as np

from molsysmt._private.atom_maps import map_sha256
from molsysmt._private.mechanical_identity import coordinates_nm_sha256, float64_sha256
from molsysmt._recorda import record_execution

from ._mdp import read_settings


def _digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _one_structure(path, width):
    values = np.loadtxt(path, ndmin=2, comments=("#", "@"))
    if values.shape != (1, width + 1) or not np.isfinite(values).all():
        raise ValueError(f"Expected one finite row of {width} values in {path.name}.")
    return float(values[0, 0]), values[0, 1:]


def _verify_snapshot(path):
    with path.open("rb") as stream:
        n_structures = sum(
            line.strip() in (b"POSITION", b"POSITIONRED") for line in stream
        )
    if n_structures != 1:
        raise ValueError("The GROMACS replay requires exactly one G96 structure.")


def _trr_data(path, n_atoms, *, include_forces):
    from molsysmt.native.trr_file_handler import TrrFileHandler

    with TrrFileHandler(path) as reader:
        if len(reader) != 1 or reader.n_atoms != n_atoms:
            raise ValueError(
                "The GROMACS replay requires one TRR structure on the declared particle axis."
            )
        return reader.read(include_forces=include_forces)


def evaluate_tpr(
    executable,
    tpr,
    snapshot,
    source_to_particle,
    *,
    timeout_seconds,
    include_forces=True,
):
    """Read potential energy and mapped Cartesian forces from one CPU rerun.

    The prepared TPR owns the Hamiltonian. The G96 or TRR snapshot is already in
    TPR particle order. The caller supplies a complete source-to-particle
    permutation for the returned data. It declares correspondence and does
    not infer atom identity. Units are nm, ps, kJ/mol and kJ/(mol nm).
    """
    executable = Path(executable).resolve(strict=True)
    tpr = Path(tpr).resolve(strict=True)
    snapshot = Path(snapshot).resolve(strict=True)
    suffix = snapshot.suffix.lower()
    if tpr.suffix.lower() != ".tpr" or suffix not in (".g96", ".trr"):
        raise ValueError("Supply a compiled GROMACS TPR and a G96 or TRR snapshot.")
    if not include_forces and suffix != ".trr":
        raise ValueError("An energy-only replay requires a TRR snapshot.")
    if not isfinite(timeout_seconds) or timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be finite and positive.")
    index = np.asarray(source_to_particle)
    if (
        index.ndim != 1
        or index.dtype.kind not in "iu"
        or not index.size
        or not np.array_equal(np.sort(index), np.arange(index.size))
    ):
        raise ValueError("source_to_particle must be a complete integer permutation.")
    index = index.astype(np.int64, copy=True)
    inverse = np.argsort(index)
    map_digest = map_sha256(
        {"n_source_atoms": index.size, "output_to_source_atom_indices": inverse}
    )
    env = dict(
        os.environ,
        OMP_NUM_THREADS="1",
        GMX_MAXBACKUP="-1",
        CUDA_VISIBLE_DEVICES="",
        LC_ALL="C",
    )
    deadline = monotonic() + timeout_seconds
    commands = []

    def run(*parts, selection=None):
        command = [str(executable), *parts]
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(command, timeout_seconds)
        commands.append(list(parts))
        return subprocess.run(
            command,
            cwd=work,
            env=env,
            input=selection or "",
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=remaining,
        ).stdout

    with TemporaryDirectory(prefix="molsysmt-gromacs-rerun-") as temp:
        work = Path(temp)
        copied_tpr = work / "model.tpr"
        copied_snapshot = work / f"snapshot{suffix}"
        copyfile(tpr, copied_tpr)
        copyfile(snapshot, copied_snapshot)
        if suffix == ".g96":
            _verify_snapshot(copied_snapshot)
        else:
            supplied = _trr_data(copied_snapshot, index.size, include_forces=False)
            if (
                supplied["coordinates"] is None
                or not np.isfinite(supplied["coordinates"]).all()
            ):
                raise ValueError("The replay TRR requires finite coordinates.")
        digests = {
            "tpr_sha256": _digest(copied_tpr),
            "snapshot_sha256": _digest(copied_snapshot),
        }
        version = run("--version")
        fields = dict(re.findall(r"^([^:\n]+):\s*([^\n]+)$", version, re.M))
        if fields.get("MPI library") != "thread_mpi" or fields.get("Precision") not in (
            "mixed",
            "double",
        ):
            raise ValueError("The GROMACS CPU replay requires a thread-MPI build.")
        provider_digest = _digest(Path(fields["Executable"]))
        if suffix == ".trr":
            effective_mdp = work / "compiled.mdp"
            run("dump", "-s", "model.tpr", "-om", effective_mdp.name)
            effective = read_settings(effective_mdp.read_text(encoding="utf-8"))
            flags = ("free-energy", "simulated-tempering", "pull", "rotation", "awh")
            if effective.get("free-energy", "").lower() != "no" or any(
                effective.get(name, "no").lower() not in {"false", "no"}
                for name in flags[1:]
            ):
                raise ValueError(
                    "The initial-geometry GROMACS query requires a static nonalchemical TPR without pulling or bias controls."
                )
            if include_forces and int(effective.get("nstfout", "0")) <= 0:
                raise ValueError(
                    "Compile the TPR with nstfout greater than zero to read forces."
                )
            digests["compiled_settings_sha256"] = _digest(effective_mdp)
        run(
            "mdrun",
            "-s",
            "model.tpr",
            "-rerun",
            copied_snapshot.name,
            "-deffnm",
            "run",
            "-ntmpi",
            "1",
            "-ntomp",
            "1",
            "-nb",
            "cpu",
            "-bonded",
            "cpu",
            "-update",
            "cpu",
            "-pme",
            "cpu",
            "-notunepme",
        )
        if suffix == ".g96":
            run(
                "traj",
                "-s",
                "model.tpr",
                "-f",
                "run.trr",
                "-ox",
                "coordinates.xvg",
                "-of",
                "forces.xvg",
                "-fp",
                "-xvg",
                "none",
                "-nopbc",
                selection="0\n",
            )
        precision_options = ("-dp",) if suffix == ".trr" else ()
        run(
            "energy",
            "-f",
            "run.edr",
            "-o",
            "potential.xvg",
            "-xvg",
            "none",
            *precision_options,
            selection="Potential\n0\n",
        )
        log = (work / "run.log").read_text()
        if "Using 1 MPI thread" not in log or "Using 1 OpenMP thread" not in log:
            raise RuntimeError(
                "The GROMACS run did not report the requested CPU thread budget."
            )
        energy_time, potential = _one_structure(work / "potential.xvg", 1)
        if suffix == ".g96":
            coordinate_time, positions = _one_structure(
                work / "coordinates.xvg", 3 * index.size
            )
            force_time, forces = _one_structure(work / "forces.xvg", 3 * index.size)
            if coordinate_time != force_time or force_time != energy_time:
                raise ValueError(
                    "The GROMACS energy, force and coordinate times differ."
                )
            geometry = "gmx traj -fp"
            force_output = geometry
        else:
            positions = supplied["coordinates"]
            forces = None
            force_output = None
            geometry = "submitted_trr"
            if supplied["time"][0] != energy_time:
                raise ValueError(
                    "GROMACS evaluated a different time from the supplied TRR."
                )
            if include_forces:
                force_path = work / "run.trr"
                if not force_path.exists() or not force_path.stat().st_size:
                    raise ValueError(
                        "GROMACS wrote no TRR forces. Compile the TPR with nstfout greater than zero."
                    )
                measured = _trr_data(force_path, index.size, include_forces=True)
                forces = measured["forces"]
                if forces is None:
                    raise ValueError(
                        "GROMACS wrote no forces for this observation. Compile with nstfout greater than zero."
                    )
                if not np.isfinite(forces).all() or measured["time"][0] != energy_time:
                    raise ValueError(
                        "GROMACS returned invalid forces or a different force time."
                    )
                force_output = "native_trr"

    coordinates = positions.reshape(1, index.size, 3)[:, index, :]
    if forces is not None:
        forces = forces.reshape(1, index.size, 3)[:, index, :]
    report = {
        "method": "gromacs_mdrun_rerun",
        "version": fields["GROMACS version"],
        "precision": fields["Precision"],
        "mpi_library": fields["MPI library"],
        "provider_executable_sha256": provider_digest,
        "cpu_threads": 1,
        "n_atoms": int(index.size),
        "n_structures": 1,
        "source_atom_map_sha256": map_digest,
        "source_coordinates_nm_sha256": coordinates_nm_sha256(coordinates),
        "source_forces_kj_mol_nm_sha256": None
        if forces is None
        else float64_sha256(forces),
        "structure_time_ps": energy_time,
        "potential_energy_kj_mol": float(potential[0]),
        "energy_output": "gmx energy Potential",
        "force_output": force_output,
        **digests,
    }
    if suffix == ".trr":
        report["coordinate_source"] = geometry
    record_execution("gromacs_rerun", **report)
    return {
        "potential_energy_kj_mol": float(potential[0]),
        "structure_time_ps": energy_time,
        "coordinates_nm": coordinates,
        "forces_kj_mol_nm": forces,
        "source_to_particle": index,
        "particle_to_source": inverse,
        "report": {**report, "commands": commands},
    }
