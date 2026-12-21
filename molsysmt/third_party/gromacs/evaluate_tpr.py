"""Run a single-point CPU calculation at the compiled TPR geometry."""

from os import PathLike
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import (
    ArgumentChoiceError,
    ArgumentError,
    StructuralInconsistencyError,
)
from molsysmt._recorda import recorded_call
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
    executable="gmx",
    timeout_seconds=60.0,
    return_recorda=False,
    skip_digestion=False,
):
    """Evaluating the total energy and forces at a compiled TPR geometry.

    Parameters
    ----------
    filename : str or pathlib.Path
        Static nonalchemical TPR with initial coordinates and force output enabled.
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
        Quantities potential_energy and forces, and a report. Force rows are
        Cartesian vectors in the original TPR particle order. With
        return_recorda, the second item is the operation view.

    Notes
    -----
    GROMACS evaluates the compiled model on one native TRR structure at
    time zero using one CPU thread. Force output requires positive
    nstfout settings. The original TPR remains the authority for execution.

    Examples
    --------
    >>> from molsysmt.third_party.gromacs import evaluate_tpr
    >>> evaluate_tpr("model.top")  # doctest: +IGNORE_EXCEPTION_DETAIL
    Traceback (most recent call last):
    ...
    molsysmt._private.smonitor.exceptions.ArgumentError: ...
    """
    path = validate_tpr_request(filename, "CPU", _CALLER)
    result = evaluate_initial(
        path, executable=executable, timeout_seconds=timeout_seconds
    )
    return {
        "potential_energy": puw.standardize(
            puw.quantity(result["potential_energy_kj_mol"], "kJ/mol")
        ),
        "forces": puw.standardize(
            puw.quantity(result["forces_kj_mol_nm"][0], "kJ/(mol*nm)")
        ),
        "report": result["report"],
    }
