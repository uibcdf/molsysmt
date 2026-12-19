"""Distance constraints and ordered definitions of dependent particles."""

from graphlib import CycleError, TopologicalSorter

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest.argument._correspondence_axes import flat_axis

from ._mechanical_vectors import (
    hash_vectors,
    normalize_vectors,
    particle_rows,
    validate_vectors,
)

FIELDS = {"distance_constraints", "virtual_sites"}
_DISTANCE = {"distance": "nm"}
# Plain numeric columns and unit-bearing columns, in digest order.
_SITES = {
    "weighted_average": (("weights",), {}),
    "out_of_plane": (("weights",), {"cross_weight": "1/nm"}),
    "local_coordinates": (
        ("origin_weights", "x_weights", "y_weights"),
        {"local_position": "nm"},
    ),
    "cartesian_symmetry": (("matrix",), {"translation": "nm"}),
    "fractional_symmetry": (("matrix", "translation"), {}),
}
_TOL = 1e-6


def _constraints(value, caller):
    if type(value) is not dict or (
        value and set(value) != {"particle_indices", "distance"}
    ):
        raise ValueError(
            "Supply distance_constraints as {} or particle_indices and distance."
        )
    if not value:
        return dict(
            units=_DISTANCE.copy(),
            particle_indices=np.empty((0, 2), dtype=np.int64),
            distance=np.empty(0),
        )
    return dict(
        units=_DISTANCE.copy(),
        particle_indices=particle_rows(value["particle_indices"], 2, caller),
        **normalize_vectors(value, _DISTANCE),
    )


def _site_layout(group):
    if (
        type(group) is not dict
        or type(group.get("kind")) is not str
        or group["kind"] not in _SITES
    ):
        raise ValueError(f"Use one of the virtual site kinds {tuple(_SITES)}.")
    return _SITES[group["kind"]]


def _numbers(value, field):
    if isinstance(value, (list, tuple)):
        # Inspect leaves before NumPy can cast mixed Boolean and numeric input.
        raw = np.asarray(value, dtype=object)
        if any(
            isinstance(x, (bool, np.bool_))
            or not isinstance(x, (int, float, np.integer, np.floating))
            for x in raw.flat
        ):
            raise ValueError(f"Use plain numeric values for {field}.")
    elif type(value) is not np.ndarray or value.dtype.kind not in "iuf":
        raise ValueError(f"Use a plain numerical array for {field}.")
    return np.array(value, dtype=np.float64, copy=True)


def _site_table(group, caller):
    plain, units = _site_layout(group)
    if set(group) != {"kind", "site_indices", "parent_indices", *plain, *units}:
        raise ValueError(
            f"Supply site_indices, parent_indices and {(*plain, *units)} for {group['kind']}."
        )
    sites = group["site_indices"]
    parents = group["parent_indices"]
    if (
        np.ndim(sites) != 1
        or np.ma.isMaskedArray(sites)
        or not len(sites)
        or np.ndim(parents) != 2
    ):
        raise ValueError(
            "Supply a nonempty site index vector and a rectangular parent matrix."
        )
    return dict(
        kind=group["kind"],
        units=units.copy(),
        site_indices=flat_axis(sites, "particle_parameters", caller),
        parent_indices=particle_rows(parents, np.shape(parents)[1], caller),
        **{field: _numbers(group[field], field) for field in plain},
        **normalize_vectors(group, units),
    )


def normalize(value, block, caller):
    """Stage independent families without treating missing information as zero."""
    if "distance_constraints" in value:
        block["distance_constraints"] = _constraints(
            value["distance_constraints"], caller
        )
    if "virtual_sites" in value:
        groups = value["virtual_sites"]
        if not isinstance(groups, (list, tuple)):
            raise ValueError("Supply virtual_sites as an ordered list of tables.")
        block["virtual_sites"] = [_site_table(g, caller) for g in groups]


def _check_indices(array, n_particles, rank):
    if (
        type(array) is not np.ndarray
        or array.dtype != np.int64
        or array.ndim != rank
        or np.any(array < 0)
        or np.any(array >= n_particles)
    ):
        raise ValueError(
            "Use in-range integer particle indices for constraints and virtual sites."
        )


