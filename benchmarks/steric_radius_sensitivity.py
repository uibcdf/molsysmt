"""Reproduce the paired heavy-atom screens in MolSysMT #746 on one CPU.

Run with python -m benchmarks.steric_radius_sensitivity OUTPUT [--tims-directory PATH].
The destination must be new. Keep the JSON results and Recorda journals together.
"""

import argparse
import json
import os
import platform
import subprocess
from collections import Counter, defaultdict
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

import numpy as np

import molsysmt as msm

BUNDLED = {
    "181L": (
        "T4 lysozyme L99A",
        "181l.h5msm",
        "20f84618ad0a08532eda48de1dec796984dcb552f1466004ef6b6193e3d3e4aa",
    ),
    "1TCD": (
        "TcTIM",
        "1tcd.h5msm",
        "93117e88e3820099800e8fa3ed74b7916d0c15c923f29d2d7867bae49eef03d4",
    ),
    "1L2Y": (
        "Trp-Cage",
        "1l2y.pdb",
        "5d1bbb545a312dfff1ae1e64b6d8addecb2f561ddc4011aeb5bee9d1dfcd4438",
    ),
}
TIMS = {
    732: "85318b830308fa7654131dd254ef183f22d9dfe380fbb7f774504bebda3d5ac5",
    1732: "e4cf988b5790c875fe9adfda286ca6d9f4b2f6327f49198ab25feca45456f6ea",
}
THRESHOLDS = (0.30, 0.35, 0.40, 0.45, 0.50)  # angstrom
DEFINITIONS = ("vdw", "protor")
EPS_NM = 1e-12
RECIPE = dict(
    forcefield="AMBER14",
    non_bonded_method="CutoffNonPeriodic",
    cutoff_distance="1 nm",
    constraints=None,
    rigid_water=False,
    remove_cm_motion=False,
)


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _load(name):
    family, filename, digest = BUNDLED[name]
    path = Path(msm.systems[family][filename])
    _require(sha256(path.read_bytes()).hexdigest() == digest, f"Changed input {name}")
    return msm.convert(path, to_form="molsysmt.MolSys")


def _tims(directory, seed):
    path = directory / f"P52270-fine-{seed}.h5msm"
    _require(
        sha256(path.read_bytes()).hexdigest() == TIMS[seed],
        f"Changed input {path.name}",
    )
    return msm.h5msm.read(str(path))


def _xyz(source):
    return msm.pyunitwizard.get_value(
        source.structures.get_coordinates(structure_indices=[0]), to_unit="nm"
    )[0]


def _axes(source, scope):
    atoms = source.topology.atoms
    heavy = np.flatnonzero(~atoms.atom_type.isin(["H", "D", "T"]))
    if scope == "intra":
        return heavy, heavy
    if scope == "interface":
        chain = atoms.chain_index.to_numpy(dtype=int)[heavy]
        return tuple(heavy[chain == i] for i in (0, 1))
    protein = np.array(
        msm.select(source, 'molecule_type == "protein" and atom_type != "H"')
    )
    if scope == "benzene":
        return protein, np.array(msm.select(source, 'group_name=="BNZ"'))
    _require(scope == "protein", "Unknown atom scope")
    return protein, protein


def _graph_pairs(source):
    """Independently enumerate reachability through all atoms before projection."""
    from scipy.sparse import csr_matrix

    n = source.topology.n_atoms
    edges = source.chemical_states.get_bonds(chemical_state=0)[
        ["atom1_index", "atom2_index"]
    ]
    i, j = edges.to_numpy(dtype=int).T
    adjacency = csr_matrix((np.ones(len(i), dtype=bool), (i, j)), shape=(n, n))
    adjacency = adjacency + adjacency.T
    square = adjacency @ adjacency
    reachable = adjacency + square + square @ adjacency
    rows, cols = reachable.nonzero()
    keep = rows < cols
    return set(zip(rows[keep].tolist(), cols[keep].tolist(), strict=True))


def _in_scope(pairs, left, right):
    a, b = set(left), set(right)
    return {(i, j) for i, j in pairs if (i in a and j in b) or (j in a and i in b)}


