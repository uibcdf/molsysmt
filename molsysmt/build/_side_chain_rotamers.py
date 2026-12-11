"""Place standard side-chain heavy atoms using ranked rotamer centers."""

import json
from functools import lru_cache
from hashlib import sha256
from importlib.resources import files
from typing import NamedTuple

import numpy as np

from molsysmt._private.peptide_builder_data import reference, templates
from molsysmt.structure._tetrahedral_geometry import signed_tetrahedral_volume_times_six

from ._proline_ring import (
    AMIDE_DIRECTION_TOLERANCE_DEGREES,
    RING_ANGLE_TOLERANCE_DEGREES,
    RING_TORSION_TOLERANCE_DEGREES,
    closed_ring_poses,
)
from .build_peptide import (
    _apply_rotation,
    _dihedral_degrees,
    _get_connected_component,
    _rotation_matrix_from_axis_angle,
    _wrap_degrees,
)

_BACKBONE = frozenset({"N", "CA", "C", "O", "OXT"})
_ANCHORS = ("N", "CA", "C")
_CLASH_DISTANCE_NM = 0.18
_BOND_TOLERANCE_NM = 0.02
_OBSERVED_TORSION_TOLERANCE_DEGREES = 30.0
_SOURCE = "molsysmt.data.databases.side_chain_rotamers"
_SOURCE_FILE = "top8000.json"

# The atom-name convention of the published Top8000 chi centers.
_CHI_PATHS = {
    "ARG": ("CG", "CD", "NE", "CZ"),
    "ASN": ("CG", "OD1"),
    "ASP": ("CG", "OD1"),
    "CYS": ("SG",),
    "GLN": ("CG", "CD", "OE1"),
    "GLU": ("CG", "CD", "OE1"),
    "HIS": ("CG", "ND1"),
    "ILE": ("CG1", "CD1"),
    "LEU": ("CG", "CD1"),
    "LYS": ("CG", "CD", "CE", "NZ"),
    "MET": ("CG", "SD", "CE"),
    "PHE": ("CG", "CD1"),
    "SER": ("OG",),
    "THR": ("OG1",),
    "TRP": ("CG", "CD1"),
    "TYR": ("CG", "CD1"),
    "VAL": ("CG1",),
}
_EXTRA_STEREOCENTERS = {
    "ILE": ("CB", "CA", "CG1", "CG2"),
    "THR": ("CB", "CA", "OG1", "CG2"),
}


class _Geometry(NamedTuple):
    name: str
    indices: dict
    coordinates: np.ndarray
    bonds: list
    adjacency: dict
    rotations: list


@lru_cache(maxsize=1)
def _library():
    payload = files(_SOURCE).joinpath(_SOURCE_FILE).read_bytes()
    return json.loads(payload), sha256(payload).hexdigest()


def references():
    from molsysmt._private.scientific_citations import ARTICLES

    data, digest = _library()
    paper = ARTICLES["hintze_2016"]
    return [
        reference(),
        dict(
            id="doi:" + paper["doi"],
            type="article",
            **paper,
            url="https://doi.org/" + paper["doi"],
            roles=["rotamer_reference"],
        ),
        dict(
            id=f"dataset:molsysmt-top8000:{digest}",
            type="dataset",
            title="Top8000 side-chain rotamer centers from the Richardson Lab at Duke University",
            url="https://github.com/rlabduke/reference_data/tree/"
            + data["source_revision"]
            + "/"
            + data["source_path"],
            version=data["source_revision"],
            roles=["rotamer_frequencies_and_chi_angles"],
        ),
    ]


