"""Public geometry for the union of atomic sphere sections."""

from hashlib import sha256

import numpy as np
from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.sphere_sections import DIGEST_OPTIONS
from molsysmt._private.execution import ChunkedExecutor
from molsysmt._private.execution.memory_policy import decide_mode
from molsysmt._private.smonitor import (
    ArgumentError,
    MemoryBudgetExceededError,
    UnsupportedHeavyOperationError,
)
from molsysmt._private.variables import is_all
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)
from molsysmt.pbc._whole_participants import validate_periodic_boxes

from ._sphere_sections import _BLOCK, SectionReducer, plane_geometry

_CALLER = "molsysmt.structure.get_sphere_section_areas"


def _summary(array):
    """Keep short numerical evidence and a digest for longer arrays."""
    if array is None:
        return None
    values = np.asarray(array, dtype="<f8", order="C")
    return {
        "shape": list(values.shape),
        "first_values": values.ravel()[:12].tolist(),
        "sha256_float64_le": sha256(values).hexdigest(),
    }


@signal(tags=["api", "structure"])
@recorded_call(_CALLER, "sphere_section_areas")
@arg_digest(**DIGEST_OPTIONS)
def get_sphere_section_areas(
    molecular_system,
    plane_origins,
    plane_vectors,
    radii,
    selection="all",
    structure_indices="all",
    *,
    grid_spacing="0.025 nm",
    pbc=False,
    box=None,
    syntax="MolSysMT",
    skip_digestion=False,
    return_recorda=False,
):
    """Measuring the area covered by atomic spheres on finite plane patches.

    A patch starts at its origin and spans the parallelogram defined by
    two edge vectors. Each covered point contributes once, including where
    spheres overlap or periodic images coincide.

    Parameters
    ----------
    molecular_system : molecular system
        Source of atom coordinates and, for periodic observations, cell vectors.
    plane_origins : quantity
        Lengths of shape (3,) for one patch or (n_planes, 3) for several.
        A leading axis of selected structures supplies moving origins.
    plane_vectors : quantity
        Two independent length vectors of shape (2, 3), shared across
        patches, or (n_planes, 2, 3). A leading axis of selected structures
        supplies moving vectors. Each vector spans an entire patch edge.
    radii : quantity or str
        A positive length shared by all atoms or one radius per selected
        atom in selection order. Use the same radii for each structure.
    selection : str, list, tuple or numpy.ndarray, default='all'
        Atoms whose spheres contribute. Positions may repeat.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Zero-based structure positions in requested order, including repetitions.
    grid_spacing : quantity or str, default='0.025 nm'
        Maximum edge length of one tile. At most 4,194,304 tiles per patch.
    pbc : bool, default=False
        Use the shortest distance to a periodic image in the full 3D cell.
    box : quantity or None, default=None
        With pbc=True, supply a cell of shape (3, 3) or one per selected
        structure. None uses the source cells.
    syntax : str, default='MolSysMT'
        Selection syntax for an atom expression.
    skip_digestion : bool, default=False
        Skip argument checks only for validated inputs in canonical units.
    return_recorda : bool, default=False
        Return the report and its Recorda operation receipt.

    Returns
    -------
    dict or tuple
        The report contains area, lower_bound and upper_bound with shape
        (n_structures, n_planes) in nm² by default. Grid shape and effective
        spacing give two entries per patch. The report includes the effective
        origins, vectors, cell, radii and source positions. With
        return_recorda=True, the second item is the operation receipt.

    Raises
    ------
    ArgumentError
        For incompatible axes, invalid lengths or a degenerate patch.
    StructuralInconsistencyError
        For unavailable or invalid geometry or a missing periodic cell.
    MemoryBudgetExceededError
        If the requested output or numerical work exceeds the budget.

    Notes
    -----
    The central estimate counts tiles whose centers are covered. The lower
    and upper counts use the largest signed sphere margin at the tile center
    and the maximum distance from that center to a corner. These bounds
    describe grid resolution for the supplied geometry and radii.
    For oblique patches the result is the covered area inside the specified
    parallelogram. Periodic images enter the distance calculation.

    See Also
    --------
    molsysmt.physchem.get_atomic_radius
    molsysmt.structure.get_neighbors

    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt import pyunitwizard as puw
    >>> coordinates = puw.quantity([[[0.0, 0.0, 0.5]]], "nm")
    >>> result = msm.structure.get_sphere_section_areas(
    ...     coordinates, puw.quantity([-1, -1, 0], "nm"),
    ...     puw.quantity([[2, 0, 0], [0, 2, 0]], "nm"), "1 nm",
    ...     grid_spacing="0.1 nm")
    >>> result["grid_shape"].tolist()
    [[[20, 20]]]

    .. versionadded:: 1.0.0
    """
    from molsysmt import configure
    from molsysmt.basic import get, get_form, select
    from molsysmt.form import _dict_modules

    atoms = np.asarray(
        select(
            molecular_system,
            selection=selection,
            syntax=syntax,
            structure_indices=structure_indices,
        ),
        dtype=np.int64,
    )
    frames = (
        np.arange(get(molecular_system, n_structures=True), dtype=np.int64)
        if is_all(structure_indices)
        else np.asarray(structure_indices, dtype=np.int64)
    )
    if radii.ndim == 0:
        radii = np.full(len(atoms), radii)
    if radii.shape != (len(atoms),):
        raise ArgumentError(
            "radii",
            caller=_CALLER,
            message="Supply a radius per selected atom or a single length.",
        )
    if box is not None:
        if not pbc:
            raise ArgumentError(
                "box", caller=_CALLER, message="An explicit cell requires pbc=True."
            )
        if box.shape == (3, 3):
            box = np.broadcast_to(box, (len(frames), 3, 3))
        validate_periodic_boxes(box, len(frames), caller=_CALLER)
    limit = int(configure.max_ram_usage)
    geometry = plane_geometry(
        plane_origins, plane_vectors, len(frames), float(grid_spacing), limit, _CALLER
    )
    origins, vectors, shape, _ = geometry
    form = get_form(molecular_system)
    support = (
        getattr(_dict_modules[form], "_heavy_support", {})
        if isinstance(form, str)
        else {}
    )
    attributes = ["coordinates", "box"] if pbc and box is None else ["coordinates"]
    streaming = all(support.get(key, False) for key in attributes)
    fixed = 32 * atoms.nbytes + 128 * len(frames) + 320 * shape.size
    per_frame = 96 * len(atoms) + 128
    tiles = min(_BLOCK, int(shape.prod(axis=-1).max(initial=0)))
    # Reserve space for the tile coordinates and reductions separately
    # from the CSR search, whose actual neighbor count is data dependent.
    work = 128 * tiles
    search = 256 * tiles + 128 * len(atoms) if tiles and len(atoms) else 0
    available = limit - fixed - work - search
    if available < (per_frame if len(frames) else 0):
        raise MemoryBudgetExceededError(
            reason="Section output and one work block exceed the numerical budget.",
            predicted_bytes=fixed + work + search + per_frame,
            available_bytes=limit,
            caller=_CALLER,
        )
    mode = decide_mode(fixed + work + search + per_frame * len(frames))
    if mode == "heavy" and not streaming:
        raise UnsupportedHeavyOperationError(
            operation="get_sphere_section_areas",
            form=str(form),
            reason="No streamed delivery for the requested fields.",
        )
    chunk_size = max(1, min(len(frames), available // per_frame))
    reducer = SectionReducer(
        geometry,
        radii,
        pbc,
        box,
        limit - fixed - work - per_frame * min(len(frames), chunk_size),
        _CALLER,
    )
    if streaming and len(atoms) and len(frames):
        values, boxes = ChunkedExecutor(
            molecular_system,
            form,
            "get_sphere_section_areas",
            reducer=reducer,
            atom_indices=atoms,
            structure_indices=frames,
            attributes=attributes,
            heavy_mode="force" if mode == "heavy" else "off",
            max_chunk_size=chunk_size,
        ).execute()
    else:
        reducer.initialize({"n_structures": len(frames)})
        if len(frames):
            coordinates = get(
                molecular_system,
                selection=atoms,
                structure_indices=frames,
                coordinates=True,
            )
            cells = (
                get(molecular_system, structure_indices=frames, box=True)
                if "box" in attributes
                else None
            )
            reducer.consume(
                ChunkedExecutor._build_chunk(
                    dict(coordinates=coordinates, box=cells, structure_indices=frames)
                )
            )
        values, boxes = reducer.finalize()
    spacing = np.linalg.norm(vectors, axis=-1) / shape
    if captures_outputs():
        record_selection("section_axes", atom_indices=atoms, structure_indices=frames)
        record_execution(
            "sphere_sections",
            method="center_grid_union",
            pbc=pbc,
            cell_source="explicit" if box is not None else "system" if pbc else "none",
            plane_origins_nm=_summary(origins),
            plane_vectors_nm=_summary(vectors),
            radii_nm=_summary(radii),
            box_nm=_summary(boxes),
            grid_shape=_summary(shape),
            requested_spacing_nm=float(grid_spacing),
            effective_spacing_nm=_summary(spacing),
            lower_area_upper_nm2=_summary(values),
        )
    return {
        "area": puw.standardize(puw.quantity(values[..., 1], "nm**2")),
        "lower_bound": puw.standardize(puw.quantity(values[..., 0], "nm**2")),
        "upper_bound": puw.standardize(puw.quantity(values[..., 2], "nm**2")),
        "grid_shape": shape,
        "grid_spacing": puw.standardize(puw.quantity(spacing, "nm")),
        "plane_origins": puw.standardize(puw.quantity(origins.copy(), "nm")),
        "plane_vectors": puw.standardize(puw.quantity(vectors.copy(), "nm")),
        "box": None
        if boxes is None
        else puw.standardize(puw.quantity(boxes.copy(), "nm")),
        "radii": puw.standardize(puw.quantity(radii.copy(), "nm")),
        "atom_indices": atoms,
        "structure_indices": frames.copy(),
        "pbc": pbc,
        "method": "center_grid_union",
    }
