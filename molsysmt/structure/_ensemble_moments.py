"""Mapped distance and unit-vector reductions without retaining a trajectory."""

from hashlib import sha256

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.execution import ChunkedExecutor, Reducer
from molsysmt._private.smonitor import (
    ArgumentError,
    MemoryBudgetExceededError,
    StructuralInconsistencyError,
    UnsupportedHeavyOperationError,
)
from molsysmt._recorda import captures_outputs, record_execution, record_selection
from molsysmt.pbc._whole_participants import validate_periodic_boxes

from ._geometry_endpoints import Endpoint
from ._vectors import evaluate_endpoint_vectors


def pair_blocks(coordinates, positions, box, caller):
    """Apply minimum images only to finite endpoint pairs, retaining missing rows."""
    a = np.ascontiguousarray(coordinates[:, positions[:, 0]], dtype=float)
    b = np.ascontiguousarray(coordinates[:, positions[:, 1]], dtype=float)
    valid = np.isfinite(a).all(axis=2) & np.isfinite(b).all(axis=2)
    if not valid.all():
        a[~valid] = 0
        b[~valid] = 0
    if box is not None:
        validate_periodic_boxes(box, len(a), caller=caller)
    _, lengths, directions, _ = evaluate_endpoint_vectors(
        a, b, box, True, True, caller=caller
    )
    return lengths, directions, valid & np.isfinite(lengths)


def _endpoints(source, a, b, rows, pairs, syntax, caller):
    if b is None and pairs:
        try:
            indices = np.asarray(a)
        except (TypeError, ValueError) as error:
            raise ArgumentError("selection", caller=caller) from error
        if indices.ndim == 1 and indices.size in (0, 2):
            indices = indices.reshape(-1, 2)
        if (
            indices.ndim != 2
            or indices.shape[1] != 2
            or (indices.size and indices.dtype.kind not in "iu")
        ):
            raise ArgumentError(
                "selection",
                caller=caller,
                message="Supply an ordered list of atom pairs.",
            )
        a, b = indices[:, 0], indices[:, 1]
    first = Endpoint(source, a, rows, False, None, syntax, caller=caller)
    second = (
        first
        if b is None
        else Endpoint(source, b, first.frames, False, None, syntax, caller=caller)
    )
    if (
        (first.center and first.count)
        or (second.center and second.count)
        or (pairs and first.count != second.count)
    ):
        raise ArgumentError(
            "selection_2",
            caller=caller,
            message="Use flat atom axes and equal lengths for paired endpoints.",
        )
    return first, second


