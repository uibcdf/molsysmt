"""Find the support of every query position on the global affine alignment graph."""

import math

# State bits double as masks of tied predecessors. Rows consume reference
# letters, columns consume query letters, as in aligner.align(reference, query).
_PAIR, _REFERENCE, _QUERY = 1, 2, 4
_SCALE = 10
_MATCH, _OPEN, _EXTEND = 10, -5, -1


def compatible_profile(aligner, query_length, reference_length):
    """Check the actual provider profile before making an integer score proof."""
    if (
        aligner.mode != "global"
        or aligner.algorithm != "Gotoh global alignment algorithm"
        or aligner.substitution_matrix is not None
        or aligner.wildcard is not None
        or aligner.match_score != _MATCH / _SCALE
        or aligner.mismatch_score != 0.0
    ):
        return False
    for direction, legacy in (("insertion", "target"), ("deletion", "query")):
        for location in ("left", "internal", "right"):
            for kind, score in (("open", _OPEN), ("extend", _EXTEND)):
                name = f"{kind}_{location}_{direction}_score"
                if not hasattr(aligner, name):
                    name = f"{legacy}_{location}_{kind}_gap_score"
                expected = score / _SCALE if location == "internal" else 0.0
                if getattr(aligner, name, None) != expected:
                    return False
    # Free ends and nonnegative pair scores bound a best prefix between
    # -0.5 and the shorter length. Allow two ulps per step for each path.
    error = (
        4
        * (query_length + reference_length + 1)
        * math.ulp(float(min(query_length, reference_length) + 2))
    )
    return error < aligner.epsilon < 1 / _SCALE - error


def _best(paired, reference, query):
    """Keep every maximizing state, including ties between opposite gaps."""
    best = max(paired, reference, query)
    mask = (
        (_PAIR if paired == best else 0)
        | (_REFERENCE if reference == best else 0)
        | (_QUERY if query == best else 0)
    )
    return best, mask


def _trace(query, reference):
    """Score with rolling rows. Store one predecessor byte per state and cell."""
    width = len(query) + 1
    size = (len(reference) + 1) * width
    pair_trace, ref_trace, query_trace = (bytearray(size) for _ in range(3))
    impossible = -math.inf
    previous = [(0, impossible, impossible)] + [(impossible, impossible, 0)] * len(
        query
    )
    for j in range(1, width):
        query_trace[j] = _PAIR if j == 1 else _QUERY
    for i, ref_letter in enumerate(reference, 1):
        start = i * width
        ref_trace[start] = _PAIR if i == 1 else _REFERENCE
        row = [(impossible, 0, impossible)]
        # A query-only step on the last row extends the free right end.
        h_open, h_extend = (0, 0) if i == len(reference) else (_OPEN, _EXTEND)
        for j, letter in enumerate(query, 1):
            cell = start + j
            diagonal, pair_trace[cell] = _best(*previous[j - 1])
            v_open, v_extend = (0, 0) if j == len(query) else (_OPEN, _EXTEND)
            p, r, q = previous[j]
            vertical, ref_trace[cell] = _best(p + v_open, r + v_extend, q + v_open)
            p, r, q = row[-1]
            horizontal, query_trace[cell] = _best(p + h_open, r + h_open, q + h_extend)
            row.append(
                (
                    diagonal + (_MATCH if letter == ref_letter else 0),
                    vertical,
                    horizontal,
                )
            )
        previous = row
    score, terminal = _best(*previous[-1])
    return score / _SCALE, terminal, pair_trace, ref_trace, query_trace


def optimal_support(query, reference):
    """Visit each optimal state at most once and collect its query consumption."""
    score, terminal, pair_trace, ref_trace, query_trace = _trace(query, reference)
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
