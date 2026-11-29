"""Place standard side-chain heavy atoms using ranked rotamer centers."""

import json
from functools import lru_cache
from hashlib import sha256
from importlib.resources import files

import numpy as np

from molsysmt._private.peptide_builder_data import reference, templates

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
    if data is None or group_name not in _CHI_PATHS:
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
    path = [indices[atom] for atom in ("N", "CA", "CB", *_CHI_PATHS[group_name])]
    rotations = []
    for a, b, c, d in zip(path, path[1:], path[2:], path[3:]):
        rotating = _get_connected_component(adjacency, c, (b, c))
        if b in rotating or d not in rotating:
            return None
        rotations.append(((a, b, c, d), np.asarray(sorted(rotating - {c}))))
    return name, names, indices, xyz, bonds, rotations


def _chirality(xyz, indices):
    n, ca, c, cb = (xyz[indices[atom]] for atom in ("N", "CA", "C", "CB"))
    return np.dot(np.cross(n - ca, c - ca), cb - ca)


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
    fitted[[indices[atom] for atom in known]] = known_xyz
    if _chirality(fitted, indices) * _chirality(template, indices) <= 1e-8:
        return None
    return fitted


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


def _choose(fitted, external, box, missing, geometry, rows):
    _, _, _, xyz, bonds, rotations = geometry
    bonded = {frozenset(pair) for pair in bonds}
    measured = np.asarray(
        [pair for pair in bonds if any(atom in missing for atom in pair)],
        dtype=np.int64,
    )
    left, right = measured.T
    reference_lengths = np.linalg.norm(xyz[left] - xyz[right], axis=1)
    attempts = []
    for name, _, frequency, centers in rows:
        pose = _rotate_to_centers(fitted, rotations, centers)
        evidence = dict(rotamer=name, frequency_percent=frequency, chi_degrees=centers)
        attempts.append(evidence)
        if pose is None:
            evidence.update(status="degenerate_torsion")
            continue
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
    name, names, indices, xyz, bonds, _ = geometry
    if set(names) != set(residue_template["atoms"]) or {
        frozenset((names[i], names[j])) for i, j in bonds
    } != {frozenset(pair) for pair in residue_template["bonds"]}:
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
    if not set(known) <= _BACKBONE | {"CB"}:
        return (
            {},
            {},
            "rotamer placement requires all distal side-chain atoms to be absent",
        )
    if set(missing_names) != set(names) - set(known) or set(missing_names) & _BACKBONE:
        return {}, {}, "rotamer placement requires an intact observed backbone"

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
        geometry_template=name,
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

    positions = []
    known_names = [a for a in known if a in indices]
    known_indices = observed.index[[a in indices for a in known]]
    extra_indices = observed.index[[a not in indices for a in known]]
    for structure_index, structure_coordinates in enumerate(coordinates):
        box = None if boxes is None else boxes[structure_index]
        local = structure_coordinates[known_indices]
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
        fitted = _fit(xyz, indices, known_names, local)
        if fitted is None:
            return {}, evidence, "invalid observed anchors or C-alpha chirality"
        result, attempts = _choose(fitted, external, box, missing, geometry, rows)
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
