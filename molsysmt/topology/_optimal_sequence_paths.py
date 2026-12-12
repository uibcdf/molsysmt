"""Find the support of every query position on the global affine alignment graph."""

import math

import numpy as np

from ._alignment_scoring import DEFAULT, SCALE

# State bits double as masks of tied predecessors. Rows consume reference
# letters, columns consume query letters, as in aligner.align(reference, query).
_PAIR, _REFERENCE, _QUERY = 1, 2, 4


def compatible_profile(aligner, query_length, reference_length, profile=DEFAULT):
    """Check the actual provider profile before making an integer score proof."""
    if (
        aligner.mode != "global"
        or aligner.algorithm != "Gotoh global alignment algorithm"
        or aligner.wildcard is not None
    ):
        return False
    matrix = aligner.substitution_matrix
    if profile.matrix is None:
        if (
            matrix is not None
            or aligner.match_score != 1.0
            or aligner.mismatch_score != 0.0
        ):
            return False
    elif (
        matrix is None
        or matrix.alphabet != profile.matrix.alphabet
        or not np.array_equal(matrix, profile.matrix)
    ):
        return False
    for direction, legacy in (("insertion", "target"), ("deletion", "query")):
        for location in ("left", "internal", "right"):
            terms = profile.internal if location == "internal" else profile.ends
            for kind, score in zip(("open", "extend"), terms, strict=True):
                name = f"{kind}_{location}_{direction}_score"
                if not hasattr(aligner, name):
                    name = f"{legacy}_{location}_{kind}_gap_score"
                if getattr(aligner, name, None) != score / SCALE:
                    return False
    if matrix is not None:
        # BLOSUM62 integers and half-unit gaps are binary-exact throughout
        # every allocatable grid. Distinct scores differ by at least 0.5.
        return 0 < aligner.epsilon < 0.5
    # Free ends and nonnegative pair scores bound a best prefix between
    # -0.5 and the shorter length. Allow two ulps per step for each path.
    steps = query_length + reference_length + 1
    bound = min(query_length, reference_length) + 2 if profile == DEFAULT else steps
    error = 4 * steps * math.ulp(float(bound))
    return error < aligner.epsilon < 1 / SCALE - error


def _best(paired, reference, query):
    """Keep every maximizing state, including ties between opposite gaps."""
    best = max(paired, reference, query)
    mask = (
        (_PAIR if paired == best else 0)
        | (_REFERENCE if reference == best else 0)
        | (_QUERY if query == best else 0)
    )
    return best, mask


def _trace(query, reference, profile):
    """Score with rolling rows. Store one predecessor byte per state and cell."""
    width = len(query) + 1
    size = (len(reference) + 1) * width
    pair_trace, ref_trace, query_trace = (bytearray(size) for _ in range(3))
    impossible = -math.inf
    ends = profile.ends
    end_open, end_extend = ends
    previous = [(0, impossible, impossible)]
    for j in range(1, width):
        previous.append((impossible, impossible, end_open + (j - 1) * end_extend))
        query_trace[j] = _PAIR if j == 1 else _QUERY
    matrix = profile.matrix
    substitutions = {}
    if matrix is not None:
        query_letters = set(query)
        substitutions = {
            a: {b: int(matrix[a, b]) * SCALE for b in query_letters}
            for a in set(reference)
        }
    for i, ref_letter in enumerate(reference, 1):
        start = i * width
        ref_trace[start] = _PAIR if i == 1 else _REFERENCE
        row = [(impossible, end_open + (i - 1) * end_extend, impossible)]
        scores = substitutions.get(ref_letter)
        h_open, h_extend = ends if i == len(reference) else profile.internal
        for j, letter in enumerate(query, 1):
            cell = start + j
            diagonal, pair_trace[cell] = _best(*previous[j - 1])
            v_open, v_extend = ends if j == len(query) else profile.internal
            p, r, q = previous[j]
            vertical, ref_trace[cell] = _best(p + v_open, r + v_extend, q + v_open)
            p, r, q = row[-1]
            horizontal, query_trace[cell] = _best(p + h_open, r + h_open, q + h_extend)
            pair = (
                scores[letter]
                if scores is not None
                else (SCALE if letter == ref_letter else 0)
            )
            row.append((diagonal + pair, vertical, horizontal))
        previous = row
    score, terminal = _best(*previous[-1])
    return score / SCALE, terminal, pair_trace, ref_trace, query_trace


def optimal_support(query, reference, profile=DEFAULT):
    """Visit each optimal state at most once and collect its query consumption."""
    score, terminal, pair_trace, ref_trace, query_trace = _trace(
        query, reference, profile
    )
    width = len(query) + 1
    active = bytearray(len(pair_trace))
    active[-1] = terminal
    partner = [None] * len(query)
    counts = [0] * len(query)
    gaps = [False] * len(query)
    # A locally optimal prefix only counts if it reaches an optimal terminal.
    # Every edge points to a lower offset, so one reverse traversal suffices.
    for cell in range(len(active) - 1, 0, -1):
        mask = active[cell]
        if not mask:
            continue
        i, j = divmod(cell, width)
        if mask & _PAIR:
            partner[j - 1] = i - 1
            counts[j - 1] += 1
            active[cell - width - 1] |= pair_trace[cell]
        if mask & _QUERY:
            gaps[j - 1] = True
            active[cell - 1] |= query_trace[cell]
        if mask & _REFERENCE:
            active[cell - width] |= ref_trace[cell]
    if active[0] != _PAIR or any(
        n == 0 and not gap for n, gap in zip(counts, gaps, strict=True)
    ):
        raise RuntimeError("Incomplete traversal of the optimal alignment graph.")
    return score, partner, counts, gaps
