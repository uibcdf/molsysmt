"""Compile a native particle model and one structure with GROMACS grompp."""

import os
import subprocess
from hashlib import file_digest, sha256
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from time import monotonic

import numpy as np
import pandas as pd

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.files_and_directories import atomic_new_file
from molsysmt._private.mechanical_identity import coordinates_nm_sha256
from molsysmt._private.smonitor import (
    ArgumentError,
    LibraryNotFoundError,
    StructuralInconsistencyError,
)
from molsysmt._recorda import record_execution, record_selection, recorded_call

from ._executable import resolve_executable
from ._mdp import read_settings
from ._write_topology import write_topology

_CALLER = "molsysmt.third_party.gromacs.prepare_tpr"
_COMMAND = (
    "grompp",
    "-f",
    "input.mdp",
    "-c",
    "input.g96",
    "-p",
    "input.top",
    "-o",
    "prepared.tpr",
    "-po",
    "preprocessed.mdp",
    "-maxwarn",
    "0",
)
_INSPECT = ("dump", "-s", "prepared.tpr", "-om", "compiled.mdp")
_RECORDED_SETTINGS = (
    "integrator",
    "nsteps",
    "dt",
    "pbc",
    "constraints",
    "cutoff-scheme",
    "coulombtype",
    "coulomb-modifier",
    "rcoulomb",
    "vdwtype",
    "vdw-modifier",
    "rvdw",
    "rlist",
    "verlet-buffer-tolerance",
    "dispcorr",
    "gen-vel",
    "fourierspacing",
    "fourier-nx",
    "fourier-ny",
    "fourier-nz",
    "pme-order",
    "ewald-rtol",
    "epsilon-r",
    "epsilon-rf",
    "pcoupl",
    "tcoupl",
)


def _digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _run_grompp(executable, work, timeout):
    environment = dict(os.environ, OMP_NUM_THREADS="1", GMX_MAXBACKUP="-1", LC_ALL="C")
    deadline = monotonic() + timeout

    def run(arguments):
        command = [str(executable), *arguments]
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(command, timeout)
        try:
            return subprocess.run(
                command,
                cwd=work,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
                timeout=remaining,
                check=True,
            ).stdout
        except subprocess.CalledProcessError as error:
            error.add_note(error.stdout[-4000:].strip())
            raise

    fields = {}
    for line in run(("--version",)).splitlines():
        name, separator, value = line.partition(":")
        if separator and name in {"GROMACS version", "Precision", "Executable"}:
            fields[name] = value.strip()
    if (
        not fields.get("GROMACS version")
        or not fields.get("Executable")
        or fields.get("Precision") not in {"mixed", "double"}
    ):
        raise ValueError("The executable did not report a supported GROMACS build.")
    provider = {
        "version": fields["GROMACS version"],
        "precision": fields["Precision"],
        "executable_sha256": _digest(Path(fields["Executable"])),
    }
    diagnostics = run(_COMMAND)
    run(_INSPECT)
    return provider, diagnostics


def _snapshot(molecular_system, structure_index):
    from molsysmt.native import MolSys

    if not isinstance(molecular_system, MolSys) or molecular_system.structures is None:
        raise ArgumentError(
            "molecular_system",
            caller=_CALLER,
            message="Supply a native MolSys with structures.",
        )
    structures = molecular_system.structures
    if (
        isinstance(structure_index, (bool, np.bool_))
        or not 0 <= structure_index < structures.n_structures
    ):
        raise ArgumentError("structure_index", value=structure_index, caller=_CALLER)
    xyz, velocities, box = (
        None
        if series is None
        else np.asarray(
            puw.get_value(series[structure_index], to_unit=unit), dtype=np.float64
        )
        for series, unit in (
            (structures.coordinates, "nm"),
            (structures.velocities, "nm/ps"),
            (structures.box, "nm"),
        )
    )
    if xyz is None or any(
        not np.isfinite(values).all()
        for values in (xyz, velocities, box)
        if values is not None
    ):
        raise ArgumentError(
            "molecular_system",
            caller=_CALLER,
            message="Supply finite coordinates and any available velocities and box.",
        )
    if box is not None and (np.any(np.triu(box, 1)) or np.any(box.diagonal() <= 0)):
        raise ArgumentError(
            "molecular_system",
            caller=_CALLER,
            message="Supply a lower-triangular GROMACS box with positive diagonal lengths.",
        )
    return xyz, velocities, box


