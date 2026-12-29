"""Evaluate a fixed pair domain in bounded Cartesian distance tiles."""

from collections import defaultdict
from heapq import merge

import numpy as np
import pandas as pd

from molsysmt import pyunitwizard as puw
from molsysmt._private import rust_backend
from molsysmt._private.smonitor import ArgumentError

_CALLER = "molsysmt.structure.get_steric_overlaps"
_TILE = 384


def _axis(system, value, name, index, syntax):
    from molsysmt import select

    size = len(system.topology.atoms)
    if isinstance(value, str):
        value = select(
            system, selection=value, structure_indices=[index], syntax=syntax
        )
    elif value is None:
        raise ArgumentError(name, caller=_CALLER)
    indices = np.asarray(value)
    if indices.dtype.kind == "b":
        if indices.size != size:
            raise ArgumentError(name, caller=_CALLER)
        indices = np.flatnonzero(indices)
    if np.any(indices < 0) or np.any(indices >= size):
        raise ArgumentError(name, caller=_CALLER)
    return np.unique(indices.astype(np.int64))


def _exclusions(system, index, depth, left, right, pairs):
    result = defaultdict(dict)

    def add(i, j, reason):
        if i in left and j in right:
            if i > j and j in left and i in right:
                i, j = j, i
            result[int(i)][int(j)] = reason
        elif j in left and i in right:
            result[int(j)][int(i)] = reason

    if depth:
        from molsysmt.chemical_states import get_bondgraph

        graph = get_bondgraph(
            system, chemical_state="structure", structure_indices=[index]
        )
        for source in sorted(left):
            seen = frontier = {source}
            for hops in range(1, depth + 1):
                frontier = {j for i in frontier for j in graph[i]} - seen
                if not frontier:
                    break
                seen = seen | frontier
                for j in frontier & right:
                    add(source, j, f"bond_distance_{hops}")
    for i, j in pairs:
        add(i, j, "explicit")
    return result


def _nullable(value, cast=str):
    return None if pd.isna(value) else cast(value)


def _count(a, b):
    common = np.intersect1d(a, b, assume_unique=True).size
    return a.size * b.size - common * (common + 1) // 2


def radius_receipt(report):
    """Keep an auditable, bounded sample of the assignment in the host operation."""
    data = report["radius_assignment"]
    return {
        key: (value[:8] if isinstance(value, list) else value)
        for key, value in data.items()
    }


class _PairMinima:
    """Reduce the evaluated distance tiles before the signed-overlap filter."""

    def __init__(self, elements):
        self.hydrogen = np.isin(elements, ["H", "D", "T"])
        self.n_hydrogen = 0
        self.best = {
            "minimum_distance_ratio": None,
            "minimum_heavy_atom_ratio": None,
            "minimum_hydrogen_distance": None,
        }

    def update(self, a, b, keep, distances, sums):
        involves_h = self.hydrogen[a, None] | self.hydrogen[b]
        with_h = keep & involves_h
        self.n_hydrogen += int(with_h.sum())
        ratios = distances / sums
        for key, values, mask in (
            ("minimum_distance_ratio", ratios, keep),
            ("minimum_heavy_atom_ratio", ratios, keep & ~involves_h),
            ("minimum_hydrogen_distance", distances, with_h),
        ):
            if not mask.any():
                continue
            # The sorted axes give row-major argmin the same tie rule as
            # the lexicographic comparison between tiles.
            pos = np.argmin(np.where(mask, values, np.inf))
            row, col = divmod(int(pos), len(b))
            candidate = (
                float(values[row, col]),
                int(a[row]),
                int(b[col]),
                float(distances[row, col]),
                float(sums[row, col]),
            )
            if self.best[key] is None or candidate < self.best[key]:
                self.best[key] = candidate

    def report(self, screen, n_evaluated):
        result = dict(
            n_heavy_atom_pairs_evaluated=n_evaluated - self.n_hydrogen,
            n_hydrogen_pairs_evaluated=self.n_hydrogen,
        )
        for key, best in self.best.items():
            if best is None:
                result[key] = None
                continue
            _, i, j, distance, total = best
            result[key] = screen._witness(i, j, distance, total - distance)
            result[key].update(radius_sum_nm=total, distance_ratio=distance / total)
        return result