def _hbonds(source, xyz):
    """Keep explicit H observations and check distances and angles from the input."""
    bonds = msm.interactions.hbonds.get_hbonds(
        source,
        structure_indices=0,
        chemical_state=0,
        pbc=False,
        method="baker_hubbard",
        assume_complete_connectivity=True,
    )
    _require(
        bonds.evaluated_structure_indices.tolist() == [0], "Missing H-bond assessment"
    )
    triples = bonds.participant_atoms.reshape(-1, 3).tolist()
    _require(len(triples) == bonds.n_interactions, "Unexpected H-bond occurrence axis")
    found = defaultdict(list)
    for d, h, a in triples:
        hd, ha = xyz[d] - xyz[h], xyz[a] - xyz[h]
        length = float(np.linalg.norm(ha))
        angle = float(
            np.degrees(
                np.arccos(np.clip(hd @ ha / (np.linalg.norm(hd) * length), -1, 1))
            )
        )
        _require(length < 0.25 and angle > 120, "Inconsistent Baker-Hubbard geometry")
        found[tuple(sorted((d, a)))].append(
            dict(dha=[d, h, a], ha_nm=length, dha_deg=angle)
        )
    return found


def _model(source):
    model, build_op = msm.third_party.openmm.build_parameterized_system(
        source, {}, **RECIPE, return_recorda=True
    )
    identity, verify_op = msm.third_party.openmm.verify_parameterized_system(
        source, model, return_recorda=True
    )
    _require(identity["status"] == "verified", "Unverified parameterization")
    inv, inv_op = msm.molecular_mechanics.get_non_bonded_pair_parameters(
        model, return_recorda=True
    )
    _require(inv["status"] == "evaluated", "Incomplete OpenMM inventory")
    for key in ("system_sha256", "atom_map_sha256"):
        _require(identity["observed"][key] == inv[key], key)
    return (
        model,
        inv,
        dict(
            identity=identity["observed"],
            recipe=RECIPE,
            operations=[_receipt(v)[0] for v in (build_op, verify_op, inv_op)],
        ),
    )


def _receipt(view):
    import recorda

    saved = recorda.inspect_operation(view.journal_path, view.operation_id)
    _require(saved == view, "Recorda did not reopen the same operation")
    op = next(o for o in saved.operations if o["id"] == saved.operation_id)
    return dict(
        journal=Path(view.journal_path).name, operation_id=view.operation_id
    ), op["outputs"]


def _oracle(xyz, left, right, excluded, radii):
    """Use a separate sparse neighbor search and independently recompute each distance."""
    from scipy.spatial import cKDTree

    same = np.array_equal(left, right)
    _require(
        same or not np.intersect1d(left, right).size, "Expected equal or disjoint axes"
    )
    cutoff = 2 * max(radii.values()) - min(THRESHOLDS) / 10 + 2 * EPS_NM
    sparse = cKDTree(xyz[left]).sparse_distance_matrix(
        cKDTree(xyz[right]), cutoff, output_type="coo_matrix"
    )
    hits = {}
    for i, j in zip(left[sparse.row].tolist(), right[sparse.col].tolist(), strict=True):
        if (same and i >= j) or tuple(sorted((i, j))) in excluded:
            continue
        distance = float(np.linalg.norm(xyz[i] - xyz[j]))
        overlap = radii[i] + radii[j] - distance
        if overlap >= min(THRESHOLDS) / 10 - EPS_NM:
            hits[i, j] = overlap
    return hits


def _radii(source, left, right):
    axis = np.union1d(left, right)
    vd = msm.physchem.get_atomic_radius(source, selection=axis, definition="vdw")
    pro = msm.physchem.get_protor_vdw_radius(
        source, selection=axis, chemical_state=0, return_report=True
    )["report"]
    _require(pro["atom_indices"] == axis.tolist(), "Incorrect ProtOr assignment order")
    radii = {}
    for d, values in zip(
        DEFINITIONS,
        (msm.pyunitwizard.get_value(vd, to_unit="nm"), pro["radii_nm"]),
        strict=True,
    ):
        _require(
            np.isfinite(values).all() and np.all(np.asarray(values) > 0),
            "Incomplete radii",
        )
        radii[d] = dict(zip(axis.tolist(), map(float, values), strict=True))
    return radii, pro


