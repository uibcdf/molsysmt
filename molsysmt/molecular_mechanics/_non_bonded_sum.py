"""Accumulate effective Coulomb and Lennard-Jones pair terms in bounded tiles."""

import numpy as np

from ._pair_parameters import mix

# OpenMM 8.6 Reference, SimTKOpenMMRealType.h (kJ nm per mol e^2).
_COULOMB = 1 / (
    4 * np.pi * (1e-6 * 8.8541878128e-12 / (1.602176634e-19**2 * 6.02214076e23))
)
_TILE = 256


def partition_axis(rows):
    """Flatten ordered particle sets and retain their output cell indices."""
    indices = np.concatenate([np.asarray(row, dtype=np.intp) for row in rows])
    bins = np.repeat(np.arange(len(rows)), [len(row) for row in rows])
    return indices, bins


def partition_exceptions(exceptions, a, b, *, inverse=None, internal=False):
    """Place validated exceptions on the tiled particle axes."""
    left, right = ({int(atom): i for i, atom in enumerate(axis)} for axis in (a, b))
    tiles = {}
    excluded, modified, replacements = [], [], []
    for first, second, silent, values in exceptions:
        if inverse is None:
            x, y = int(first), int(second)
        else:
            x, y = int(inverse[first]), int(inverse[second])
        if not internal and x in right:
            x, y = y, x
        if x not in left or y not in right:
            continue
        i, j = left[x], right[y]
        if internal and i > j:
            i, j = j, i
            x, y = y, x
        # Both kinds replace the ordinary pair before computing its distance.
        tiles.setdefault((i // _TILE, j // _TILE), []).append((i % _TILE, j % _TILE))
        if silent:
            excluded.append([x, y])
        else:
            modified.append([x, y])
            replacements.append((i, j, *values))
    return sorted(excluded), sorted(modified), tiles, replacements


def _terms(distance, charge, sigma, epsilon, recipe=None):
    if not np.isfinite(distance).all() or np.any(distance <= 0):
        raise FloatingPointError
    inverse = 1 / distance
    sixth = (sigma * inverse) ** 6
    lj = 4 * epsilon * sixth * (sixth - 1)
    factor = inverse
    if recipe is not None and recipe["cutoff_distance_nm"] is not None:
        cutoff = recipe["cutoff_distance_nm"]
        dielectric = recipe["reaction_field_dielectric"]
        scale = 1 / (2 * dielectric + 1)
        factor = (
            inverse
            + distance**2 * (dielectric - 1) * scale / cutoff**3
            - 3 * dielectric * scale / cutoff
        )
        switch = recipe["switching_distance_nm"]
        if switch is not None:
            t = np.maximum((distance - switch) / (cutoff - switch), 0)
            lj *= 1 + t**3 * (-10 + t * (15 - 6 * t))
    return _COULOMB * charge * factor, lj


def sum_pair_terms(
    xyz,
    parameters,
    axes,
    tiles,
    replacements,
    recipe,
    shape,
    *,
    count_cells=False,
    internal=False,
):
    """Sum pair terms in bounded tiles, using only the upper triangle internally."""
    (a, rows), (b, cols) = axes
    matrices = np.zeros((2, *shape))
    cutoff = recipe["cutoff_distance_nm"]
    rule = recipe.get("combining_rule", "lorentz-berthelot")
    n_normal = 0
    evaluated_cells = None
    if count_cells:
        evaluated_cells = np.zeros(shape, dtype=np.int64)
        excluded_cells = np.zeros_like(evaluated_cells)
        modified_cells = np.zeros_like(evaluated_cells)
        # The tiles hold both kinds of exceptions. Subtract the modified
        # ones below so only true exclusions remain.
        for (u, v), pairs in tiles.items():
            for i, j in pairs:
                excluded_cells[rows[u * _TILE + i], cols[v * _TILE + j]] += 1

    def add(i, j, terms):
        bins = (rows[i], cols[j])
        for matrix, term in zip(matrices, terms, strict=True):
            np.add.at(matrix, bins, term)
        if evaluated_cells is not None:
            np.add.at(evaluated_cells, bins, 1)

    for u in range(0, len(a), _TILE):
        x = xyz[a[u : u + _TILE]]
        for v in range(u if internal else 0, len(b), _TILE):
            delta = x[:, None, :] - xyz[b[v : v + _TILE]]
            d2 = np.einsum("ijk,ijk->ij", delta, delta)
            use = np.ones(d2.shape, dtype=bool) if cutoff is None else d2 < cutoff**2
            if internal and u == v:
                use = np.triu(use, k=1)
            for i, j in tiles.get((u // _TILE, v // _TILE), ()):
                use[i, j] = False
            i, j = np.nonzero(use)
            if not len(i):
                continue
            r = np.sqrt(d2[i, j])
            i += u
            j += v
            ordinary = mix(parameters[a[i]].T, parameters[b[j]].T, rule)
            add(i, j, _terms(r, *ordinary, recipe))
            n_normal += len(i)

    if replacements:
        i, j, q, s, e = zip(*replacements, strict=True)
        i, j = np.array(i), np.array(j)
        r = np.linalg.norm(xyz[a[i]] - xyz[b[j]], axis=1)
        # OpenMM exceptions bypass the cutoff, reaction field and LJ switch.
        add(i, j, _terms(r, np.array(q), np.array(s), np.array(e)))
        if evaluated_cells is not None:
            np.add.at(modified_cells, (rows[i], cols[j]), 1)
            excluded_cells -= modified_cells
    arrays = (*matrices, matrices[0] + matrices[1])
    if not all(np.isfinite(x).all() for x in arrays):
        raise FloatingPointError
    cells = None
    if evaluated_cells is not None:
        outside = np.multiply.outer(
            np.bincount(rows, minlength=shape[0]), np.bincount(cols, minlength=shape[1])
        )
        outside -= evaluated_cells
        outside -= excluded_cells
        cells = dict(
            n_evaluated=evaluated_cells.tolist(),
            n_excluded=excluded_cells.tolist(),
            n_outside_cutoff=outside.tolist(),
            n_modified=modified_cells.tolist(),
        )
    return arrays, n_normal + len(replacements), cells