def _labels(layout):
    groups = layout["snapshot_group_numbers"]
    group_names = layout["group_names"]
    atom_names = layout["atom_names"]
    if (
        len(groups) > 9999999
        or groups.max() > 99999
        or any(len(name) > 5 for names in (group_names, atom_names) for name in names)
    ):
        raise ArgumentError(
            "molecular_system",
            caller=_CALLER,
            message="The atom or group labels exceed G96 field widths.",
        )
    return groups, group_names, atom_names


def _write_snapshot(path, labels, xyz, velocities, box):
    def vector(values):
        fields = [f"{value:.9f}" for value in values]
        if any(len(field) > 14 for field in fields):
            raise ArgumentError(
                "molecular_system",
                caller=_CALLER,
                message="A snapshot value exceeds G96 field width.",
            )
        return "".join(f"{field:>15}" for field in fields)

    with path.open("w", encoding="ascii", newline="\n") as stream:
        stream.write("TITLE\nMolSysMT prepared structure\nEND\n")
        for field, values in (("POSITION", xyz), ("VELOCITY", velocities)):
            if values is None:
                continue
            stream.write(f"{field}\n")
            for i, (group, group_name, atom_name, row) in enumerate(
                zip(*labels, values, strict=True), 1
            ):
                stream.write(
                    f"{group:5d} {group_name:<5s} {atom_name:<5s}{i:7d}{vector(row)}\n"
                )
            stream.write("END\n")
        if box is not None:
            components = (
                *box.diagonal(),
                box[0, 1],
                box[0, 2],
                box[1, 0],
                box[1, 2],
                box[2, 0],
                box[2, 1],
            )
            stream.write(f"BOX\n{vector(components)}\nEND\n")


def _verify_tpr(path, layout, xyz, velocities, box):
    from molsysmt.native.tpr_file_handler import TprFileHandler

    data = TprFileHandler(path).read_structure()
    header, inventory = data["header"], data["inventory"]
    if (
        not header["has_input_record"]
        or inventory is None
        or header["n_atoms"] != len(xyz)
    ):
        raise StructuralInconsistencyError(
            reason="The TPR lacks its run input or expected particle inventory.",
            caller=_CALLER,
        )
    symbols = np.asarray(inventory["symbols"], dtype=object)
    atoms_to_group = inventory["atom_groups"]
    if not (
        np.array_equal(symbols[inventory["atom_names"]], layout["atom_names"])
        and np.array_equal(
            symbols[inventory["group_names"]][atoms_to_group], layout["group_names"]
        )
        and np.array_equal(
            np.asarray(inventory["group_ids"], dtype=str)[atoms_to_group],
            layout["group_numbers"].astype(str),
        )
        and np.array_equal(
            inventory["group_molecules"][atoms_to_group],
            layout["particle_molecule_indices"],
        )
    ):
        raise StructuralInconsistencyError(
            reason="The compiled TPR particle labels disagree with the declared atom map.",
            caller=_CALLER,
        )

    precision = np.float32 if header["precision_bytes"] == 4 else np.float64

    def compare(field, actual, expected):
        if actual is not None:
            actual = np.asarray(actual)
        error = None
        if (
            actual is not None
            and expected is not None
            and actual.shape == expected.shape
        ):
            difference = np.abs(actual - expected)
            limit = 5.05e-10 + 2 * np.finfo(precision).eps * np.abs(expected)
            if np.all(difference <= limit):
                error = float(difference.max())
        if error is None and (actual is not None or expected is not None):
            raise StructuralInconsistencyError(
                reason=f"GROMACS changed the supplied {field} beyond G96 and TPR precision.",
                caller=_CALLER,
            )
        return error

    actual_box = header["box_nm"]
    actual_velocities = data["velocities"]
    expected_velocities = (
        np.zeros_like(xyz)
        if velocities is None and actual_velocities is not None
        else velocities
    )
    if box is None and actual_box is not None and not np.any(actual_box):
        actual_box = None
    return {
        "tpr_version": header["version"],
        "tpr_generation": header["generation"],
        "tpr_precision_bytes": header["precision_bytes"],
        "n_particles": header["n_atoms"],
        "initial_velocity_source": "structure"
        if velocities is not None
        else "zero"
        if actual_velocities is not None
        else "absent",
        "max_coordinate_difference_nm": compare(
            "coordinates", data["coordinates"], xyz
        ),
        "max_velocity_difference_nm_ps": compare(
            "velocities", actual_velocities, expected_velocities
        ),
        "max_box_difference_nm": compare("box", actual_box, box),
    }


