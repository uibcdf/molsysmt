"""Run CPU single-point calculations with a compiled GROMACS Hamiltonian."""

from os import PathLike
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.argument._correspondence_axes import flat_axis
from molsysmt._private.atom_maps import normalize as normalize_atom_map
from molsysmt._private.mechanical_identity import json_sha256
from molsysmt._private.smonitor import (
    ArgumentChoiceError,
    ArgumentError,
    MemoryBudgetExceededError,
    StructuralInconsistencyError,
)
from molsysmt._private.variables import is_all
from molsysmt._recorda import record_execution, record_selection, recorded_call
from molsysmt.native.tpr_file_handler import (
    TprFileHandler,
    _native_structures,
    source_stamp,
)
from molsysmt.native.trr_file_handler import write_structures

from ._executable import resolve_executable
from ._rerun import evaluate_tpr as _rerun

_CALLER = "molsysmt.third_party.gromacs.evaluate_tpr"


def validate_tpr_request(molecular_system, platform, caller, overrides=()):
    if platform != "CPU":
        raise ArgumentChoiceError("platform", platform, ["CPU"], caller=caller)
    for name, supplied in overrides:
        if supplied:
            raise ArgumentError(
                name,
                caller=caller,
                message="The compiled TPR defines the total GROMACS potential.",
            )
    if (
        not isinstance(molecular_system, (str, PathLike))
        or Path(molecular_system).suffix.lower() != ".tpr"
    ):
        raise ArgumentError(
            "molecular_system",
            caller=caller,
            message="The GROMACS CPU calculation requires a compiled TPR file.",
        )
    return Path(molecular_system)


def evaluate_initial(
    tpr, *, executable="gmx", timeout_seconds=60.0, include_forces=True, reader=None
):
    before = source_stamp(tpr)
    if reader is None:
        reader = TprFileHandler(tpr)
    data = reader.read_structure(include_inventory=False)
    if not data["header"]["has_input_record"] or data["coordinates"] is None:
        raise ArgumentError(
            "molecular_system",
            caller=_CALLER,
            message="Supply a runnable TPR with stored coordinates.",
        )
    structures = _native_structures(data)
    command = resolve_executable(executable)
    with TemporaryDirectory(prefix="molsysmt-gromacs-snapshot-") as temp:
        snapshot = Path(temp) / "compiled_geometry.trr"
        write_structures(structures, snapshot)
        result = _rerun(
            command,
            tpr,
            snapshot,
            np.arange(reader.n_atoms, dtype=np.int64),
            timeout_seconds=timeout_seconds,
            include_forces=include_forces,
        )
    if before != source_stamp(tpr):
        raise StructuralInconsistencyError(
            reason="The TPR changed during evaluation.", caller=_CALLER
        )
    return result


def _evaluate_trajectory(
    tpr, trajectory, structure_indices, atom_map, executable, timeout_seconds
):
    from molsysmt import configure
    from molsysmt.basic import convert, get
    from molsysmt.native.structures import Structures
    from molsysmt.pbc._whole_participants import validate_periodic_boxes

    start = monotonic()
    before = source_stamp(tpr)
    reader = TprFileHandler(tpr)
    if not reader.read_header()["has_input_record"]:
        raise ArgumentError(
            "filename", caller=_CALLER, message="Supply a runnable TPR."
        )
    sizes = get(trajectory, n_atoms=True, n_structures=True, output_type="dictionary")
    n_atoms = reader.n_atoms
    if sizes["n_atoms"] != n_atoms:
        raise ArgumentError(
            "trajectory", caller=_CALLER, message="Supply all TPR particles."
        )
    if atom_map is None:
        forward = inverse = np.arange(n_atoms, dtype=np.int64)
    else:
        mapping = normalize_atom_map(atom_map)
        forward = mapping["source_to_output_atom_indices"]
        inverse = mapping["output_to_source_atom_indices"]
        if forward.size != n_atoms or inverse.size != n_atoms or np.any(forward < 0):
            raise ArgumentError(
                "atom_map",
                caller=_CALLER,
                message="Supply a complete TPR particle permutation.",
            )
    n_structures = sizes["n_structures"]
    if not n_structures:
        raise ArgumentError(
            "trajectory", caller=_CALLER, message="Supply a trajectory with structures."
        )
    if is_all(structure_indices):
        count = n_structures
        rows = None
    else:
        rows = flat_axis(structure_indices, "structure_indices", _CALLER)
        if rows is None or np.any(rows < 0) or np.any(rows >= n_structures):
            raise ArgumentError(
                "structure_indices", value=structure_indices, caller=_CALLER
            )
        count = len(rows)
    if not count:
        raise ArgumentError(
            "structure_indices",
            caller=_CALLER,
            message="Select at least one structure.",
        )
    # Account for the selected input, both TRR transfers, mapped forces and
    # returned data. The compiled engine's own working set is independent.
    predicted = count * (384 * n_atoms + 4096)
    budget = int(configure.max_ram_usage)
    if predicted > budget:
        raise MemoryBudgetExceededError(
            reason="The resident GROMACS rerun batch exceeds the numerical budget.",
            predicted_bytes=predicted,
            available_bytes=budget,
            caller=_CALLER,
        )
    if rows is None:
        rows = np.arange(count, dtype=np.int64)
    selected = convert(
        trajectory, to_form="molsysmt.Structures", structure_indices=rows
    )
    if selected.coordinates is None or selected.n_structures != count:
        raise ArgumentError(
            "trajectory",
            caller=_CALLER,
            message="Every selected structure requires coordinates.",
        )
    times = None
    if selected.time is not None:
        values = puw.get_value(selected.time, to_unit="ps")
        times = [float(time) if np.isfinite(time) else None for time in values]
    boxes = None
    if selected.box is not None:
        boxes = puw.get_value(selected.box, to_unit="nm")
        validate_periodic_boxes(boxes, count, caller=_CALLER)
    coordinates = puw.get_value(selected.coordinates, to_unit="nm")
    ordered = Structures(
        coordinates=puw.quantity(coordinates[:, inverse], "nm"),
        box=None if boxes is None else puw.quantity(boxes, "nm"),
    )
    setup_time = monotonic() - start
    result = _rerun(
        resolve_executable(executable),
        tpr,
        None,
        forward,
        timeout_seconds=timeout_seconds,
        series=ordered,
    )
    if before != source_stamp(tpr):
        raise StructuralInconsistencyError(
            reason="The TPR changed during evaluation.", caller=_CALLER
        )
    record_selection(
        "gromacs_rerun_axes",
        source_structure_indices=rows,
        source_to_tpr_particle_indices=forward,
    )
    record_execution(
        "gromacs_rerun_source",
        structure_indices_sha256=json_sha256(rows),
        source_time_ps_sha256=None if times is None else json_sha256(times),
        atom_order="tpr" if atom_map is None else "declared_source",
    )
    result["report"].update(
        source_structure_indices=rows.tolist(),
        source_time_ps=times,
        source_boxes_nm=None if boxes is None else boxes.tolist(),
    )
    result["report"]["timings_s"]["input_projection"] = setup_time
    return result