def _measure(
    source, left, right, options, excluded, modified, definition, expected, pro
):
    """Check the complete lowest-threshold set and every bounded public result."""
    same = np.array_equal(left, right)
    count = len(left) * (len(left) - 1) // 2 if same else len(left) * len(right)
    full = {}
    journals = []
    totals = {}
    for threshold in THRESHOLDS:
        hits = {pair for pair, v in expected.items() if v >= threshold / 10 - EPS_NM}
        # Explicitly compare bounded and complete results at the reference threshold.
        caps = [0, len(hits) + 1] if threshold in (THRESHOLDS[0], 0.40) else [0]
        for cap in caps:
            result, op = msm.structure.get_steric_overlaps(
                source,
                selection=left,
                selection_2=right,
                structure_index=0,
                radius_definition=definition,
                include_hydrogens=False,
                pbc=False,
                overlap_threshold=f"{threshold} angstrom",
                max_witnesses=cap,
                return_recorda=True,
                **options,
            )
            ref, outputs = _receipt(op)
            recorded = outputs["steric_overlaps"]
            _require(
                result["status"] == "evaluated" and not result["n_pairs_unassessed"],
                "Incomplete pair coverage",
            )
            _require(
                result["selection"] == left.tolist()
                and result["selection_2"] == right.tolist()
                and result["chemical_state_index"] == 0,
                "Changed selection or state",
            )
            _require(
                result["n_pairs_evaluated"] == count - len(excluded)
                and result["n_pairs_excluded"] == len(excluded),
                "Incorrect eligible domain",
            )
            _require(
                result["n_overlaps"] == len(hits)
                and result["witnesses_truncated"] == (len(hits) > cap),
                "Bounded witness count disagrees with independent pair set",
            )
            if definition == "protor":
                for assignment in (result, recorded):
                    _require(
                        assignment["radius_assignment"]["assignment_sha256"]
                        == pro["assignment_sha256"],
                        "ProtOr assignment differs",
                    )
            fields = (
                "n_pairs_evaluated",
                "n_pairs_excluded",
                "n_pairs_excluded_by_reason",
                "n_overlaps",
                "n_overlapping_group_pairs",
                "max_overlap_nm",
                "overlapping_group_indices",
            )
            summary = {k: result[k] for k in fields}
            _require(
                totals.setdefault(str(threshold), summary) == summary,
                "Witness cap altered aggregates",
            )
            for k in (
                "n_overlaps",
                "radius_definition",
                "overlap_threshold_nm",
                "max_witnesses",
                "witnesses_truncated",
            ):
                _require(recorded[k] == result[k], "Inconsistent journal field " + k)
            journals.append(dict(**ref, threshold_angstrom=threshold, cap=cap))
            returned = {tuple(w["atom_indices"]): w for w in result["witnesses"]}
            _require(
                set(returned) == (hits if cap else set()), "Wrong witness identities"
            )
            for pair, w in returned.items():
                _require(
                    abs(w["overlap_nm"] - expected[pair]) < EPS_NM
                    and w["exception"] == (tuple(sorted(pair)) in modified),
                    "Wrong witness or exception label",
                )
            if cap and threshold == THRESHOLDS[0]:
                full = returned
    return full, dict(aggregates=totals, operations=journals)


def _rows(xyz, results, radii, pro, hbonds):
    rows = []
    index = {i: k for k, i in enumerate(pro["atom_indices"])}
    for pair in sorted(results["vdw"].keys() | results["protor"].keys()):
        i, j = pair
        key = tuple(sorted(pair))
        distance = float(np.linalg.norm(xyz[i] - xyz[j]))
        w = results["vdw"].get(pair) or results["protor"][pair]
        row = {
            name: w[name]
            for name in (
                "atom_indices",
                "atom_ids",
                "atom_names",
                "group_indices",
                "group_ids",
                "chain_indices",
                "roles",
                "exception",
            )
        }
        row.update(
            distance_nm=distance, hbonds=None if hbonds is None else hbonds.get(key, [])
        )
        for field in ("radius_sources", "typing_provenance", "protor_types"):
            row[field] = [pro[field][index[k]] for k in pair]
        for d in DEFINITIONS:
            values = [radii[d][k] for k in pair]
            row[d] = dict(radii_nm=values, overlap_nm=sum(values) - distance)
            if pair in results[d]:
                witness = results[d][pair]
                _require(
                    abs(witness["distance_nm"] - distance) < EPS_NM
                    and values == witness["radii_nm"],
                    "Distance or radii disagree with source",
                )
        row["delta_nm"] = row["protor"]["overlap_nm"] - row["vdw"]["overlap_nm"]
        rows.append(row)
    return rows


