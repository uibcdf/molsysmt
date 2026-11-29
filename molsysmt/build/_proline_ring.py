"""Generate proline puckers with closed covalent bonds and fixed anchors."""

import numpy as np

from .build_peptide import _angle_degrees, _dihedral_degrees, _orthogonal_unit

RING_ANGLE_TOLERANCE_DEGREES = 15.0
RING_TORSION_TOLERANCE_DEGREES = 30.0
AMIDE_DIRECTION_TOLERANCE_DEGREES = 20.0
_CIRCLE_SAMPLES = 72


def _circle(first, second, radius_first, radius_second, guess):
    """Sample the intersection of two spheres, in the anchored local frame."""
    direction = second - first
    span = np.linalg.norm(direction)
    if span <= 1e-8 or not (
        abs(radius_first - radius_second) < span < radius_first + radius_second
    ):
        return np.empty((0, 3))
    axis = direction / span
    axial = (radius_first**2 - radius_second**2 + span**2) / (2.0 * span)
    center = first + axial * axis
    radius = np.sqrt(max(0.0, radius_first**2 - axial**2))
    offset = guess - center
    offset -= (offset @ axis) * axis
    norm = np.linalg.norm(offset)
    radial = offset / norm if norm > 1e-8 else _orthogonal_unit(axis)
    orthogonal = np.cross(axis, radial)
    angles = np.linspace(0.0, 2.0 * np.pi, _CIRCLE_SAMPLES, endpoint=False)
    return center + radius * (
        np.cos(angles)[:, None] * radial + np.sin(angles)[:, None] * orthogonal
    )


def _amide_delta(fitted, reference, n, alpha, delta, previous_carbon):
    axis = fitted[alpha] - fitted[n]
    length = np.linalg.norm(axis)
    if length < 1e-8:
        return None
    axis /= length
    previous = previous_carbon - fitted[n]
    radial = previous - (previous @ axis) * axis
    length = np.linalg.norm(radial)
    if length < 1e-8:
        return None
    radial /= length
    angle = np.deg2rad(_angle_degrees(reference[alpha], reference[n], reference[delta]))
    bond_length = np.linalg.norm(reference[delta] - reference[n])
    return fitted[n] + bond_length * (np.cos(angle) * axis - np.sin(angle) * radial)


def closed_ring_poses(fitted, reference, indices, missing, previous_carbon):
    """Return ring geometries for the two empirical pucker centers to screen."""
    ring = [indices[name] for name in ("N", "CA", "CB", "CG", "CD")]
    n, alpha, _, gamma, delta = ring
    pivot = gamma if gamma in missing else missing[0]
    pivot_index = ring.index(pivot)
    left = ring[pivot_index - 1]
    right = ring[(pivot_index + 1) % len(ring)]

    fitted = fitted.copy()
    amide_delta = None
    if delta in missing:
        if previous_carbon is not None:
            amide_delta = _amide_delta(
                fitted, reference, n, alpha, delta, previous_carbon
            )
            if amide_delta is None:
                return []
            fitted[delta] = amide_delta
        elif pivot != delta:
            length = np.linalg.norm(reference[delta] - reference[n])
            vector = fitted[delta] - fitted[n]
            norm = np.linalg.norm(vector)
            if norm < 1e-8:
                return []
            fitted[delta] = fitted[n] + length * vector / norm

    points = _circle(
        fitted[left],
        fitted[right],
        np.linalg.norm(reference[pivot] - reference[left]),
        np.linalg.norm(reference[pivot] - reference[right]),
        fitted[pivot],
    )
    if not len(points):
        return []
    ring_angles = [tuple((ring + ring[:2])[i : i + 3]) for i in range(len(ring))]
    ideal = np.asarray([_angle_degrees(*reference[list(q)]) for q in ring_angles])
    chis = [ring[i : i + 4] for i in range(2)] + [ring[2:] + ring[:1]]

    candidates = []
    for point in points:
        pose = fitted.copy()
        pose[pivot] = point
        if amide_delta is not None and pivot == delta:
            direction_error = _angle_degrees(pose[delta], pose[n], amide_delta)
            if (
                direction_error is None
                or direction_error > AMIDE_DIRECTION_TOLERANCE_DEGREES
            ):
                continue
        angles = [_angle_degrees(*pose[list(q)]) for q in ring_angles]
        torsions = [_dihedral_degrees(*pose[q]) for q in chis]
        if None in angles or None in torsions:
            continue
        max_error = float(np.max(np.abs(np.asarray(angles) - ideal)))
        if max_error <= RING_ANGLE_TOLERANCE_DEGREES:
            candidates.append((pose, np.asarray(torsions), max_error))
    return candidates
