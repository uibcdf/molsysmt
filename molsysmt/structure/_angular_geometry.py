"""Project coordinate blocks for explicit bond-angle and dihedral observations."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private import rust_backend
from molsysmt._private.execution import ChunkedExecutor, Reducer
from molsysmt._private.execution.memory_policy import decide_mode
from molsysmt._private.gpu import resolve_use_gpu
from molsysmt._private.h5msm import modular_h5msm_dimensions
from molsysmt._private.smonitor import (
    ArgumentError,
    MemoryBudgetExceededError,
    StructuralInconsistencyError,
    UnsupportedHeavyOperationError,
)
from molsysmt._private.variables import is_all


class _AngleReducer(Reducer):
    def __init__(self, positions, width, n_atoms, pbc):
        self.positions = positions
        self.n_atoms = n_atoms
        self.pbc = pbc
        if width == 3:
            self.kernel = rust_backend.get_angles
            self.periodic_kernel = rust_backend.get_mic_angles
        else:
            self.kernel = rust_backend.get_dihedral_angles
            self.periodic_kernel = rust_backend.get_mic_dihedral_angles

    def initialize(self, metadata):
        self.values = np.empty((metadata["n_structures"], len(self.positions)))
        self.offset = 0

    def consume(self, chunk):
        xyz = chunk["coordinates"]
        box = chunk.get("box") if self.pbc else None
        if xyz is None or xyz.ndim != 3 or xyz.shape[1:] != (self.n_atoms, 3):
            raise StructuralInconsistencyError(
                reason="Angular geometry requires coordinates for every selected atom."
            )
        if box is not None and box.shape != (len(xyz), 3, 3):
            raise StructuralInconsistencyError(
                reason="Angular geometry requires one box per selected structure."
            )
        stop = self.offset + len(xyz)
        if box is None:
            self.values[self.offset : stop] = self.kernel(xyz, self.positions)
        else:
            self.values[self.offset : stop] = self.periodic_kernel(
                xyz, box, self.positions
            )
        self.offset = stop

    def finalize(self):
        if self.offset != len(self.values):
            raise ValueError(
                "The coordinate provider did not deliver every selected structure."
            )
        return self.values


def angular_geometry(system, indices, structure_indices, pbc, use_gpu, *, width):
    from molsysmt import configure
    from molsysmt.basic import get, get_form
    from molsysmt.form import _dict_modules

    operation = "get_angles" if width == 3 else "get_dihedral_angles"
    caller = "molsysmt.structure." + operation
    argument = "triplets" if width == 3 else "dihedral_quartets"
    dimensions = modular_h5msm_dimensions(system)
    if dimensions is None:
        dimensions = get(system, n_atoms=True, n_structures=True)
    n_atoms, n_structures = map(int, dimensions)
    indices = np.asarray(indices)
    if (
        indices.ndim != 2
        or indices.shape[1] != width
        or indices.dtype.kind not in "iu"
        or (indices.size and (indices.min() < 0 or indices.max() >= n_atoms))
    ):
        raise ArgumentError(
            argument, caller=caller, message="Use in-range source atom indices."
        )
    frames = None if is_all(structure_indices) else np.asarray(structure_indices)
    if frames is not None and (
        frames.ndim != 1
        or frames.dtype.kind not in "iu"
        or (frames.size and (frames.min() < 0 or frames.max() >= n_structures))
    ):
        raise ArgumentError(
            "structure_indices",
            caller=caller,
            message="Use valid source structure indices.",
        )
    n_selected = n_structures if frames is None else len(frames)
    budget = int(configure.max_ram_usage)
    # Reserve sorting/remapping scratch and the axis arrays before building them.
    # Unit conversion of the dense answer can coexist with the raw radian values.
    fixed = 6 * indices.size * 8 + n_selected * 16 + 3 * n_selected * len(indices) * 8

    def check_budget(required):
        if required > budget:
            raise MemoryBudgetExceededError(
                reason="Angular output and coordinate workspace exceed the numerical budget.",
                predicted_bytes=required,
                available_bytes=budget,
                caller=caller,
            )

    check_budget(fixed)
    atoms, inverse = np.unique(indices, return_inverse=True)
    positions = inverse.reshape(indices.shape).astype(np.int64, copy=False)
    # File projection, canonical unit conversion, previous iterator block and
    # kernel arguments can coexist. Each kernel returns one float per tuple.
    per_structure = 4 * (24 * len(atoms) + 8 * len(indices) + (72 if pbc else 0) + 8)
    check_budget(fixed + per_structure * min(1, n_selected))
    mode = decide_mode(fixed + per_structure * n_selected, configure.heavy_mode)
    if mode == "eager":
        check_budget(fixed + per_structure * n_selected)
    resolve_use_gpu(use_gpu, n_selected * len(indices))
    if not n_selected or not len(indices):
        return puw.standardize(
            puw.quantity(np.empty((n_selected, len(indices))), "radians")
        )
    reducer = _AngleReducer(positions, width, len(atoms), pbc)
    form = get_form(system)
    attributes = ["coordinates", "box"] if pbc else ["coordinates"]
    supported = isinstance(form, str) and getattr(
        _dict_modules[form], "_heavy_support", {}
    ).get("coordinates", False)
    if supported:
        values = ChunkedExecutor(
            system,
            form,
            operation,
            reducer=reducer,
            atom_indices=atoms,
            structure_indices=frames,
            attributes=attributes,
            heavy_mode="force" if mode == "heavy" else "off",
            max_chunk_size=min(configure.chunk_size, (budget - fixed) // per_structure),
        ).execute()
    else:
        if mode == "heavy":
            raise UnsupportedHeavyOperationError(
                operation=operation,
                form=str(form),
                reason="No streamed coordinate route.",
            )
        selected = "all" if frames is None else frames
        coordinates = get(
            system, selection=atoms, structure_indices=selected, coordinates=True
        )
        box = get(system, structure_indices=selected, box=True) if pbc else None
        reducer.initialize({"n_structures": n_selected})
        reducer.consume(
            ChunkedExecutor._build_chunk({"coordinates": coordinates, "box": box})
        )
        values = reducer.finalize()
    return puw.standardize(puw.quantity(values, "radians"))
