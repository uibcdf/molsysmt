"""Reproduce the tagged PharmacophoreMT #204 hydration example for MolSysMT #816.

The split, widths, support rules and ordering belong to this fixed comparison.
See devguide/pending_proposals/frozen_hydration_sites.md for the source files.
"""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt.native import Structures

_DIGESTS = {
    "solvated_system.prmtop": "d508d0332104472d67fc4dba03800a46cf70bd48de47491a62426e66eeb156e5",
    "solvated_system.pdb": "aa98baf86da3473f863a182dc77a39c89f7fa5e3eca80400dc51282c942f8545",
    "trace.npz": "fbedab66f9c47ed4d8aa80e88028c60911ea3eb7b38c9e574e2c8df02ba81195",
    "galectin_water_positions_20261228.npz": "33c4397f8f249f105e4c14cdcaa6ef05ca3ee8abcd62e440dd2ab0cc6ba59130",
    "galectin_hydration_sites_20261228.json": "8dbab39309c37f5a6ad3b93e354ced1ccd81d2ca2f0aa955ad92d68d679865aa",
}
_FIT = np.arange(21)
_TEST = np.arange(21, 41)


def _checked(folder, name):
    path = folder / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != _DIGESTS[name]:
        raise ValueError(f"Unexpected content in {path}")
    return path


def _inventory(folder):
    source = msm.convert(
        str(_checked(folder, "solvated_system.prmtop")), to_form="molsysmt.MolSys"
    )
    pdb = msm.convert(
        str(_checked(folder, "solvated_system.pdb")), to_form="molsysmt.MolSys"
    )
    fields = dict(
        element="atom",
        atom_name=True,
        atom_type=True,
        group_index=True,
        output_type="dictionary",
    )
    atoms = msm.get(pdb, **fields)
    for key, values in msm.get(source, **fields).items():
        np.testing.assert_array_equal(values, atoms[key])
    # This producer declares water groups but does not provide formal charges.
    oxygen = np.asarray(
        msm.select(source, selection="group_type=='water' and atom_type=='O'")
    )
    triples = oxygen[:, None] + np.arange(3)
    np.testing.assert_array_equal(triples.ravel(), np.arange(2275, 23767))
    np.testing.assert_array_equal(
        np.asarray(atoms["atom_type"])[triples],
        np.tile(["O", "H", "H"], (len(oxygen), 1)),
    )
    groups = np.asarray(atoms["group_index"])[triples]
    np.testing.assert_array_equal(
        groups, np.repeat(np.arange(139, 7303)[:, None], 3, axis=1)
    )
    bonds = np.sort(msm.get(source, element="bond", bonded_atom_pairs=True), axis=1)
    wet = bonds[bonds[:, 1] >= oxygen[0]]
    expected = np.column_stack((oxygen.repeat(2), triples[:, 1:].ravel()))
    np.testing.assert_array_equal(wet[np.lexsort(wet.T[::-1])], expected)
    ca = np.flatnonzero(np.asarray(atoms["atom_name"][:2230]) == "CA")
    labels = np.asarray(msm.get(pdb, element="atom", group_id=True))
    local = ca[np.isin(labels[ca], "144 158 160 165 174 181 184 186".split())]
    ligand = np.flatnonzero(
        (np.asarray(atoms["group_index"]) == 138)
        & (np.asarray(atoms["atom_type"]) != "H")
    )
    if (len(local), len(ca), len(ligand)) != (8, 138, 23):
        raise ValueError("Unexpected fit or ligand axis")
    ref = puw.get_value(msm.get(pdb, coordinates=True), to_unit="nm")[0]
    return ref, oxygen, ligand, {"local": local, "all": ca}


def _images(positions, boxes, origin):
    structures = Structures(
        coordinates=puw.quantity(positions, "nm"), box=puw.quantity(boxes, "nm")
    )
    wrapped = msm.pbc.wrap_to_mic(
        structures, mic_origin=puw.quantity(origin, "nm"), compact=False
    )
    mapped = puw.get_value(msm.get(wrapped, coordinates=True), to_unit="nm")
    shifts = np.rint((mapped - positions) @ np.linalg.inv(boxes)).astype(np.int32)
    np.testing.assert_allclose(positions + shifts @ boxes, mapped, rtol=0, atol=1e-10)
    return mapped, shifts


