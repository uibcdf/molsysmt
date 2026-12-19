"""Place nonperiodic mechanical particles from one native atom pose in nm."""

import numpy as np

from molsysmt._private.vector_normalization import unit_vectors


def _batches(groups, size):
    """Place independent rows in bulk and resolve chained sites in dependency order."""
    from molsysmt.native._particle_geometry import site_dependencies

    dependent = np.zeros(size, dtype=bool)
    for group in groups:
        dependent[group["site_indices"]] = True

    chained = {}
    for group in groups:
        needs_site = dependent[group["parent_indices"]].any(axis=1)
        if not needs_site.all():
            yield group, ~needs_site
        for row in np.flatnonzero(needs_site):
            chained[group["site_indices"][row]] = group, slice(row, row + 1)
    if chained:
        for site in site_dependencies(groups, dependent).static_order():
            if site in chained:
                yield chained[site]


def _place(group, rows, xyz):
    parents = xyz[group["parent_indices"][rows]]

    def weighted(name):
        return np.einsum("ij,ijk->ik", group[name][rows], parents)

    kind = group["kind"]
    if kind == "weighted_average":
        return weighted("weights")
    if kind == "out_of_plane":
        origin = parents[:, 0]
        arms = parents[:, 1:] - origin[:, None]
        normal = np.cross(arms[:, 0], arms[:, 1])
        return (
            origin
            + np.einsum("ij,ijk->ik", group["weights"][rows], arms)
            + group["cross_weight"][rows, None] * normal
        )
    if kind == "cartesian_symmetry":
        return (
            np.einsum("ijk,ik->ij", group["matrix"][rows], parents[:, 0])
            + group["translation"][rows]
        )

    if kind != "local_coordinates":
        raise ValueError(f"Unsupported virtual site kind {kind!r}.")
    # Axial sites can have two parents and no transverse direction.
    origin = weighted("origin_weights")
    local = group["local_position"][rows]
    displaced = np.any(local != 0, axis=1)
    transverse = np.any(local[:, 1:] != 0, axis=1)
    if not displaced.any():
        return origin
    x = weighted("x_weights")
    try:
        x[displaced] = unit_vectors(x[displaced])
        if transverse.any():
            u = x[transverse]
            v = unit_vectors(weighted("y_weights")[transverse])
            normal = np.cross(u, v)
            # A few rounding errors can turn parallel arms into a spurious axis.
            # With unit arms the length is |sin(angle)|, independent of scale.
            if np.any(np.linalg.norm(normal, axis=1) <= 8 * np.finfo(float).eps):
                return None
            z = unit_vectors(normal)
    except ValueError:
        return None
    origin[displaced] += local[displaced, 0, None] * x[displaced]
    if transverse.any():
        y = np.cross(z, u)
        origin[transverse] += (
            local[transverse, 1, None] * y + local[transverse, 2, None] * z
        )
    return origin


def particle_positions_nm(block, atoms):
    """Compute the entire validated particle pose or identify unavailable geometry."""
    groups = block["virtual_sites"]
    if any(group["kind"] == "fractional_symmetry" for group in groups):
        return None, "fractional_symmetry_requires_box"
    xyz = np.empty((len(block["mass"]), 3))
    xyz[block["atom_to_particle"]] = atoms
    try:
        with np.errstate(invalid="raise", over="raise", divide="raise"):
            for group, rows in _batches(groups, len(xyz)):
                positions = _place(group, rows, xyz)
                if positions is None:
                    return None, "undefined_virtual_site_direction"
                xyz[group["site_indices"][rows]] = positions
    except FloatingPointError:
        return None, "nonfinite_particle_position"
    if not np.isfinite(xyz).all():
        return None, "nonfinite_particle_position"
    return xyz, None