@lru_cache(maxsize=None)
def _geometry(group_name):
    # HIE supplies the generic HIS heavy-atom scaffold. No H or charge is used.
    name = "HIE" if group_name == "HIS" else group_name
    data = templates().get(name)
    if data is None or (group_name != "PRO" and group_name not in _CHI_PATHS):
        return None

    heavy = {
        idx: atom
        for idx, (atom, element) in enumerate(
            zip(data["atom_names"], data["atom_elements"], strict=True)
        )
        if element != 1
    }
    names = list(heavy.values())
    indices = {atom: index for index, atom in enumerate(names)}
    xyz = np.asarray(data["coordinates_nm"], dtype=float)[list(heavy)]
    bonds = [
        (indices[heavy[left]], indices[heavy[right]])
        for left, right in data["bonds"]
        if left in heavy and right in heavy
    ]

    adjacency = {index: set() for index in range(len(names))}
    for left, right in bonds:
        adjacency[left].add(right)
        adjacency[right].add(left)
    if group_name == "PRO":
        return _Geometry(name, indices, xyz, bonds, adjacency, [])
    path = [indices[atom] for atom in ("N", "CA", "CB", *_CHI_PATHS[group_name])]
    rotations = []
    for a, b, c, d in zip(path, path[1:], path[2:], path[3:]):
        rotating = _get_connected_component(adjacency, c, (b, c))
        if b in rotating or d not in rotating:
            return None
        rotations.append(((a, b, c, d), np.asarray(sorted(rotating - {c}))))
    return _Geometry(name, indices, xyz, bonds, adjacency, rotations)


def _chirality(xyz, indices):
    return signed_tetrahedral_volume_times_six(
        xyz[[indices[atom] for atom in ("CA", "N", "C", "CB")]]
    )


def _preserves_chirality(pose, geometry):
    indices, reference = geometry.indices, geometry.coordinates
    if _chirality(pose, indices) * _chirality(reference, indices) <= 1e-8:
        return False
    site = _EXTRA_STEREOCENTERS.get(geometry.name)
    if site is None:
        return True
    center, *neighbors = (indices[atom] for atom in site)
    observed = np.linalg.det(pose[neighbors] - pose[center])
    expected = np.linalg.det(reference[neighbors] - reference[center])
    return observed * expected > 1e-8


def _fit(template, indices, known, known_xyz):
    from molsysmt._private.rust_backend import (
        get_least_rmsd_rotation_and_translation_single_structure,
    )

    anchor_indices = [indices[atom] for atom in _ANCHORS]
    anchor_xyz = known_xyz[[known.index(atom) for atom in _ANCHORS]]
    vectors = anchor_xyz[[0, 2]] - anchor_xyz[1]
    if np.linalg.norm(np.cross(*vectors)) < 1e-4:
        return None
    center, rotation, translation = (
        get_least_rmsd_rotation_and_translation_single_structure(
            template[anchor_indices], anchor_xyz
        )
    )
    fitted = _apply_rotation(template, rotation, center) + translation
    ca = indices["CA"]
    fitted += anchor_xyz[1] - fitted[ca]

    if "CB" in known:
        cb = indices["CB"]
        observed_cb = known_xyz[known.index("CB")]
        source = fitted[cb] - fitted[ca]
        target = observed_cb - fitted[ca]
        axis = np.cross(source, target)
        cosine = np.dot(source, target)
        if np.linalg.norm(target) < 1e-4 or cosine <= 0:
            return None
        angle = np.arctan2(np.linalg.norm(axis), cosine)
        side_chain = [idx for atom, idx in indices.items() if atom not in _BACKBONE]
        moved = _apply_rotation(
            fitted[side_chain],
            _rotation_matrix_from_axis_angle(axis, angle),
            fitted[ca],
        )
        fitted[side_chain] = moved + observed_cb - moved[side_chain.index(cb)]
    for atom, point in zip(known, known_xyz, strict=True):
        if atom in _BACKBONE or atom == "CB":
            fitted[indices[atom]] = point
    if _chirality(fitted, indices) * _chirality(template, indices) <= 1e-8:
        return None
    return fitted


def _observed_paths(geometry, known):
    root = geometry.indices["CA"]
    pending = [root]
    paths = {root: (root,)}
    for atom in pending:
        for neighbor in sorted(geometry.adjacency[atom] & known):
            if neighbor not in paths:
                paths[neighbor] = (*paths[atom], neighbor)
                pending.append(neighbor)
    return paths