class StericScreen:
    """Share the same radii, fixed selections and exclusions across trial poses."""

    def __init__(
        self,
        system,
        selection,
        selection_2,
        *,
        structure_index,
        radius_definition,
        overlap_threshold,
        exclude_bonded_within,
        excluded_pairs,
        exception_pairs,
        include_hydrogens,
        mobile_selection,
        pbc,
        max_witnesses,
        syntax,
    ):
        from molsysmt.native import MolSys
        from molsysmt.physchem import get_atomic_radius, get_protor_vdw_radius
        from molsysmt.physchem.atoms.radius import vdw

        if not isinstance(system, MolSys):
            raise ArgumentError(
                "molecular_system", caller=_CALLER, message="Supply a native MolSys."
            )
        index = structure_index
        if system.structures is None or system.structures.coordinates is None:
            raise ArgumentError(
                "molecular_system",
                caller=_CALLER,
                message="Supply Cartesian coordinates.",
            )
        if index < 0 or index >= system.structures.n_structures:
            raise ArgumentError("structure_index", value=index, caller=_CALLER)
        state = _nullable(system._get_structure_chemical_state_indices([index])[0], int)
        self.topology = system.topology
        atoms = self.topology.atoms
        n = len(atoms)
        self.groups = atoms["group_index"].to_numpy(dtype=int, na_value=-1)
        self.elements = [str(x).capitalize() for x in atoms["atom_type"]]
        self.xyz = np.asarray(
            puw.get_value(
                system.structures.get_coordinates(structure_indices=[index]),
                to_unit="nm",
            )[0],
            dtype=float,
        )
        self.box = None
        if pbc:
            from molsysmt.pbc._whole_participants import validate_periodic_boxes

            boxes = system.structures.get_box(structure_indices=[index])
            if boxes is None:
                raise ArgumentError(
                    "pbc", caller=_CALLER, message="Periodic distances require a box."
                )
            boxes = np.asarray(puw.get_value(boxes, to_unit="nm"), dtype=float)
            validate_periodic_boxes(boxes, 1, caller=_CALLER)
            self.box = np.ascontiguousarray(boxes[0])
        a = _axis(system, selection, "selection", index, syntax)
        b = (
            a
            if selection_2 is None
            else _axis(system, selection_2, "selection_2", index, syntax)
        )
        if not include_hydrogens or radius_definition == "protor":
            hydrogen = np.isin(self.elements, ["H", "D", "T"])
            if include_hydrogens and (hydrogen[a].any() or hydrogen[b].any()):
                raise ArgumentError(
                    "include_hydrogens",
                    caller=_CALLER,
                    message="ProtOr includes implicit hydrogens. Set include_hydrogens=False or select heavy atoms only.",
                )
            a, b = a[~hydrogen[a]], b[~hydrogen[b]]
        self.axes = (a, b)
        self.mobile = None
        if mobile_selection is not None:
            mobile_selection = _axis(
                system, mobile_selection, "mobile_selection", index, syntax
            ).tolist()
            self.mobile = np.zeros(n, dtype=bool)
            self.mobile[mobile_selection] = True
        for name, pairs in (
            ("excluded_pairs", excluded_pairs),
            ("exception_pairs", exception_pairs),
        ):
            if any(i < 0 or j >= n for i, j in pairs):
                raise ArgumentError(name, caller=_CALLER)
        self.exceptions = set(exception_pairs)
        self.excluded = _exclusions(
            system, index, exclude_bonded_within, set(a), set(b), excluded_pairs
        )
        self.exclusion_counts = dict(
            explicit=0, bond_distance_1=0, bond_distance_2=0, bond_distance_3=0
        )
        for row in self.excluded.values():
            for reason in row.values():
                self.exclusion_counts[reason] += 1
        self.n_eligible = _count(a, b) - sum(self.exclusion_counts.values())
        self.cap = max_witnesses
        self.radii = np.full(n, np.nan)
        axis = np.union1d(a, b)
        by_element = {}
        assignment = None
        if radius_definition == "protor":
            # The stable inventory alone supplies no state-dependent sulfur inference.
            result = get_protor_vdw_radius(
                system if state is not None else self.topology,
                selection=axis,
                chemical_state=state if state is not None else "reference",
                return_report=True,
            )
            assignment = result["report"]
            for i, radius, source in zip(
                assignment["atom_indices"],
                assignment["radii_nm"],
                assignment["radius_sources"],
                strict=True,
            ):
                if radius > 0 and source != "unsupported":
                    self.radii[i] = radius
        else:
            known = [int(i) for i in axis if (vdw.get(self.elements[i]) or 0) > 0]
            if known:
                self.radii[known] = puw.get_value(
                    get_atomic_radius(
                        system, selection=known, definition=radius_definition
                    ),
                    to_unit="nm",
                )
                by_element = {self.elements[i]: float(self.radii[i]) for i in known}
        self.settings = dict(
            schema="molsysmt.steric_overlaps/1",
            method="sum_radii_minus_distance",
            structure_index=index,
            chemical_state_index=state,
            selection=a.tolist(),
            selection_2=b.tolist(),
            length_unit="nm",
            radius_definition=radius_definition,
            radii_nm_by_element=by_element,
            overlap_threshold_nm=float(puw.get_value(overlap_threshold, to_unit="nm")),
            comparison=">=",
            comparison_tolerance_nm=1e-12,
            exclude_bonded_within=exclude_bonded_within,
            excluded_pairs=[list(p) for p in excluded_pairs],
            exception_pairs=[list(p) for p in exception_pairs],
            include_hydrogens=include_hydrogens,
            hydrogen_model="as_supplied" if include_hydrogens else "heavy_atoms_only",
            mobile_selection=mobile_selection,
            pbc=pbc,
            box_nm=None if self.box is None else self.box.tolist(),
            max_witnesses=max_witnesses,
        )

        if assignment is not None:
            self.settings["radius_assignment"] = assignment
            self.settings["hydrogen_model"] = "implicit_protor"

    def _count_eligible(self, mask):
        """Count nonexcluded pairs with both endpoints in a subpopulation."""
        a, b = (axis[mask[axis]] for axis in self.axes)
        excluded = sum(
            1 for i, row in self.excluded.items() if mask[i] for j in row if mask[j]
        )
        return _count(a, b) - excluded

    def _role(self, i):
        if self.elements[i] in ("H", "D", "T"):
            return "hydrogen"
        g = self.groups[i]
        if g < 0 or str(self.topology.groups.iloc[g].group_type) != "amino acid":
            return "other"
        name = self.topology.atoms.iloc[i].atom_name
        return "backbone" if str(name) in {"N", "CA", "C", "O", "OXT"} else "side_chain"

    def _witness(self, i, j, distance, overlap, exclusion=None):
        ids = [i, j]
        atoms = [self.topology.atoms.iloc[k] for k in ids]
        groups = [int(self.groups[k]) if self.groups[k] >= 0 else None for k in ids]
        return dict(
            atom_indices=ids,
            atom_ids=[_nullable(atom.atom_id) for atom in atoms],
            atom_names=[_nullable(atom.atom_name) for atom in atoms],
            group_indices=groups,
            group_ids=[
                None if g is None else _nullable(self.topology.groups.iloc[g].group_id)
                for g in groups
            ],
            chain_indices=[_nullable(atom.chain_index, int) for atom in atoms],
            roles=[self._role(k) for k in ids],
            radii_nm=[_nullable(self.radii[k], float) for k in ids],
            distance_nm=distance,
            overlap_nm=overlap,
            mobile=None if self.mobile is None else self.mobile[ids].tolist(),
            exception=tuple(sorted(ids)) in self.exceptions,
            exclusion=exclusion,
        )

    def _tiles(self, xyz, left, right):
        shared = np.zeros(len(xyz), dtype=bool)
        shared[np.intersect1d(left, right, assume_unique=True)] = True
        for x in range(0, len(left), _TILE):
            a = left[x : x + _TILE]
            for y in range(0, len(right), _TILE):
                b = right[y : y + _TILE]
                keep = (a[:, None] != b) & ~(
                    (a[:, None] > b) & shared[a, None] & shared[b]
                )
                if self.excluded:
                    columns = {int(j): col for col, j in enumerate(b)}
                    for row, i in enumerate(a):
                        for j in self.excluded.get(i, ()):
                            if j in columns:
                                keep[row, columns[j]] = False
                if not keep.any():
                    continue
                if self.box is None:
                    distances = rust_backend.get_distances_single_structure(
                        xyz[a], xyz[b]
                    )
                else:
                    distances = rust_backend.get_mic_distances_single_structure(
                        xyz[a], xyz[b], self.box
                    )
                yield a, b, keep, distances

    def evaluate(self, xyz, *, pair_minima=False):
        from itertools import islice

        has_radius = np.isfinite(self.radii)
        finite_xyz = np.isfinite(xyz).all(axis=1)
        valid = has_radius & finite_xyz
        missing = {
            side: axis[~valid[axis]].tolist()
            for side, axis in zip(("A", "B"), self.axes, strict=True)
        }
        reasons = {
            side: {
                str(i): "unsupported_radius"
                if not has_radius[i]
                else "nonfinite_coordinates"
                for i in ids
            }
            for side, ids in missing.items()
        }
        left, right = (axis[valid[axis]] for axis in self.axes)
        excluded = sum(self.exclusion_counts.values())
        cutoff = (
            self.settings["overlap_threshold_nm"]
            - self.settings["comparison_tolerance_nm"]
        )
        maximum = None
        n_eval = n_hits = fixed = bad_distances = 0
        groups = set()
        affected = {"A": set(), "B": set()}
        top = []
        minima = _PairMinima(self.elements) if pair_minima else None
        for a, b, keep, distances in self._tiles(xyz, left, right):
            finite = np.isfinite(distances)
            if not finite.all():
                bad_distances += int(np.count_nonzero(keep & ~finite))
                keep &= finite
                if not keep.any():
                    continue
            sums = self.radii[a, None] + self.radii[b]
            if minima is not None:
                minima.update(a, b, keep, distances, sums)
            overlap = np.subtract(sums, distances, out=sums)
            n_eval += int(keep.sum())
            peak = float(np.max(overlap, where=keep, initial=-np.inf))
            maximum = peak if maximum is None else max(peak, maximum)
            mask = keep & (overlap >= cutoff)
            rows, cols = np.nonzero(mask)
            if not len(rows):
                continue
            i, j = a[rows], b[cols]
            n_hits += len(i)
            if self.mobile is not None:
                fixed += int(np.sum(~(self.mobile[i] | self.mobile[j])))
            g, h = self.groups[i], self.groups[j]
            affected["A"].update(g[g >= 0].tolist())
            affected["B"].update(h[h >= 0].tolist())
            known = (g >= 0) & (h >= 0)
            groups.update(
                zip(np.minimum(g, h)[known], np.maximum(g, h)[known], strict=True)
            )
            if self.cap:
                values = overlap[rows, cols]
                best = np.lexsort((j, i, -values))[: self.cap]
                candidates = (
                    (
                        -float(values[k]),
                        int(i[k]),
                        int(j[k]),
                        float(distances[rows[k], cols[k]]),
                    )
                    for k in best
                )
                top = list(islice(merge(top, candidates), self.cap))

        unassessed = self.n_eligible - n_eval
        radius_only = coordinates_only = 0
        if unassessed > bad_distances:
            # Both input checks passed for every attempted distance. Subtract
            # this intersection to isolate the pairs that fail just one check.
            attempted = n_eval + bad_distances
            radius_only = self._count_eligible(finite_xyz) - attempted
            coordinates_only = self._count_eligible(has_radius) - attempted
        unassessed_counts = dict(
            unsupported_radius=radius_only,
            nonfinite_coordinates=coordinates_only,
            unsupported_radius_and_nonfinite_coordinates=(
                unassessed - bad_distances - radius_only - coordinates_only
            ),
            nonfinite_distance=bad_distances,
        )
        blocked = (
            (i, j) for i in sorted(self.excluded) for j in sorted(self.excluded[i])
        )
        report = dict(
            **self.settings,
            status="partial" if any(missing.values()) or bad_distances else "evaluated",
            n_pairs_evaluated=n_eval,
            n_pairs_excluded=excluded,
            n_pairs_excluded_by_reason=self.exclusion_counts.copy(),
            n_pairs_unassessed=unassessed,
            n_pairs_unassessed_by_reason=unassessed_counts,
            unassessed_atom_indices=missing,
            unassessed_reasons=reasons,
            n_overlaps=n_hits,
            n_fixed_overlaps=None if self.mobile is None else fixed,
            n_overlapping_group_pairs=len(groups),
            overlapping_group_indices={
                side: sorted(ids) for side, ids in affected.items()
            },
            max_overlap_nm=maximum,
            witnesses=[self._witness(i, j, d, -v) for v, i, j, d in top],
            witnesses_truncated=n_hits > self.cap,
            excluded_witnesses=[
                self._witness(i, j, None, None, self.excluded[i][j])
                for i, j in islice(blocked, self.cap)
            ],
            excluded_witnesses_truncated=excluded > self.cap,
        )
        if minima is not None:
            report["pair_minima"] = minima.report(self, n_eval)
        return report