def admit(caller, n_pairs, n_atoms, n_rows, chunk, *, extra=0):
    """Admit output, accumulators, source axes and at least one block before expansion."""
    from molsysmt import configure

    if isinstance(chunk, (bool, np.bool_)) or chunk < 1:
        raise ArgumentError("chunk", caller=caller)
    budget = int(configure.max_ram_usage)
    fixed = 384 * n_pairs + 128 * n_atoms + 48 * n_rows + extra
    per_row = 256 * n_pairs + 96 * n_atoms + 4096
    needed = fixed + (per_row if n_rows and n_pairs else 0)
    if budget < needed:
        raise MemoryBudgetExceededError(
            reason="The requested axes, result and one geometry block exceed the numerical budget.",
            predicted_bytes=needed,
            available_bytes=budget,
            caller=caller,
        )
    return max(1, min(int(chunk), (budget - fixed) // per_row))


def run_blocks(endpoint, universe, reducer, limit):
    if not len(endpoint.frames) or not len(universe):
        reducer.initialize({})
        return reducer.finalize()
    if not endpoint.streaming and len(endpoint.frames) > limit:
        raise UnsupportedHeavyOperationError(
            operation=reducer.caller,
            form=str(endpoint.form),
            reason="This form does not provide bounded coordinate blocks. Convert to MolSys or H5MSM first.",
        )
    return ChunkedExecutor(
        endpoint.source,
        endpoint.form,
        reducer.caller,
        reducer=reducer,
        atom_indices="all" if len(universe) == endpoint.n_atoms else universe,
        structure_indices=endpoint.frames,
        attributes=["coordinates", "box"] if reducer.periodic else ["coordinates"],
        heavy_mode="force" if endpoint.streaming else "off",
        chunk_size=limit,
        max_chunk_size=limit,
    ).execute()


class PairReducer(Reducer):
    def __init__(self, caller, positions, periodic, n_rows):
        self.caller, self.positions, self.periodic = caller, positions, periodic
        self.n_rows = n_rows

    def initialize(self, metadata):
        self.offset = 0
        self.blocks = 0

    def consume(self, chunk):
        box = chunk.get("box") if self.periodic else None
        if self.periodic and box is None:
            raise StructuralInconsistencyError(
                reason="Missing box in a periodic geometry block.", caller=self.caller
            )
        lengths, directions, valid = pair_blocks(
            chunk["coordinates"], self.positions, box, self.caller
        )
        rows = slice(self.offset, self.offset + len(lengths))
        self.accumulate(rows, lengths, directions, valid)
        self.offset = rows.stop
        self.blocks += 1

    def finalize(self):
        if len(self.positions) and self.offset != self.n_rows:
            raise StructuralInconsistencyError(
                reason="Incomplete structure iterator.", caller=self.caller
            )
        return self.result()


class _Distance(PairReducer):
    def initialize(self, metadata):
        super().initialize(metadata)
        n = len(self.positions)
        self.count = np.zeros(n, dtype=np.int64)
        self.mean = np.zeros(n)
        self.m2 = np.zeros(n)

    def accumulate(self, rows, values, directions, valid):
        # Merge centered block sums. Missing observations affect only their pair.
        n = valid.sum(axis=0)
        total = self.count + n
        mean = np.sum(values, axis=0, where=valid) / np.maximum(1, n)
        center = np.where(valid, values - mean, 0.0)
        delta = mean - self.mean
        fraction = n / np.maximum(1, total)
        self.mean += fraction * delta
        self.m2 += (
            np.einsum("ij,ij->j", center, center) + (self.count * fraction) * delta**2
        )
        self.count = total

    def result(self):
        self.mean[self.count == 0] = np.nan
        self.m2[self.count == 0] = np.nan
        return dict(
            counts=self.count,
            mean=puw.standardize(puw.quantity(self.mean, "nm")),
            variance=puw.standardize(
                puw.quantity(self.m2 / np.maximum(self.count, 1), "nm**2")
            ),
            ddof=0,
            missing_policy="omit_nonfinite_pairs",
        )


class _Order(PairReducer):
    def initialize(self, metadata):
        super().initialize(metadata)
        n = len(self.positions)
        self.count = np.zeros(n, dtype=np.int64)
        self.total = np.zeros(n)
        self.tensor = np.zeros((n, 3, 3))

    def accumulate(self, rows, lengths, directions, valid):
        valid &= lengths > 0
        weights = self.weights[rows, None] * valid
        self.count += np.count_nonzero(weights, axis=0)
        self.total += weights.sum(axis=0)
        directions[~valid] = 0
        self.tensor += np.einsum("fp,fpi,fpj->pij", weights, directions, directions)

    def result(self):
        self.tensor[self.total == 0] = np.nan
        self.tensor /= np.where(self.total > 0, self.total, 1)[:, None, None]
        s2 = 1.5 * np.einsum("pij,pij->p", self.tensor, self.tensor) - 0.5
        return dict(
            counts=self.count,
            weights=self.weights,
            weight_sums=self.total,
            second_moment=self.tensor,
            order=np.clip(s2, 0, 1),
            alignment="caller_common_reference",
            normalization="sum_of_supported_weights",
            missing_policy="omit_nonfinite_zero_length_or_zero_weight",
        )


def measure(
    source,
    selection,
    selection_2,
    rows,
    pairs,
    pbc,
    chunk,
    syntax,
    caller,
    *,
    orient=False,
    weights=None,
):
    from molsysmt.pbc import has_pbc

    left, right = _endpoints(
        source, selection, selection_2, rows, pairs, syntax, caller
    )
    ns = len(left.frames)
    npairs = left.count if pairs else left.count * right.count
    universe = np.union1d(left.universe, right.universe)
    limit = admit(caller, npairs, len(universe), ns, chunk)
    if pairs:
        axes = np.column_stack((left.atoms, right.atoms))
    else:
        axes = np.column_stack(
            (np.repeat(left.atoms, right.count), np.tile(right.atoms, left.count))
        )
    periodic = bool(ns and npairs and pbc and has_pbc(source))
    if orient and pbc and ns and npairs and not periodic:
        raise ArgumentError(
            "pbc", caller=caller, message="Periodic order requires a box."
        )
    cls = _Order if orient else _Distance
    reducer = cls(caller, np.searchsorted(universe, axes), periodic, ns)
    if orient:
        try:
            if weights is not None and (
                puw.is_quantity(weights)
                or isinstance(weights, (list, tuple))
                and any(isinstance(value, (bool, np.bool_)) for value in weights)
            ):
                raise TypeError
            w = np.ones(ns) if weights is None else np.asarray(weights)
            if (
                w.shape != (ns,)
                or w.dtype.kind not in "fiu"
                or not np.isfinite(w).all()
                or np.any(w < 0)
                or not np.isfinite(w.astype(float).sum())
            ):
                raise ValueError
        except (TypeError, ValueError) as error:
            raise ArgumentError("weights", caller=caller) from error
        reducer.weights = w.astype(float)
    result = run_blocks(left, universe, reducer, limit)
    result.update(
        atom_pairs=axes,
        structure_indices=left.frames.copy(),
        pbc=periodic,
        pbc_requested=bool(pbc),
        pairs=bool(pairs),
        max_chunk_size=limit,
    )
    if captures_outputs():
        record_selection(
            "axes", structure_indices=left.frames, first=left.atoms, second=right.atoms
        )
        record_execution(
            "ensemble",
            method="weighted_second_rank" if orient else "centered_population_variance",
            paired=bool(pairs),
            n_pairs=npairs,
            n_structures=ns,
            valid_observations=int(result["counts"].sum()),
            missing_policy=result["missing_policy"],
            pbc=periodic,
            pbc_requested=bool(pbc),
            blocks=reducer.blocks,
            max_chunk_size=limit,
            alignment=result.get("alignment"),
            weighted=weights is not None,
            weights_sha256=sha256(
                reducer.weights.astype("<f8", copy=False).tobytes()
            ).hexdigest()
            if orient
            else None,
            atom_pairs_sha256=sha256(
                axes.astype("<i8", copy=False).tobytes()
            ).hexdigest(),
            structure_axis_sha256=sha256(
                left.frames.astype("<i8", copy=False).tobytes()
            ).hexdigest(),
        )
    return result