def _strata(rows, threshold):
    buckets = defaultdict(list)
    for row in rows:
        hit = [
            d for d in DEFINITIONS if row[d]["overlap_nm"] >= threshold / 10 - EPS_NM
        ]
        if hit:
            buckets["both" if len(hit) == 2 else hit[0]].append(row)
    out = {}
    for name in ("both", "vdw", "protor"):
        entries = buckets[name]

        def counts(field, entries=entries):
            return dict(
                Counter(
                    "-".join(sorted(v or "untyped" for v in r[field])) for r in entries
                )
            )

        out[name] = dict(
            n=len(entries),
            elements=counts("elements"),
            roles=counts("roles"),
            types=counts("protor_types"),
            sources=counts("radius_sources"),
            n_modified=sum(r["exception"] for r in entries),
            n_hbond=sum(bool(r["hbonds"]) for r in entries),
            n_hbond_unassessed=sum(r["hbonds"] is None for r in entries),
            n_interchain=sum(len(set(r["chain_indices"])) == 2 for r in entries),
            n_group_pairs=len({tuple(sorted(r["group_indices"])) for r in entries}),
        )
    return out


def _interface_energies(rows, model, identity):
    if not rows:
        return None
    a, b = (sorted({r["atom_indices"][side] for r in rows}) for side in (0, 1))
    matrix, op = msm.molecular_mechanics.get_non_bonded_partition_energies(
        model, [[i] for i in a], [[i] for i in b], return_recorda=True
    )
    _require(
        matrix["status"] == "evaluated" and matrix["energy_unit"] == "kJ/mol",
        "Unavailable energy",
    )
    for field in ("system_sha256", "atom_map_sha256", "coordinates_nm_sha256"):
        _require(matrix[field] == identity[field], "Changed energy model")
    for row in rows:
        i, j = row["atom_indices"]
        row["energy"] = {
            name: values[a.index(i)][b.index(j)]
            for name, values in matrix["energies"].items()
        }
    return _receipt(op)[0]


def study(source, scope, *, mapped=False):
    left, right = _axes(source, scope)
    _require(len(left) and len(right), "Empty comparison axis")
    xyz = _xyz(source)
    graph = _in_scope(_graph_pairs(source), left, right)
    radii, pro = _radii(source, left, right)
    atoms = source.topology.atoms
    groups = source.topology.groups
    report = dict(
        structure_index=0,
        chemical_state_index=0,
        pbc=False,
        heavy_atom_indices=[left.tolist(), right.tolist()],
        scope=scope,
        assignment_sha256=pro["assignment_sha256"],
        source_counts=pro["source_counts"],
        hydrogen_bonds=None,
        profiles={},
    )
    hbonds = None
    profiles = {"graph3": (dict(exclude_bonded_within=3), graph, set())}
    if mapped:
        hbonds = _hbonds(source, xyz)
        report["hydrogen_bonds"] = dict(
            method="baker_hubbard",
            assume_complete_connectivity=True,
            n_heavy_pairs_in_system=len(hbonds),
        )
        model, inv, report["model"] = _model(source)
        excluded, modified = (
            _in_scope(map(tuple, inv[k]), left, right)
            for k in ("excluded_pairs", "exception_pairs")
        )
        profiles["openmm"] = (
            dict(excluded_pairs=sorted(excluded), exception_pairs=sorted(modified)),
            excluded,
            modified,
        )
        report["graph_only_exclusions"] = sorted(graph - excluded)
        report["model_only_exclusions"] = sorted(excluded - graph)
        report["modified_pairs"] = sorted(modified)
    for policy, (options, blocked, marked) in profiles.items():
        results, metrics = {}, {}
        for d in DEFINITIONS:
            oracle = _oracle(xyz, left, right, blocked, radii[d])
            results[d], metrics[d] = _measure(
                source, left, right, options, blocked, marked, d, oracle, pro
            )
        rows = _rows(xyz, results, radii, pro, hbonds)
        for row in rows:
            row["elements"] = atoms.atom_type.iloc[row["atom_indices"]].tolist()
            row["group_names"] = groups.group_name.iloc[row["group_indices"]].tolist()
        if mapped and scope == "interface":
            metrics["energy_operation"] = _interface_energies(
                rows, model, report["model"]["identity"]
            )
        report["profiles"][policy] = dict(
            metrics=metrics,
            rows=rows,
            excluded_pairs=sorted(blocked),
            strata={str(t): _strata(rows, t) for t in THRESHOLDS},
        )
    np.testing.assert_array_equal(_xyz(source), xyz)
    return report