def _align(reference, xyz, oxygen, mapped, anchors):
    # Only the anchors and the oxygen positions participate in this measurement.
    axis = np.r_[anchors, oxygen]
    coords = np.concatenate([xyz[:, anchors], mapped], axis=1)
    stacked = np.concatenate([reference[None, axis], coords])
    result = msm.structure.least_rmsd_fit(
        Structures(coordinates=puw.quantity(stacked, "nm")),
        selection_fit=list(range(len(anchors))),
        reference_structure_index=0,
        precision="double",
        use_gpu=False,
        parallel=False,
        num_threads=1,
    )
    aligned = puw.get_value(msm.get(result, coordinates=True), to_unit="nm")[1:]
    return np.round(aligned[:, len(anchors) :], 6)


def _distances(left, right):
    def points(x):
        return Structures(coordinates=puw.quantity(x[None], "nm"))

    values = msm.structure.get_distances(
        points(left), molecular_system_2=points(right), pbc=False
    )
    return puw.get_value(values, to_unit="nm")[0]


def _candidates(points, origin, method, width):
    if method == "cluster":
        clusters = msm.structure.get_distance_clusters(
            puw.quantity(_distances(points, points), "nm"),
            cutoff_distance=puw.quantity(width, "nm"),
            method="complete_linkage",
            representative="medoid",
            max_work=1500**3,
        )
        rank = np.argsort(-np.diff(clusters["cluster_offsets"]), kind="stable")
        return points[clusters["representative_indices"][rank]]
    from scipy.ndimage import gaussian_filter, maximum_filter

    # Grid knots are integer offsets from the reference ligand centroid.
    cell = np.floor((points - origin) / width + 0.5).astype(int)
    sigma = 0.06 / width
    pad = int(np.ceil(4 * sigma)) + 2
    low = cell.min(axis=0) - pad
    grid = np.zeros(np.ptp(cell, axis=0) + 2 * pad + 1)
    np.add.at(grid, tuple((cell - low).T), 1)
    density = gaussian_filter(grid, sigma, mode="constant", truncate=4)
    maxima = maximum_filter(density, size=3, mode="constant")
    maxima_indices = np.nonzero((density > 0) & (density == maxima))
    order = np.argsort(-density[maxima_indices], kind="stable")
    offsets = np.column_stack(maxima_indices)[order] + low
    return np.round(origin + width * offsets, 9)


def _fit(positions, ligand, ids):
    if not np.isfinite(positions).all() or len(positions) != len(ids):
        raise ValueError("Incomplete fitting input")
    inside = np.array([_distances(x, ligand).min(axis=1) <= 0.45 for x in positions])
    labels = ids[np.nonzero(inside)[0]]
    points = positions[inside]
    if not 0 < len(points) <= 1500:
        raise ValueError("Unexpected pocket population")
    frozen = {}
    for method, width in (
        ("grid", 0.05),
        ("grid", 0.075),
        ("cluster", 0.2),
        ("cluster", 0.24),
    ):
        candidates = _candidates(points, ligand.mean(axis=0), method, width)
        selected = []
        support = []
        for c in candidates[_distances(candidates, ligand).min(axis=1) <= 0.45]:
            nearby = np.linalg.norm(points - c, axis=1) <= 0.12
            structures = np.unique(labels[nearby])
            if len(structures) < 5 or any(
                np.linalg.norm(c - prev) < 0.20 for prev in selected
            ):
                continue
            selected.append(c)
            support.append(structures.tolist())
        centers = np.asarray(selected).reshape(-1, 3)
        centers.setflags(write=False)
        frozen[f"{method}_{width}"] = centers, support
    return frozen


def _assign(distances, oxygen, radius_nm):
    """Keep ambiguous hits and withhold all vacancy claims for missing observations."""
    if not np.isfinite(radius_nm) or radius_nm <= 0:
        raise ValueError("An assignment radius must be finite and positive")
    if (
        distances is None
        or distances.ndim != 2
        or not len(oxygen)
        or distances.shape[1] != len(oxygen)
        or not np.isfinite(distances).all()
        or (distances < 0).any()
    ):
        return None
    hits = distances <= radius_nm
    multiple = hits.sum(axis=0) > 1
    occupants, conflicts = [], {}
    for index, mask in enumerate(hits):
        ids = oxygen[mask]
        if not ids.size:
            occupants.append(-1)
        elif ids.size == 1 and not multiple[mask].any():
            occupants.append(int(ids[0]))
        else:
            occupants.append(None)
            conflicts[index] = ids.tolist()
    return occupants, conflicts, ~hits.any(axis=0)