def _distal_attachments(geometry, known, paths):
    """Find the retained local frames at the ends of one-sided gaps."""
    if geometry.name == "PRO":
        return []
    missing = set(geometry.indices.values()) - known
    neighbors = {atom: geometry.adjacency[atom] & missing for atom in missing}
    attachments = []
    remaining = missing.copy()
    while remaining:
        fragment = _get_connected_component(neighbors, min(remaining), (-1, -1))
        remaining -= fragment
        anchors = set().union(*(geometry.adjacency[atom] for atom in fragment)) & known
        if len(anchors) != 1:
            return None
        path = paths[next(iter(anchors))]
        if len(path) >= 3:
            attachments.append((np.asarray(sorted(fragment)), list(path[-3:])))
    return attachments


def _local_basis(points):
    first, second, anchor = points
    axis = second - anchor
    length = np.linalg.norm(axis)
    if length < 1e-8:
        return None
    axis /= length
    radial = first - second
    radial -= (radial @ axis) * axis
    length = np.linalg.norm(radial)
    if length < 1e-8:
        return None
    radial /= length
    return np.stack((axis, radial, np.cross(axis, radial)))


def _graft(pose, observed, known, attachments):
    for fragment, frame in attachments:
        source_basis = _local_basis(pose[frame])
        observed_basis = _local_basis(observed[frame])
        if source_basis is None or observed_basis is None:
            return None
        anchor = frame[-1]
        pose[fragment] = (
            pose[fragment] - pose[anchor]
        ) @ source_basis.T @ observed_basis + observed[anchor]
    pose[known] = observed[known]
    return pose


def _rotate_to_centers(xyz, rotations, centers):
    pose = xyz.copy()
    for ((a, b, c, d), moving), center in zip(rotations, centers, strict=True):
        current = _dihedral_degrees(*pose[[a, b, c, d]])
        if current is None:
            return None
        angle = np.deg2rad(_wrap_degrees(center - current))
        matrix = _rotation_matrix_from_axis_angle(pose[c] - pose[b], angle)
        pose[moving] = _apply_rotation(pose[moving], matrix, pose[c])
    return pose


def _matches_template(geometry, residue_template):
    names = list(geometry.indices)
    return set(names) == set(residue_template["atoms"]) and {
        frozenset((names[i], names[j])) for i, j in geometry.bonds
    } == {frozenset(pair) for pair in residue_template["bonds"]}


def contact_rotamers(residue_template, atom_indices, contacts):
    """Resolve the axes and centers that can move a contacting side-chain atom."""
    name = residue_template["name"]
    geometry = _geometry(name)
    if (
        geometry is None
        or not geometry.rotations
        or not _matches_template(geometry, residue_template)
    ):
        return None
    indices = np.array([atom_indices[atom] for atom in geometry.indices], dtype=int)
    # Every distal chi axis moves a subset of the first chi's moving atoms.
    moving = geometry.rotations[0][1]
    if contacts.isdisjoint(indices[moving]):
        return None
    library, _ = _library()
    return indices, geometry.rotations, library["residues"][name]["rotamers"]


def apply_centers(initial, targets, combination):
    """Apply one combination of chi centers to complete modeled side chains."""
    xyz = initial.copy()
    choices = []
    for target, row in zip(targets, combination, strict=True):
        group, name, positions, rotations, _ = target
        rotamer, _, frequency, centers = row
        choices.append(
            dict(
                output_group_index=group,
                group_name=name,
                rotamer=rotamer,
                frequency_percent=frequency,
                chi_degrees=list(centers),
            )
        )
        pose = _rotate_to_centers(initial[positions], rotations, centers)
        if pose is None:
            return None, choices
        xyz[positions] = pose
    return xyz, choices


def _clashes(pose, external, missing, bonded, box):
    from molsysmt._private.rust_backend import neighbor_list_csr_multi

    target = np.concatenate((pose, external), axis=0)
    offsets, neighbors, _ = neighbor_list_csr_multi(
        pose[None, missing],
        target[None],
        box=None if box is None else box[None],
        cutoff=_CLASH_DISTANCE_NM,
        exclude_self=False,
        caller="molsysmt.build.add_missing_heavy_atoms",
    )
    n_internal, n_external = 0, 0
    created = set(missing)
    for row, atom in enumerate(missing):
        for contact in neighbors[offsets[row] : offsets[row + 1]]:
            if contact == atom or frozenset((atom, contact)) in bonded:
                continue
            if contact >= len(pose):
                n_external += 1
            elif contact not in created or atom < contact:
                n_internal += 1
    return n_internal, n_external