def _rejection(error):
    if isinstance(error, subprocess.CalledProcessError):
        return {
            "reason": "provider_exit",
            "command": error.cmd[1],
            "returncode": error.returncode,
        }
    if isinstance(error, subprocess.TimeoutExpired):
        return {"reason": "time_budget", "command": error.cmd[1]}
    if isinstance(error, ArgumentError):
        return {"reason": "invalid_input", "argument": error.extra.get("argument")}
    if isinstance(error, StructuralInconsistencyError):
        return error.extra.get("gromacs_export", {"reason": "inconsistent_model"})
    if isinstance(error, LibraryNotFoundError):
        return {"reason": "missing_executable"}
    if isinstance(error, FileNotFoundError):
        return {"reason": "missing_file"}


@recorded_call(_CALLER, "molecular_mechanics", rejection=_rejection)
@arg_digest(native_chemical_state=True, parameter_set_choice=True)
def prepare_tpr(
    molecular_system,
    output_filename,
    mdp_filename,
    particle_parameters=None,
    *,
    structure_index=0,
    chemical_state=None,
    parameter_set_index=None,
    executable="gmx",
    timeout_seconds=60.0,
    return_recorda=False,
    skip_digestion=False,
):
    """Preparing a runnable GROMACS TPR from one explicit native particle model.

    Parameters
    ----------
    molecular_system : molsysmt.MolSys
        Native system with molecule memberships, chemical states and coordinates.
    output_filename : str or pathlib.Path
        Destination ending in .tpr. It must not already exist.
    mdp_filename : str or pathlib.Path
        User-supplied GROMACS run settings. Periodic settings require a box.
        The selected structure supplies velocities when present.
    particle_parameters : dict or None, default=None
        Complete native particle table. Supply exactly one of this table and
        parameter_set_index.
    structure_index : int, default=0
        Zero-based position of the structure to compile.
    chemical_state : int, str or None, default=None
        Table state index, 'reference' or 'structure'. None selects the
        reference state for a table or the bound state for a saved set.
    parameter_set_index : int or None, default=None
        Zero-based position of a bound native mechanical parameter set.
    executable : str or pathlib.Path, default='gmx'
        GROMACS executable name on PATH or an explicit executable file.
    timeout_seconds : float, default=60.0
        Wall-clock budget for GROMACS version, compilation and inspection,
        in seconds.
    return_recorda : bool, default=False
        Return the result together with its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated arguments.

    Returns
    -------
    dict or tuple
        Result with tpr_filename, a bidirectional atom_map, occurrence_map, grompp_mdp,
        effective_mdp and report. The MDP texts come from grompp and the
        compiled TPR, respectively. The report includes input and output
        hashes, source axes, exporter and provider identity, effective
        settings and readback checks. With return_recorda, the second item
        is the operation view.

    Notes
    -----
    This experimental route compiles a self-contained TOP through grompp
    with zero allowed warnings. It uses the native TPR reader to verify the
    mapped labels, coordinates, velocities and box before publishing.
    The native profile requires Lorentz-Berthelot mixing, explicit exceptions,
    nonperiodic bonded terms and no virtual sites. Explicit distance constraints
    are supported. Eligible rigid waters use SETTLE. The MDP
    still governs the compiled run settings. Random velocity generation is
    outside this profile. G96 accepts names up to five characters and
    lower-triangular box vectors in nm. The TPR reader must support the
    version produced by the executable. The effective MDP is for inspection.
    Recompile using the original MDP.

    Examples
    --------
    >>> from molsysmt.third_party.gromacs import prepare_tpr
    >>> prepare_tpr(None, "model.pdb", "run.mdp")  # doctest: +IGNORE_EXCEPTION_DETAIL
    Traceback (most recent call last):
    ...
    molsysmt._private.smonitor.exceptions.ArgumentError: ...
    """
    target = Path(output_filename) if output_filename is not None else None
    if target is None or target.suffix.lower() != ".tpr":
        raise ArgumentError(
            "output_filename",
            caller=_CALLER,
            message="Supply a destination ending in .tpr.",
        )
    target = target.absolute()
    xyz, velocities, box = _snapshot(molecular_system, structure_index)
    settings_bytes = mdp_filename.read_bytes()
    settings = read_settings(settings_bytes.decode("utf-8"))
    if settings.get("gen-vel", "no").lower() != "no":
        raise ArgumentError(
            "mdp_filename",
            caller=_CALLER,
            message="Use gen-vel = no to preserve the supplied structure velocities.",
        )
    if box is None and settings.get("pbc", "xyz").lower() != "no":
        raise ArgumentError(
            "molecular_system",
            caller=_CALLER,
            message="Periodic GROMACS settings require a box on the selected structure.",
        )
    if chemical_state == "structure" and parameter_set_index is None:
        chemical_state = molecular_system._resolve_structure_chemical_state_index(
            [structure_index]
        )
    launcher = resolve_executable(executable)

    with atomic_new_file(target, suffix=".tpr") as staged:
        with TemporaryDirectory(prefix=".molsysmt-grompp-", dir=target.parent) as temp:
            work = Path(temp)
            topology = write_topology(
                molecular_system,
                work / "input.top",
                particle_parameters,
                chemical_state=chemical_state,
                parameter_set_index=parameter_set_index,
                include_layout=True,
            )
            atom_map = topology.pop("atom_map")
            layout = topology.pop("layout")
            occurrence_map = {}
            for element, size in (
                ("group", molecular_system.topology.n_groups),
                ("molecule", molecular_system.topology.n_molecules),
            ):
                output_to_source = layout[f"output_to_source_{element}_indices"]
                source_to_output = np.full(size, -1, dtype=np.int64)
                source_to_output[output_to_source] = np.arange(len(output_to_source))
                occurrence_map[f"source_to_output_{element}_indices"] = source_to_output
                occurrence_map[f"output_to_source_{element}_indices"] = output_to_source
            (associated,) = molecular_system._get_structure_chemical_state_indices(
                [structure_index]
            )
            if pd.notna(associated) and associated != topology["chemical_state_index"]:
                raise StructuralInconsistencyError(
                    reason="The structure's chemical state differs from the selected parameter state.",
                    caller=_CALLER,
                )
            indices = atom_map["output_to_source_atom_indices"]
            labels = _labels(layout)
            if xyz.shape != (len(indices), 3) or (
                velocities is not None and velocities.shape != xyz.shape
            ):
                raise StructuralInconsistencyError(
                    reason="The structure vectors do not match the topology atom axis.",
                    caller=_CALLER,
                )
            mapped_xyz = xyz[indices]
            mapped_velocities = None if velocities is None else velocities[indices]
            snapshot = work / "input.g96"
            _write_snapshot(snapshot, labels, mapped_xyz, mapped_velocities, box)
            (work / "input.mdp").write_bytes(settings_bytes)
            provider, diagnostics = _run_grompp(launcher, work, timeout_seconds)
            tpr = work / "prepared.tpr"
            preprocessed = work / "preprocessed.mdp"
            effective = work / "compiled.mdp"
            verified = _verify_tpr(tpr, layout, mapped_xyz, mapped_velocities, box)
            grompp_mdp = preprocessed.read_bytes().decode("utf-8")
            effective_mdp = effective.read_bytes().decode("utf-8")
            effective_settings = read_settings(effective_mdp)
            report = {
                "schema": "molsysmt.gromacs_prepared_tpr@1",
                "method": "gromacs_grompp",
                "provider": provider,
                "structure_index": int(structure_index),
                "topology_export": topology,
                "max_warnings": 0,
                "timeout_seconds": timeout_seconds,
                "command": list(_COMMAND),
                "inspection_command": list(_INSPECT),
                "source_coordinates_nm_sha256": coordinates_nm_sha256(xyz),
                "snapshot_sha256": _digest(snapshot),
                "input_mdp_sha256": sha256(settings_bytes).hexdigest(),
                "grompp_mdp_sha256": _digest(preprocessed),
                "effective_mdp_sha256": _digest(effective),
                "tpr_sha256": _digest(tpr),
                **verified,
            }
            copyfile(tpr, staged)
    record_selection(
        "gromacs_tpr_axes",
        structure_indices=[structure_index],
        output_to_source_atom_indices=indices,
    )
    record_selection("gromacs_tpr_occurrences", **occurrence_map)
    record_execution(
        "gromacs_tpr_preparation",
        **report,
        effective_settings={
            key: effective_settings[key]
            for key in _RECORDED_SETTINGS
            if key in effective_settings
        },
    )
    return {
        "tpr_filename": str(target),
        "atom_map": atom_map,
        "occurrence_map": occurrence_map,
        "grompp_mdp": grompp_mdp,
        "effective_mdp": effective_mdp,
        "report": {
            **report,
            "effective_settings": effective_settings,
            "grompp_output": diagnostics,
        },
    }