def _check_constraints(table, n_particles):
    if type(table) is not dict or set(table) != {
        "units",
        "particle_indices",
        "distance",
    }:
        raise ValueError("Invalid distance constraint table.")
    pairs = table["particle_indices"]
    _check_indices(pairs, n_particles, 2)
    if (
        pairs.shape[1] != 2
        or np.any(pairs[:, 0] == pairs[:, 1])
        or len(np.unique(np.sort(pairs, axis=1), axis=0)) != len(pairs)
    ):
        raise ValueError(
            "Use distinct endpoints and one constraint per unordered particle pair."
        )
    validate_vectors(table, _DISTANCE, len(pairs))
    if np.any(table["distance"] <= 0):
        raise ValueError("Constraint distances must be positive.")


def check_triangle(distances):
    """Require three distances to define a nondegenerate triangle."""
    a, b, c = sorted(distances)
    if a + b <= c:
        raise ValueError("Three fixed distances must form a nondegenerate triangle.")


def constrained_harmonics(block):
    """Count directly fixed harmonic rows in a complete nonperiodic particle block."""
    constraints = block["distance_constraints"]
    targets = {}
    for (i, j), distance in zip(
        constraints["particle_indices"], constraints["distance"], strict=True
    ):
        targets[i, j] = targets[j, i] = distance

    bonds = angles = 0
    if targets:
        for i, j in block["harmonic_bonds"]["particle_indices"]:
            if (i, j) in targets:
                bonds += 1
        for i, j, k in block["harmonic_angles"]["particle_indices"]:
            if (i, j) in targets and (j, k) in targets and (i, k) in targets:
                check_triangle((targets[i, j], targets[j, k], targets[i, k]))
                angles += 1
    return dict(
        n_constrained_harmonic_bonds=bonds, n_constrained_harmonic_angles=angles
    )


def _check_shape(table, field, shape):
    array = table[field]
    if (
        type(array) is not np.ndarray
        or array.dtype != np.float64
        or array.shape != shape
        or not np.isfinite(array).all()
    ):
        raise ValueError(f"Expected finite {field} values with shape {shape}.")


def _weight_sum(weights, expected):
    if not np.allclose(weights.sum(axis=1), expected, atol=_TOL, rtol=0):
        raise ValueError(f"Virtual site weights must sum to {expected}.")


def _check_site_table(group, mass):
    plain, units = _site_layout(group)
    if (
        set(group)
        != {"kind", "units", "site_indices", "parent_indices", *plain, *units}
        or type(group["units"]) is not dict
        or group["units"] != units
        or any(type(v) is not str for v in group["units"].values())
    ):
        raise ValueError("Invalid virtual site columns or units.")
    sites, parents = group["site_indices"], group["parent_indices"]
    _check_indices(sites, len(mass), 1)
    _check_indices(parents, len(mass), 2)
    n, width = parents.shape
    if (
        not n
        or n != len(sites)
        or np.any(mass[sites] != 0)
        or np.any(parents == sites[:, None])
        or np.any(np.diff(np.sort(parents, axis=1), axis=1) == 0)
    ):
        raise ValueError(
            "Each virtual site needs zero mass and distinct parents other than itself."
        )
    kind = group["kind"]
    if kind == "weighted_average":
        if width not in (2, 3):
            raise ValueError("Use two or three parents for a weighted average.")
        _check_shape(group, "weights", (n, width))
        _weight_sum(group["weights"], 1)
    elif kind == "out_of_plane":
        if width != 3:
            raise ValueError("An out-of-plane site needs three ordered parents.")
        _check_shape(group, "weights", (n, 2))
        _check_shape(group, "cross_weight", (n,))
    elif kind == "local_coordinates":
        if width < 2:
            raise ValueError("A local frame needs at least two parents.")
        for key in plain:
            _check_shape(group, key, (n, width))
            _weight_sum(group[key], 1 if key == "origin_weights" else 0)
        _check_shape(group, "local_position", (n, 3))
        # Only axial offsets can be defined by two parents.
        pos = group["local_position"]
        x, y = group["x_weights"], group["y_weights"]
        if np.any(np.any(pos != 0, axis=1) & ~np.any(x != 0, axis=1)):
            raise ValueError("A displaced local site needs a nonzero x direction.")
        off_axis = np.any(pos[:, 1:] != 0, axis=1)
        if off_axis.any() and (
            width < 3
            or np.any(
                np.linalg.matrix_rank(np.stack([x[off_axis], y[off_axis]], axis=1)) < 2
            )
        ):
            raise ValueError("Off-axis positions require independent local directions.")
    else:
        if width != 1:
            raise ValueError("Symmetry sites require one parent.")
        _check_shape(group, "matrix", (n, 3, 3))
        _check_shape(group, "translation", (n, 3))
        rotation = group["matrix"]
        if not np.allclose(
            rotation @ rotation.swapaxes(1, 2), np.eye(3), rtol=0, atol=_TOL
        ):
            raise ValueError("Symmetry matrices must be orthogonal.")