def _observed_torsions(observed, known, rotations):
    retained = set(known)
    values = {}
    for index, (quartet, _) in enumerate(rotations):
        if retained.issuperset(quartet):
            angle = _dihedral_degrees(*observed[list(quartet)])
            if angle is None:
                return None
            values[index] = angle
    return values


def _matching_ring(candidates, target):
    best = None
    score = np.inf
    for pose, torsions, angle_error in candidates:
        delta = _wrap_degrees(torsions - target)
        if (
            target[0] * torsions[0] <= 0
            or np.max(np.abs(delta)) > RING_TORSION_TOLERANCE_DEGREES
        ):
            continue
        candidate_score = float(delta @ delta)
        if candidate_score < score:
            best = pose, torsions, angle_error
            score = candidate_score
    return best


def _choose(
    fitted,
    fixed,
    external,
    box,
    missing,
    geometry,
    rows,
    attachments,
    *,
    previous_carbon=None,
):
    known, local = fixed
    observed = fitted.copy()
    observed[known] = local
    xyz, bonds, rotations = geometry.coordinates, geometry.bonds, geometry.rotations
    proline = geometry.name == "PRO"
    rings = []
    if proline:
        rings = [
            item
            for item in closed_ring_poses(
                observed, xyz, geometry.indices, missing, previous_carbon
            )
            if _preserves_chirality(item[0], geometry)
        ]
    chis = _observed_torsions(observed, known, rotations)
    bonded = {frozenset(pair) for pair in bonds}
    measured = np.asarray(
        [pair for pair in bonds if any(atom in missing for atom in pair)],
        dtype=np.int64,
    )
    left, right = measured.T
    reference_lengths = np.linalg.norm(xyz[left] - xyz[right], axis=1)
    attempts = []
    for name, _, frequency, centers in rows:
        evidence = dict(rotamer=name, frequency_percent=frequency, chi_degrees=centers)
        attempts.append(evidence)
        if proline:
            ring = _matching_ring(rings, centers)
            if ring is None:
                evidence.update(status="ring_geometry_rejected")
                continue
            pose, angles, ring_error = ring
            evidence.update(
                measured_chi_degrees=angles.tolist(),
                max_ring_angle_error_degrees=ring_error,
            )
        else:
            if chis is None:
                evidence.update(status="degenerate_observed_torsion")
                break
            if chis:
                evidence["observed_chi_degrees"] = [
                    chis.get(index) for index in range(len(centers))
                ]
            if any(
                abs(_wrap_degrees(centers[index] - angle))
                > _OBSERVED_TORSION_TOLERANCE_DEGREES
                for index, angle in chis.items()
            ):
                evidence.update(status="observed_torsion_mismatch")
                continue
            target = [chis.get(index, value) for index, value in enumerate(centers)]
            pose = _rotate_to_centers(fitted, rotations, target)
            if pose is not None:
                pose = _graft(pose, observed, known, attachments)
            if pose is None:
                evidence.update(status="degenerate_torsion")
                continue
            if not _preserves_chirality(pose, geometry):
                evidence.update(status="chirality_rejected")
                continue
            if attachments:
                evidence["measured_chi_degrees"] = [
                    _dihedral_degrees(*pose[list(quartet)]) for quartet, _ in rotations
                ]
        lengths = np.linalg.norm(pose[left] - pose[right], axis=1)
        error = float(np.max(np.abs(lengths - reference_lengths)))
        evidence.update(max_bond_length_error_nm=error)
        if error > _BOND_TOLERANCE_NM:
            evidence.update(status="bond_geometry_rejected")
            continue
        inside, outside = _clashes(pose, external, missing, bonded, box)
        evidence.update(intragroup_close_pairs=inside, environment_close_pairs=outside)
        if inside + outside == 0:
            evidence.update(status="chosen")
            return pose[missing], attempts
        evidence.update(status="short_contacts")
    return None, attempts


