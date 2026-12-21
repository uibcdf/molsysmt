"""Evaluate a compiled GROMACS model on engine-ordered geometries."""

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
from molsysmt.native.trr_file_handler import write_structures

from ._mdp import read_settings


def _digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _series(path, width, count):
    values = np.loadtxt(path, ndmin=2, comments=("#", "@"))
    if values.shape != (count, width + 1) or not np.isfinite(values).all():
        raise ValueError(
            f"Expected {count} finite rows of {width} values in {path.name}."
        )
    return values[:, 0], values[:, 1:]


def _verify_snapshot(path):
    with path.open("rb") as stream:
        n_structures = sum(
            line.strip() in (b"POSITION", b"POSITIONRED") for line in stream
        )
    if n_structures != 1:
        raise ValueError("The GROMACS replay requires exactly one G96 structure.")


def _trr_data(path, n_atoms, count, *, include_forces):
    from molsysmt.native.trr_file_handler import TrrFileHandler

    with TrrFileHandler(path) as reader:
        if len(reader) != count or reader.n_atoms != n_atoms:
            raise ValueError(
                f"Expected {count} TRR structures on the declared particle axis."
            )
        return reader.read(include_forces=include_forces)


def _write_batch(series, path, effective, stride):
    from molsysmt import pyunitwizard as puw

    # These compiled terms can depend on time, history or external work.
    fields_with_amplitude = [
        effective.get(f"electric-field-{axis}", "0").split()[0] for axis in "xyz"
    ]
    if (
        effective.get("disre", "no").lower() != "no"
        or float(effective.get("orire-fc", "0")) != 0
        or any(float(amplitude) != 0 for amplitude in fields_with_amplitude)
    ):
        raise ValueError(
            "A GROMACS trajectory rerun requires a TPR without distance restraints, "
            "orientation restraints or external electric fields."
        )
    count = series.n_structures
    # GROMACS emits forces at its compiled force-output interval. These
    # synthetic identifiers allow the reader to match output records.
    if (count - 1) * stride > np.iinfo(np.int32).max:
        raise ValueError("The requested rerun exceeds the TRR step range.")
    periodic = effective.get("pbc", "").lower() != "no"
    if periodic and series.box is None:
        raise ValueError(
            "Periodic GROMACS evaluation requires a box for each structure."
        )
    ordinal = np.arange(count, dtype=np.int64)
    series.structure_id = ordinal * stride
    series.time = puw.quantity(ordinal.astype(np.float64), "ps")
    write_structures(series, path)