def validate(block):
    """Check the joint particle graph without requiring coordinates or a box."""
    mass = block["mass"]
    constraints = block.get("distance_constraints")
    if "distance_constraints" in block:
        _check_constraints(constraints, len(mass))
    if "virtual_sites" not in block:
        return
    groups = block["virtual_sites"]
    if type(groups) is not list:
        raise ValueError("Invalid virtual site collection.")
    dependent = np.zeros(len(mass), dtype=bool)
    for group in groups:
        _check_site_table(group, mass)
        sites = group["site_indices"]
        if dependent[sites].any() or len(np.unique(sites)) != len(sites):
            raise ValueError("A particle can have only one virtual site definition.")
        dependent[sites] = True
    if constraints is not None and dependent[constraints["particle_indices"]].any():
        raise ValueError("A distance constraint cannot act on a dependent site.")
    try:
        site_dependencies(groups, dependent).prepare()
    except CycleError as error:
        raise ValueError("Virtual site dependencies contain a cycle.") from error


def site_dependencies(groups, dependent):
    """Build the dependency order only for site-to-site links."""
    # Ordinary water tables need no Python graph. Only visit site-to-site edges.
    graph = TopologicalSorter()
    for group in groups:
        parents = group["parent_indices"]
        rows, cols = np.nonzero(dependent[parents])
        for i, j in zip(rows, cols, strict=True):
            graph.add(int(group["site_indices"][i]), int(parents[i, j]))
    return graph


def public_values(block, values):
    """Detach all columns and restore units for physical offsets and targets."""
    if "distance_constraints" in block:
        c = block["distance_constraints"]
        values["distance_constraints"] = dict(
            particle_indices=c["particle_indices"].copy(),
            distance=puw.quantity(c["distance"].copy(), "nm"),
        )
    if "virtual_sites" in block:
        groups = []
        for g in block["virtual_sites"]:
            plain, units = _site_layout(g)
            groups.append(
                dict(
                    kind=g["kind"],
                    **{
                        key: g[key].copy()
                        for key in ("site_indices", "parent_indices", *plain)
                    },
                    **{
                        key: puw.quantity(g[key].copy(), unit)
                        for key, unit in units.items()
                    },
                )
            )
        values["virtual_sites"] = groups


def update_evidence(digest, facts, block):
    if "distance_constraints" in block:
        table = block["distance_constraints"]
        digest.update(b"distance_constraints")
        hash_vectors(digest, table, ("particle_indices", "distance"))
        facts["n_distance_constraints"] = len(table["distance"])
    if "virtual_sites" in block:
        groups = block["virtual_sites"]
        digest.update(b"virtual_sites")
        digest.update(len(groups).to_bytes(8, "little"))
        counts = {}
        for g in groups:
            kind = g["kind"]
            counts[kind] = counts.get(kind, 0) + len(g["site_indices"])
            plain, units = _site_layout(g)
            digest.update(kind.encode("ascii"))
            hash_vectors(digest, g, ("site_indices", "parent_indices", *plain, *units))
        facts.update(
            n_virtual_sites=sum(counts.values()), virtual_site_kind_counts=counts
        )