def selected_forces(tpr, selection, structure_indices, magnitude, syntax):
    from molsysmt._private.molecular_forces import _atoms, _budget, _indices, _quantity

    before = source_stamp(tpr)
    reader = TprFileHandler(tpr)
    frames = _indices(
        structure_indices, reader.n_structures, "structure_indices", default_first=True
    )
    atoms = _atoms(tpr, selection, reader.n_atoms, syntax)
    shape = (len(frames), len(atoms)) + (() if magnitude else (3,))
    if len(frames) and len(atoms):
        _budget(shape, reader.n_atoms, len(atoms))
        values = evaluate_initial(tpr, reader=reader)["forces_kj_mol_nm"][0, atoms]
        if magnitude:
            values = np.linalg.norm(values, axis=-1)
        result = np.broadcast_to(values, shape).copy()
    else:
        result = np.empty(shape, dtype=np.float64)
    if before != source_stamp(tpr):
        raise StructuralInconsistencyError(
            reason="The TPR changed during force selection.", caller=_CALLER
        )
    return _quantity(result, structure_indices is None, atoms, frames, magnitude)


@recorded_call(_CALLER, "molecular_mechanics")
@arg_digest()
def evaluate_tpr(
    filename,
    *,
    trajectory=None,
    structure_indices="all",
    atom_map=None,
    executable="gmx",
    timeout_seconds=60.0,
    return_recorda=False,
    skip_digestion=False,
):
    """Evaluating total energies and forces with a compiled GROMACS model.

    Parameters
    ----------
    filename : str or pathlib.Path
        Static nonalchemical TPR with force output enabled. The initial-geometry
        call also requires stored coordinates.
    trajectory : molecular system, default=None
        Source of substitute coordinates. Periodic models require a box for each
        selected structure. The default evaluates the stored TPR geometry.
    structure_indices : int, list, or numpy.ndarray, default='all'
        Positions on the supplied structure axis, in the desired output order.
        Repeated positions produce repeated observations.
    atom_map : dict, default=None
        Complete bidirectional map from trajectory atoms to TPR particles, such
        as the map returned by prepare_tpr. By default the trajectory must
        already use TPR particle order.
    executable : str or pathlib.Path, default='gmx'
        GROMACS thread-MPI executable from PATH or an explicit path.
    timeout_seconds : float, default=60.0
        Shared wall-clock limit for the CLI calls, in seconds.
    return_recorda : bool, default=False
        Return the result together with its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated arguments.

    Returns
    -------
    dict or tuple
        Quantities potential_energy in kJ/mol and forces in kJ/(mol*nm), and a
        report. Without a trajectory, the energy is scalar and the force array
        has shape (n_atoms, 3). With a trajectory, both have a leading structure
        axis and force rows follow the trajectory atom order. With return_recorda,
        the second item is the operation view.

    Notes
    -----
    One GROMACS CPU rerun evaluates the selected structures using one thread.
    The TPR defines the potential and requires a positive nstfout setting.
    The batch uses unique temporary step and time values to match the energy
    and force records. The report preserves the selected source indices, input
    times and boxes, when available. A supplied map declares correspondence.
    A trajectory batch must fit the configured numerical memory budget.

    Examples
    --------
    >>> from molsysmt.third_party.gromacs import evaluate_tpr
    >>> evaluate_tpr("model.top")  # doctest: +IGNORE_EXCEPTION_DETAIL
    Traceback (most recent call last):
    ...
    molsysmt._private.smonitor.exceptions.ArgumentError: ...
    """
    path = validate_tpr_request(filename, "CPU", _CALLER)
    if trajectory is None:
        if atom_map is not None or not is_all(structure_indices):
            raise ArgumentError(
                "trajectory",
                caller=_CALLER,
                message="Supply a trajectory to select or map structures.",
            )
        result = evaluate_initial(
            path, executable=executable, timeout_seconds=timeout_seconds
        )
        forces = result["forces_kj_mol_nm"][0]
    else:
        result = _evaluate_trajectory(
            path, trajectory, structure_indices, atom_map, executable, timeout_seconds
        )
        forces = result["forces_kj_mol_nm"]
    return {
        "potential_energy": puw.standardize(
            puw.quantity(result["potential_energy_kj_mol"], "kJ/mol")
        ),
        "forces": puw.standardize(puw.quantity(forces, "kJ/(mol*nm)")),
        "report": result["report"],
    }