def _proline_n_neighbor(native, observed, in_group):
    """Find the stored peptide carbon bonded to the proline nitrogen."""
    from molsysmt.element.group.terminal_capping import is_n_terminal_capping

    nitrogen = observed.index[observed.atom_name.eq("N")].item()
    atoms = native.topology.atoms
    bonds = native.chemical_states._get_chemical_state_bonds()
    if "bond_type" in bonds:
        bonds = bonds.loc[bonds.bond_type.ne("dative").fillna(True)]
    first, second = bonds[["atom1_index", "atom2_index"]].to_numpy(dtype=int).T

    def neighbors(atom_index):
        return np.concatenate(
            (second[first == atom_index], first[second == atom_index])
        )

    linked = neighbors(nitrogen)
    outside = atoms.iloc[linked[~in_group.iloc[linked].to_numpy(dtype=bool)]]
    outside = outside.loc[outside.atom_type.ne("H").fillna(True)]
    if outside.empty:
        return None, None
    reason = "proline nitrogen lacks a unique observed peptide carbonyl attachment"
    if len(outside) != 1:
        return None, reason
    carbon = outside.iloc[0]
    if str(carbon.atom_name) != "C" or str(carbon.atom_type) != "C":
        return None, reason
    groups = native.topology.groups
    if carbon.group_index not in groups.index:
        return None, reason
    previous = groups.loc[carbon.group_index]
    if str(previous.group_type) != "amino acid" and not is_n_terminal_capping(
        str(previous.group_name)
    ):
        return None, reason
    carbon_index = int(carbon.name)
    attached = atoms.iloc[neighbors(carbon_index)]
    oxygen = attached.group_index.eq(carbon.group_index) & attached.atom_name.eq("O")
    if (oxygen & attached.atom_type.eq("O")).sum() != 1:
        return None, reason
    return carbon_index, None