def _verify(positions, shifts, oxygen, ligand, models, observations, expected):
    i, ids = observations[:, :2].T
    j = np.searchsorted(oxygen, ids)
    np.testing.assert_array_equal(oxygen[j], ids)
    np.testing.assert_array_equal(shifts[i, j], observations[:, 5:])
    np.testing.assert_array_equal(np.rint(positions[i, j] * 1e6), observations[:, 2:5])
    pocket = np.array([_distances(x, ligand).min(axis=1) <= 0.45 for x in positions])
    np.testing.assert_array_equal(pocket.sum(axis=1), expected["pocket_counts"])
    totals = Counter()
    for tag, (centers, support) in models.items():
        saved = expected["maps"][tag]
        np.testing.assert_allclose(centers, saved["centers_nm"], atol=1e-9, rtol=0)
        np.testing.assert_equal(support, [row["fit_frames"] for row in saved["stats"]])
        matrices = {i: _distances(centers, positions[i]) for i in _TEST}
        for cutoff, saved_trial in saved["trials"].items():
            conflicts = []
            for index, distances in matrices.items():
                result = _assign(distances, oxygen, float(cutoff))
                if result is None:
                    raise ValueError(f"Unassessed structure {index}")
                occupants, competing, outside = result
                np.testing.assert_equal(occupants, saved_trial["frames"][index])
                conflicts.extend([[int(index), k, v] for k, v in competing.items()])
                np.testing.assert_equal(
                    int((pocket[index] & outside).sum()),
                    saved_trial["unassigned"][index],
                )
                totals.update(
                    "empty" if a == -1 else "ambiguous" if a is None else "unique"
                    for a in occupants
                )
            np.testing.assert_equal(
                conflicts, [r for r in saved_trial["conflicts"] if r[0] in _TEST]
            )
    return totals


def replay(inputs, sample, evidence):
    reference, oxygen, heavy, selections = _inventory(inputs)
    ligand = np.round(reference[heavy], 6)
    with np.load(_checked(sample, "trace.npz"), allow_pickle=False) as trace:
        xyz, boxes = trace["nm"], trace["box_nm"]
        times, steps = trace["time_ps"], trace["step"]
    np.testing.assert_array_equal(np.r_[_FIT, _TEST], np.arange(len(xyz)))
    np.testing.assert_array_equal(steps, np.arange(1000, 3001, 50))
    if not np.isfinite(xyz).all() or not np.isfinite(boxes).all():
        raise ValueError("Unassessed source geometry")
    mapped, shifts = _images(xyz[:, oxygen], boxes, ligand.mean(axis=0))
    moved, other = _images(xyz[:, oxygen] + boxes[:, :1], boxes, ligand.mean(axis=0))
    np.testing.assert_array_equal(other, shifts - [1, 0, 0])
    np.testing.assert_allclose(mapped, moved, rtol=0, atol=1e-10)
    fitted = {}
    for label, anchors in selections.items():
        positions = _align(reference, xyz, oxygen, mapped, anchors)
        fitted[label] = positions, _fit(positions[_FIT], ligand, _FIT)
    # Nothing in the archived assignments or contact labels enters fitting.
    recorded = json.loads(
        _checked(evidence, "galectin_hydration_sites_20261228.json").read_text()
    )
    np.testing.assert_allclose(times, recorded["time_ps"], atol=1e-12, rtol=0)
    np.testing.assert_equal(int(_TEST[0]), recorded["first_reserved"])
    result = {}
    with np.load(
        _checked(evidence, "galectin_water_positions_20261228.npz"), allow_pickle=False
    ) as portable:
        np.testing.assert_allclose(ligand, portable["ligand_nm"], atol=1e-12, rtol=0)
        for label, (positions, models) in fitted.items():
            result[label] = _verify(
                positions,
                shifts,
                oxygen,
                ligand,
                models,
                portable[label],
                recorded["fits"][label],
            )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("inputs", "sample", "evidence"):
        parser.add_argument("--" + flag, type=Path, required=True)
    print(json.dumps(replay(**vars(parser.parse_args())), sort_keys=True))