def evaluate_tpr(
    executable,
    tpr,
    snapshot,
    source_to_particle,
    *,
    timeout_seconds,
    include_forces=True,
    series=None,
):
    """Read potential energy and mapped Cartesian forces from one CPU process.

    The prepared TPR owns the Hamiltonian. The G96 or TRR snapshot is already in
    TPR particle order. The caller supplies a complete source-to-particle
    permutation for the returned data. It declares correspondence and does
    not infer atom identity. A series replaces the snapshot and receives unique
    observation steps and times. Units are nm, ps, kJ/mol and kJ/(mol nm).
    """
    executable = Path(executable).resolve(strict=True)
    tpr = Path(tpr).resolve(strict=True)
    if series is None:
        snapshot = Path(snapshot).resolve(strict=True)
    suffix = snapshot.suffix.lower() if series is None else ".trr"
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
    timings = {}

    def run(*parts, selection=None):
        command = [str(executable), *parts]
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(command, timeout_seconds)
        commands.append(list(parts))
        start = monotonic()
        output = subprocess.run(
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
        timings[parts[0].removeprefix("--")] = monotonic() - start
        return output

    with TemporaryDirectory(prefix="molsysmt-gromacs-rerun-") as temp:
        work = Path(temp)
        copied_tpr = work / "model.tpr"
        copied_snapshot = work / f"snapshot{suffix}"
        if series is None:
            start = monotonic()
            copyfile(snapshot, copied_snapshot)
            if suffix == ".g96":
                _verify_snapshot(copied_snapshot)
            timings["input_transport"] = monotonic() - start
        start = monotonic()
        copyfile(tpr, copied_tpr)
        digests = {"tpr_sha256": _digest(copied_tpr)}
        timings["tpr_transport"] = monotonic() - start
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
            stride = int(effective.get("nstfout", "0"))
            if include_forces and stride <= 0:
                raise ValueError(
                    "Compile the TPR with nstfout greater than zero to read forces."
                )
            digests["compiled_settings_sha256"] = _digest(effective_mdp)
        count = 1
        start = monotonic()
        if series is not None:
            count = series.n_structures
            stride = max(1, stride)
            _write_batch(series, copied_snapshot, effective, stride)
        if suffix == ".trr":
            supplied = _trr_data(
                copied_snapshot, index.size, count, include_forces=False
            )
            if (
                supplied["coordinates"] is None
                or not np.isfinite(supplied["coordinates"]).all()
            ):
                raise ValueError("The replay TRR requires finite coordinates.")
        digests["snapshot_sha256"] = _digest(copied_snapshot)
        timings["input_transport"] = (
            timings.get("input_transport", 0.0) + monotonic() - start
        )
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
        start = monotonic()
        energy_time, potential = _series(work / "potential.xvg", 1, count)
        if suffix == ".g96":
            coordinate_time, positions = _series(
                work / "coordinates.xvg", 3 * index.size, count
            )
            force_time, forces = _series(work / "forces.xvg", 3 * index.size, count)
            if not np.array_equal(coordinate_time, force_time) or not np.array_equal(
                force_time, energy_time
            ):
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
            if not np.array_equal(supplied["time"], energy_time):
                raise ValueError(
                    "GROMACS evaluated a different time from the supplied TRR."
                )
            if include_forces:
                force_path = work / "run.trr"
                if not force_path.exists() or not force_path.stat().st_size:
                    raise ValueError(
                        "GROMACS wrote no TRR forces. Compile the TPR with nstfout greater than zero."
                    )
                measured = _trr_data(force_path, index.size, count, include_forces=True)
                forces = measured["forces"]
                if forces is None:
                    raise ValueError(
                        "GROMACS wrote no forces for this observation. Compile with nstfout greater than zero."
                    )
                if (
                    not np.isfinite(forces).all()
                    or not np.array_equal(measured["time"], energy_time)
                    or (
                        series is not None
                        and not np.array_equal(measured["steps"], supplied["steps"])
                    )
                ):
                    raise ValueError(
                        "GROMACS returned invalid forces or different observation identifiers."
                    )
                if series is not None and effective.get("pbc", "").lower() != "no":
                    dtype = (
                        np.float64 if fields["Precision"] == "double" else np.float32
                    )
                    if not np.array_equal(
                        measured["box"], supplied["box"].astype(dtype)
                    ):
                        raise ValueError("GROMACS returned different periodic boxes.")
                force_output = "native_trr"
        timings["output_transport"] = monotonic() - start

    coordinates = positions.reshape(count, index.size, 3)[:, index, :]
    if forces is not None:
        forces = forces.reshape(count, index.size, 3)[:, index, :]
    report = {
        "method": "gromacs_mdrun_rerun",
        "version": fields["GROMACS version"],
        "precision": fields["Precision"],
        "mpi_library": fields["MPI library"],
        "provider_executable_sha256": provider_digest,
        "cpu_threads": 1,
        "n_atoms": int(index.size),
        "n_structures": count,
        "source_atom_map_sha256": map_digest,
        "source_coordinates_nm_sha256": coordinates_nm_sha256(coordinates),
        "source_forces_kj_mol_nm_sha256": None
        if forces is None
        else float64_sha256(forces),
        "energy_output": "gmx energy Potential",
        "force_output": force_output,
        **digests,
    }
    if suffix == ".trr":
        report["coordinate_source"] = geometry
    energies = potential[:, 0]
    if series is None:
        report["structure_time_ps"] = float(energy_time[0])
        report["potential_energy_kj_mol"] = float(energies[0])
    else:
        report["potential_energy_kj_mol_sha256"] = float64_sha256(energies)
        if supplied["box"] is not None:
            report["source_boxes_nm_sha256"] = float64_sha256(supplied["box"])
        report["observation_step_stride"] = stride
        report["periodic_boundaries"] = effective.get("pbc")
    record_execution("gromacs_rerun", **report)
    return {
        "potential_energy_kj_mol": float(energies[0]) if series is None else energies,
        "structure_time_ps": float(energy_time[0]) if series is None else energy_time,
        "coordinates_nm": coordinates,
        "forces_kj_mol_nm": forces,
        "source_to_particle": index,
        "particle_to_source": inverse,
        "report": {**report, "commands": commands, "timings_s": timings},
    }