def place(native, coordinates, group_index, residue_template, missing_names, staged):
    """Return complete placement only when all coordinate structures pass."""

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.rust_backend import wrap_to_mic_vector_single_structure
    from molsysmt.pbc._whole_participants import validate_periodic_boxes

    from ._residue_repair import assess_residue

    group_name = residue_template["name"]
    geometry = _geometry(group_name)
    if geometry is None:
        return {}, {}, "no supported rotamer geometry for this group"
    indices = geometry.indices
    names = list(indices)
    if not _matches_template(geometry, residue_template):
        return (
            {},
            {},
            "peptide and repair templates disagree on heavy-atom connectivity",
        )

    _, reason = assess_residue(
        native.topology,
        group_index,
        [],
        residue_template,
        None,
        chemical_states=native.chemical_states,
        require_observed_bonds=True,
    )
    if reason is not None:
        return {}, {}, reason
    atoms = native.topology.atoms
    in_group = atoms.group_index.eq(group_index).fillna(False)
    heavy = atoms.atom_type.notna() & atoms.atom_type.ne("H")
    observed = atoms.loc[in_group & heavy]
    known = observed.atom_name.tolist()
    if len(coordinates) == 0 or not set(_ANCHORS) <= set(known):
        return {}, {}, "rotamer placement requires observed N, CA and C coordinates"
    if set(missing_names) != set(names) - set(known) or set(missing_names) & _BACKBONE:
        return {}, {}, "rotamer placement requires an intact observed backbone"
    known_names = [atom for atom in known if atom in indices]
    fixed = [indices[atom] for atom in known_names]
    retained = set(fixed)
    paths = _observed_paths(geometry, retained)
    if set(paths) != retained:
        return {}, {}, "observed side-chain atoms are disconnected from the backbone"
    attachments = _distal_attachments(geometry, retained, paths)
    if attachments is None:
        return {}, {}, "missing side-chain fragment has multiple observed attachments"
    previous_carbon_index = None
    if geometry.name == "PRO" and "CD" in missing_names:
        previous_carbon_index, reason = _proline_n_neighbor(native, observed, in_group)
        if reason is not None:
            return {}, {}, reason

    box_quantity = native.structures.box
    boxes = None if box_quantity is None else puw.get_value(box_quantity, to_unit="nm")
    if boxes is not None:
        validate_periodic_boxes(
            boxes, len(coordinates), caller="molsysmt.build.add_missing_heavy_atoms"
        )
    outside_indices = atoms.index[~in_group & heavy].to_numpy(dtype=int)
    missing = [indices[atom] for atom in missing_names]
    library, digest = _library()
    record = library["residues"][group_name]
    rows = record["rotamers"]
    evidence = dict(
        method="rotamer_centers",
        geometry_template=geometry.name,
        geometry_resource=reference()["id"],
        rotamer_reference_sha256=digest,
        rotamer_reference_blob=record["source_blob"],
        anchor_atom_names=[a for a in (*_ANCHORS, "CB") if a in known],
        generated_atom_names=missing_names,
        close_contact_distance_nm=_CLASH_DISTANCE_NM,
        bond_length_tolerance_nm=_BOND_TOLERANCE_NM,
        minimum_image=boxes is not None,
        structures=[],
    )
    if geometry.name == "PRO":
        evidence.update(
            ring_placement="sphere_intersection",
            ring_angle_tolerance_degrees=RING_ANGLE_TOLERANCE_DEGREES,
            ring_torsion_tolerance_degrees=RING_TORSION_TOLERANCE_DEGREES,
            amide_direction_tolerance_degrees=AMIDE_DIRECTION_TOLERANCE_DEGREES,
            previous_carbonyl_atom_index=previous_carbon_index,
        )
    elif attachments:
        evidence.update(
            attachment_atom_names=[
                [names[index] for index in frame] for _, frame in attachments
            ],
            observed_torsion_tolerance_degrees=_OBSERVED_TORSION_TOLERANCE_DEGREES,
        )

    positions = []
    known_indices = observed.index[[a in indices for a in known]]
    extra_indices = observed.index[[a not in indices for a in known]]
    for structure_index, structure_coordinates in enumerate(coordinates):
        box = None if boxes is None else boxes[structure_index]
        local = structure_coordinates[known_indices]
        previous_carbon = (
            None
            if previous_carbon_index is None
            else structure_coordinates[previous_carbon_index]
        )
        env = structure_coordinates[outside_indices]
        # OXT is an observed atom but absent from the interior template.
        extras = structure_coordinates[extra_indices]
        previous = np.asarray([row[2][structure_index] for row in staged]).reshape(
            -1, 3
        )
        external = np.concatenate((env, extras, previous), axis=0)
        if not np.isfinite(local).all() or not np.isfinite(external).all():
            return (
                {},
                evidence,
                "rotamer placement requires finite heavy-atom coordinates",
            )
        if box is not None:
            ca = local[known_names.index("CA")]
            local = ca + np.stack(
                [
                    wrap_to_mic_vector_single_structure(vector - ca, box)
                    for vector in local
                ]
            )
            if previous_carbon is not None:
                nitrogen = local[known_names.index("N")]
                previous_carbon = nitrogen + wrap_to_mic_vector_single_structure(
                    previous_carbon - nitrogen, box
                )
        fitted = _fit(geometry.coordinates, indices, known_names, local)
        if fitted is None:
            return {}, evidence, "invalid observed anchors or C-alpha chirality"
        result, attempts = _choose(
            fitted,
            (fixed, local),
            external,
            box,
            missing,
            geometry,
            rows,
            attachments,
            previous_carbon=previous_carbon,
        )
        evidence["structures"].append(
            dict(structure_index=structure_index, attempts=attempts)
        )
        if result is None:
            return (
                {},
                evidence,
                f"no rotamer passed the screen on structure index {structure_index}",
            )
        positions.append(result)
    positions = np.stack(positions)
    return (
        dict(zip(missing_names, positions.transpose(1, 0, 2), strict=True)),
        evidence,
        None,
    )
