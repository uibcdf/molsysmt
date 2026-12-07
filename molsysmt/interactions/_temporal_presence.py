"""Reduce filtered sparse occurrence columns over their evaluated structure axis."""

from collections import Counter
from copy import deepcopy
from math import fsum

import numpy as np


def normalize_weights(weights, caller=None):
    if weights is None:
        return None
    values = np.asarray(weights)
    if (
        values.ndim != 1
        or values.dtype.kind not in "iuf"
        or any(isinstance(value, (bool, np.bool_)) for value in weights)
        or not np.isfinite(values).all()
        or np.any(values < 0)
        or np.any(values > np.finfo(np.float64).max)
    ):
        raise ValueError("weights must contain finite nonnegative numbers")
    return values.astype(np.float64, copy=False)


def _pair(result, relation, groups):
    begin, end = result.relation_participant_offsets[relation : relation + 2]
    pair = set()
    for participant in range(begin, end):
        first, last = result.participant_atom_offsets[participant : participant + 2]
        atom_groups = groups[result.participant_atoms[first:last]]
        if (
            not len(atom_groups)
            or atom_groups[0] < 0
            or np.any(atom_groups != atom_groups[0])
        ):
            return None
        pair.add(int(atom_groups[0]))
    return tuple(sorted(pair)) if len(pair) == 2 else None


def temporal_presence(result, requested, weights, groups, pair, offset, limit):
    from ._frame_validity import _FrameFilteredInteractions

    if weights is None:
        weights = np.ones(result.n_structures, dtype=np.float64)
    elif len(weights) != result.n_structures:
        raise ValueError("weights must contain one value for each local structure")
    if groups is not None and (
        groups.shape != (result.n_atoms,) or np.any(groups < -1)
    ):
        raise ValueError(
            "atom_group_indices must contain one local group index or -1 for each atom"
        )
    if pair is not None:
        if (
            groups is None
            or pair.shape != (2,)
            or pair[0] < 0
            or pair[1] < 0
            or pair[0] == pair[1]
            or not np.isin(pair, groups).all()
        ):
            raise ValueError(
                "group_pair requires two distinct group indices assigned by atom_group_indices"
            )
        pair = tuple(sorted(int(group) for group in pair))

    evaluated = requested[np.isin(requested, result._coverage)]
    # Read only active rows on virtual invalidated or replaced analyses. Their
    # full-column properties pack all measurements and all surviving frames.
    query = result
    if len(evaluated) != len(result._coverage) or isinstance(
        result, _FrameFilteredInteractions
    ):
        query = result.query(structure_indices=evaluated, skip_digestion=True)
    try:
        denominator = fsum(weights[index] for index in evaluated)
    except OverflowError as error:
        raise ValueError("The sum of evaluated weights must be finite") from error
    frame_counts = {}
    contributing_relations = {}
    relations_by_structure = {}
    relations = {}
    excluded = 0
    positions = query._positions
    for first in range(0, len(positions), 65_536):
        window = positions[first : first + 65_536]
        for frame, relation in zip(
            query.occurrence_structures[window].tolist(),
            query.occurrence_relations[window].tolist(),
            strict=True,
        ):
            if relation not in relations:
                relations[relation] = (
                    _pair(query, relation, groups)
                    if groups is not None
                    else (relation,)
                )
            key = relations[relation]
            if key is None:
                excluded += 1
            elif pair is None or pair == key:
                frame_counts.setdefault(key, Counter())[frame] += 1
                contributing_relations.setdefault(key, set()).add(relation)
                if pair is not None:
                    relations_by_structure.setdefault(frame, set()).add(relation)

    if pair is not None and pair not in frame_counts:
        frame_counts[pair] = Counter()
        contributing_relations[pair] = set()
    keys = sorted(frame_counts)
    rows = []
    for key in keys[offset : offset + limit]:
        counts = frame_counts[key]
        numerator = fsum(weights[frame] for frame in counts)
        row = {
            "relation_indices": sorted(contributing_relations[key]),
            "n_present": len(counts),
            "numerator": numerator,
            "fraction": numerator / denominator if denominator else None,
        }
        if groups is not None:
            row["group_indices"] = list(key)
        if pair is not None:
            row["observation_counts"] = dict(counts)
            row["relations_by_structure"] = {
                frame: sorted(indices)
                for frame, indices in relations_by_structure.items()
            }
        rows.append(row)
    return {
        "source_id": result.source_id,
        "method": result.method,
        "parameters": deepcopy(result.parameters),
        "software": dict(result.software),
        "measure_units": dict(result.measure_units),
        "evaluation_scope": result.evaluation_scope,
        "structure_indices": requested,
        "structure_source_indices": result.structure_source_indices[requested].copy(),
        "evaluated_structure_indices": evaluated.copy(),
        "weights": weights[requested].copy(),
        "denominator": denominator,
        "n_unprojectable_occurrences": excluded,
        "offset": offset,
        "total": len(keys),
        "next_offset": offset + limit if limit and offset + limit < len(keys) else None,
        "rows": rows,
    }
