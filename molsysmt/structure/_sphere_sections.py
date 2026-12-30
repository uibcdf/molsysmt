"""Measure the union of sphere sections on bounded plane patches in nm."""

import numpy as np

from molsysmt._private.execution import Reducer
from molsysmt._private.rust_backend import neighbor_list_csr_multi
from molsysmt._private.smonitor import (
    ArgumentError,
    MemoryBudgetExceededError,
    StructuralInconsistencyError,
)
from molsysmt.pbc._whole_participants import validate_periodic_boxes

_MAX_TILES = 4_194_304
_BLOCK = 16_384


def plane_geometry(origins, vectors, n_frames, spacing, limit, caller):
    """Resolve common or structure-specific patches without copying shared inputs."""
    if origins.ndim == 1:
        origins = origins[None, :]
    if origins.ndim == 2:
        origins = origins[None, :, :]
    if (
        origins.ndim != 3
        or origins.shape[-1] != 3
        or not origins.shape[1]
        or origins.shape[0] not in (1, n_frames)
    ):
        raise ArgumentError("plane_origins", caller=caller)
    n_planes = origins.shape[1]
    if vectors.ndim == 2:
        vectors = vectors[None, :, :]
    if vectors.ndim == 3:
        vectors = vectors[None, :, :, :]
    if (
        vectors.ndim != 4
        or vectors.shape[-2:] != (2, 3)
        or vectors.shape[0] not in (1, n_frames)
        or vectors.shape[1] not in (1, n_planes)
    ):
        raise ArgumentError("plane_vectors", caller=caller)
    # Reserve geometry, results and unit-conversion buffers before expanding
    # a shared set of planes across a long structure axis.
    required = 640 * n_frames * n_planes
    if required > limit:
        raise MemoryBudgetExceededError(
            reason="Plane geometry and result arrays exceed the numerical budget.",
            available_bytes=limit,
            predicted_bytes=required,
            caller=caller,
        )
    origins = np.broadcast_to(origins, (n_frames, n_planes, 3))
    vectors = np.broadcast_to(vectors, (n_frames, n_planes, 2, 3))
    with np.errstate(over="ignore", invalid="ignore"):
        lengths = np.linalg.norm(vectors, axis=-1)
        area = np.linalg.norm(np.cross(vectors[..., 0, :], vectors[..., 1, :]), axis=-1)
        scale = lengths.prod(axis=-1)
    if not np.isfinite(area).all() or np.any(area <= 1e-12 * scale):
        raise ArgumentError(
            "plane_vectors",
            caller=caller,
            message="Supply two independent vectors per plane.",
        )
    with np.errstate(over="ignore"):
        ratios = lengths / spacing
    if not np.isfinite(ratios).all() or np.any(ratios > _MAX_TILES + 1):
        raise ArgumentError(
            "grid_spacing",
            caller=caller,
            message=f"Use at most {_MAX_TILES} tiles per plane.",
        )
    # Rotating a patch can perturb an integer ratio by a few ulps.
    nearest = np.rint(ratios)
    ratios = np.where(
        np.abs(ratios - nearest) <= 8 * np.spacing(nearest), nearest, ratios
    )
    counts = np.maximum(1, np.ceil(ratios))
    if np.any(counts.prod(axis=-1) > _MAX_TILES):
        raise ArgumentError(
            "grid_spacing",
            caller=caller,
            message=f"Use at most {_MAX_TILES} tiles per plane.",
        )
    shape = counts.astype(np.int64)
    return origins, vectors, shape, area


def _measure(coordinates, radii, box, origin, vectors, shape, budget, caller):
    """Count tiles once, using a Lipschitz bound on the largest signed margin."""
    nx, ny = map(int, shape)
    edges = vectors / shape[:, None]
    half_diagonal = 0.5 * max(
        np.linalg.norm(edges[0] + edges[1]), np.linalg.norm(edges[0] - edges[1])
    )
    if not len(radii):
        return np.zeros(3, dtype=np.int64)
    cutoff = np.nextafter(radii.max() + half_diagonal, np.inf)
    counts = np.zeros(3, dtype=np.int64)
    for start in range(0, nx * ny, _BLOCK):
        indices = np.arange(start, min(start + _BLOCK, nx * ny))
        centers = origin + (np.column_stack(np.divmod(indices, ny)) + 0.5) @ edges
        if not np.isfinite(centers).all() or not np.isfinite(cutoff):
            raise ArgumentError(
                "plane_vectors",
                caller=caller,
                message="The sampling geometry must be finite.",
            )
        offsets, neighbors, distances = neighbor_list_csr_multi(
            centers[None],
            coordinates[None],
            box=None if box is None else box[None],
            cutoff=cutoff,
            exclude_self=False,
            memory_budget=budget,
            caller=caller,
        )
        rows = np.repeat(np.arange(len(indices)), np.diff(offsets))
        margin = np.full(len(indices), -np.inf)
        np.maximum.at(margin, rows, radii[neighbors] - distances)
        for i, limit in enumerate((half_diagonal, 0.0, -half_diagonal)):
            counts[i] += np.count_nonzero(margin >= limit)
    return counts


class SectionReducer(Reducer):
    """Evaluate each requested structure against its own patch and cell."""

    def __init__(self, geometry, radii, pbc, boxes, budget, caller):
        self.origins, self.vectors, self.shape, self.patch_area = geometry
        self.radii = radii
        self.pbc = pbc
        self.boxes = boxes
        self.budget = budget
        self.caller = caller

    def initialize(self, metadata):
        self.cursor = 0
        self.areas = np.empty((*self.shape.shape[:2], 3))
        if self.pbc and self.boxes is None:
            self.boxes = np.empty((metadata["n_structures"], 3, 3))
            self.read_boxes = True
        else:
            self.read_boxes = False

    def consume(self, chunk):
        xyz = chunk["coordinates"]
        count = len(chunk["structure_indices"])
        if (
            xyz is None
            or xyz.shape != (count, len(self.radii), 3)
            or not np.isfinite(xyz).all()
        ):
            raise StructuralInconsistencyError(
                reason="Sphere sections require finite positions for every selected atom.",
                caller=self.caller,
            )
        if self.read_boxes:
            validate_periodic_boxes(np.asarray(chunk["box"]), count, caller=self.caller)
            self.boxes[self.cursor : self.cursor + count] = chunk["box"]
        for positions in xyz:
            frame = self.cursor
            box = self.boxes[frame] if self.pbc else None
            for plane, shape in enumerate(self.shape[frame]):
                counts = _measure(
                    positions,
                    self.radii,
                    box,
                    self.origins[frame, plane],
                    self.vectors[frame, plane],
                    shape,
                    self.budget,
                    self.caller,
                )
                self.areas[frame, plane] = (
                    counts / shape.prod() * self.patch_area[frame, plane]
                )
            self.cursor += 1

    def finalize(self):
        return self.areas, self.boxes