def _displacements(source, rows):
    """Translate one atom on a copy to probe each side of both inclusive boundaries."""
    original = _xyz(source)
    controls = []
    for element_pair, winner in ((["C", "O"], "vdw"), (["C", "C"], "protor")):
        other = next(d for d in DEFINITIONS if d != winner)
        row = next(
            r
            for r in rows
            if sorted(r["elements"]) == element_pair
            and r[winner]["overlap_nm"] >= 0.04 > r[other]["overlap_nm"]
        )
        i, j = row["atom_indices"]
        direction = (original[j] - original[i]) / row["distance_nm"]
        for definition in DEFINITIONS:
            boundary = sum(row[definition]["radii_nm"]) - 0.04
            for shift in (-0.001, 0.0, 0.001):
                delta = direction * (boundary + shift - row["distance_nm"])
                moved = msm.structure.translate(
                    source,
                    selection=[j],
                    in_place=False,
                    translation=msm.pyunitwizard.quantity(delta[None, None, :], "nm"),
                )
                xyz = _xyz(moved)
                distance = float(np.linalg.norm(xyz[i] - xyz[j]))
                _require(
                    abs(distance - boundary - shift) < EPS_NM, "Invalid displacement"
                )
                np.testing.assert_array_equal(
                    np.delete(xyz, j, axis=0), np.delete(original, j, axis=0)
                )
                counts = {}
                for d in DEFINITIONS:
                    result = msm.structure.get_steric_overlaps(
                        moved,
                        [i],
                        [j],
                        include_hydrogens=False,
                        radius_definition=d,
                        overlap_threshold="0.4 angstrom",
                        exclude_bonded_within=3,
                        pbc=False,
                    )
                    counts[d] = result["n_overlaps"]
                    expected = sum(row[d]["radii_nm"]) - distance >= 0.04 - EPS_NM
                    _require(
                        result["n_pairs_evaluated"] == 1 and counts[d] == int(expected),
                        "Wrong boundary result",
                    )
                _require(
                    counts[definition] == int(shift <= 0), "Equality or direction error"
                )
                controls.append(
                    dict(
                        atom_indices=[i, j],
                        boundary=definition,
                        boundary_nm=boundary,
                        shift_nm=shift,
                        distance_nm=distance,
                        n_overlaps=counts,
                    )
                )
    np.testing.assert_array_equal(original, _xyz(source))
    return controls


def _save(folder, key, data):
    (folder / f"{key}.json").write_text(
        json.dumps(data, sort_keys=True, allow_nan=False) + "\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--tims-directory",
        type=Path,
        help="Verified private directory containing the two P52270-fine-*.h5msm inputs for #746.",
    )
    args = parser.parse_args()
    folder = args.output.resolve()
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    os.environ["RECORDA_JOURNAL_DIR"] = str(folder / "recorda")
    inputs = [
        ("181L", "protein"),
        ("181L", "benzene"),
        ("1TCD", "interface"),
        ("1L2Y", "intra"),
    ]
    if args.tims_directory:
        inputs.extend((seed, "interface") for seed in TIMS)
    summary = dict(
        schema="molsysmt.steric_radius_sensitivity@1",
        thresholds_angstrom=THRESHOLDS,
        comparison_tolerance_nm=EPS_NM,
        python=platform.python_version(),
        packages={k: version(k) for k in ("numpy", "scipy", "OpenMM", "recorda")},
        checkout=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        cases={},
    )
    for name, scope in inputs:
        if name in BUNDLED:
            source, digest = _load(name), BUNDLED[name][2]
            key = f"{name}_{scope}"
        else:
            source, digest = _tims(args.tims_directory, name), TIMS[name]
            key = f"P52270_fine_{name}"
        print(key, flush=True)
        report = study(source, scope, mapped=name == "1L2Y" or name in TIMS)
        report["input_sha256"] = digest
        if scope == "protein":
            report["controls"] = _displacements(
                source, report["profiles"]["graph3"]["rows"]
            )
        _save(folder, key, report)
        outcomes = {}
        for policy, entry in report["profiles"].items():
            outcomes[policy] = {
                t: [data[k]["n"] for k in ("both", "vdw", "protor")]
                for t, data in entry["strata"].items()
            }
        summary["cases"][key] = dict(input_sha256=digest, profiles=outcomes)
        print(outcomes, flush=True)
    summary["columns"] = ["both", "vdw_only", "protor_only"]
    _save(folder, "summary", summary)


if __name__ == "__main__":
    main()
