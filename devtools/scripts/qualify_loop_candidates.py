"""Stage loop benchmarks and assess detached candidates in the source system."""

import argparse
import json
from hashlib import file_digest
from pathlib import Path
from time import perf_counter

import numpy as np

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt.build._loop_modeling import _screen_geometry
from molsysmt.build._loop_template import sequence
from molsysmt.build._promod3_loop import stage as stage_promod3

_INDEPENDENT_REFERENCES = {
    "1ctq-8": (
        "1CTQ",
        144,
        151,
        "157a817e39cd7cb8111063c2a4b71cb74ea73af77614113017b550320d869e1e",
    ),
    "1ixh-8": (
        "1IXH",
        106,
        113,
        "be552eaf5e3bb1321671a2523e0952423f69de6dd6485e82822a2607e7da184b",
    ),
    "1d4o-12": (
        "1D4O",
        88,
        99,
        "86c73eb1e2239bdf780c65eb4681f473c0e2b6630743ec27f4683d1f871db960",
    ),
    "1ds1-12": (
        "1DS1",
        282,
        293,
        "88714e9f44e0fadca03afdb0004969a8a126930834254c04deba8b522e7099fe",
    ),
}
_REFERENCES = {
    "1ubq-6": (
        "1UBQ",
        60,
        65,
        "056f98710cb2b36f633c45e41902a02eb446e82871da21ff2dd44f74a56ca0f6",
    ),
    "7rsa-11": (
        "7RSA",
        14,
        24,
        "715cece1a426fbcf0d6b4e93a6810f700dd8b9455a2eb666be71aaddd21f2846",
    ),
    **_INDEPENDENT_REFERENCES,
}
_TRP_CAGE_SPANS = {
    "trp-cage-1": (8, 9),
    "trp-cage-3": (8, 11),
    "trp-cage-4": (8, 12),
    "trp-cage-5": (8, 13),
}
CASES = ("1cen", *_TRP_CAGE_SPANS, "1tcd", *_REFERENCES)
BACKBONE = ("N", "CA", "C", "O")
PLAN_SCHEMA = "molsysmt.loop_benchmark_plan@1"
CANDIDATE_SCHEMA = "molsysmt.loop_benchmark_candidates@1"


def checksum(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def write_json(path, document):
    with path.open("x") as stream:
        json.dump(document, stream, indent=2, allow_nan=False)
        stream.write("\n")


def load_case(case, reference_directory=None):
    if case in _REFERENCES:
        if reference_directory is None:
            raise ValueError(f"Supply --reference-directory for {case}.")
        code, start, end, expected = _REFERENCES[case]
        path = reference_directory / f"{code}.cif"
        if checksum(path) != expected:
            raise ValueError(
                f"The {code} reference checksum differs from the declared benchmark."
            )
    else:
        code = "1l2y" if case in _TRP_CAGE_SPANS else case
        path = Path(msm.__file__).parent / "data" / "bcif_gz" / f"{code}.bcif.gz"
    reference = msm.convert(path, to_form="molsysmt.MolSys", structure_indices=[0])
    if case == "1cen":
        gaps, report = msm.build.get_missing_residues(
            path, selection="chain_index==0", return_report=True
        )
        key = (0, 95)
        return path, reference, {key: gaps[key]}, report, None, []

    chain = 1 if case == "1tcd" else 0
    if case == "1tcd":
        removed_ids = {str(index) for index in range(169, 180)}
        by_chain = [
            [
                int(i)
                for i in groups
                if reference.topology.groups.group_id.iat[i] in removed_ids
            ]
            for groups in reference.topology.chain_groups[:2]
        ]
        if len(by_chain) != 2 or any(len(groups) != 11 for groups in by_chain):
            raise ValueError(
                "The 1TCD reference must contain the declared span in both chains."
            )
        withheld = by_chain[chain]
        removed = by_chain[0] + by_chain[1]
    elif case in _REFERENCES:
        group_ids = {str(index) for index in range(start, end + 1)}
        withheld = [
            int(i)
            for i in reference.topology.chain_groups[chain]
            if reference.topology.groups.group_id.iat[i] in group_ids
        ]
        if len(withheld) != len(group_ids):
            raise ValueError(f"The declared withheld span is incomplete in {code}.")
        removed = withheld
    else:
        withheld = list(range(*_TRP_CAGE_SPANS[case]))
        removed = withheld

    observed_chain = list(reference.topology.chain_groups[chain])
    position = observed_chain.index(withheld[0])
    if not (
        0 < position < len(observed_chain) - len(withheld)
        and observed_chain[position : position + len(withheld)] == withheld
    ):
        raise ValueError("The withheld groups must form one contiguous internal gap.")
    source = msm.extract(reference, selection=f"group_index not in {removed}")
    names = reference.topology.groups.group_name.iloc[withheld].tolist()
    return path, source, {(chain, position): names}, None, reference, withheld


def stage(case, directory, reference_directory=None):
    path, source, gaps, _, _, _ = load_case(case, reference_directory)
    (chain, position), names = next(iter(gaps.items()))
    directory.mkdir(parents=True, exist_ok=False)
    plan = {
        **stage_promod3(directory, source, chain, position, names),
        "schema": PLAN_SCHEMA,
        "case": case,
        "source_sha256": checksum(path),
    }
    if case in _REFERENCES:
        plan["reference_pdb_id"] = _REFERENCES[case][0]
    if case in _INDEPENDENT_REFERENCES:
        plan["donor_min_identity"] = 0.50
    write_json(directory / "plan.json", plan)

    # Remodel uses one-based group ordinals in the exported chain.
    blueprint = []
    for ordinal, letter in enumerate(plan["template_sequence"].replace("-", ""), 1):
        if ordinal == position + 1:
            blueprint.extend(f"0 X L PIKAA {name}" for name in sequence(names))
        suffix = f"L PIKAA {letter}" if ordinal in (position, position + 1) else "."
        blueprint.append(f"{ordinal} {letter} {suffix}")
    (directory / "remodel.blueprint").write_text("\n".join(blueprint) + "\n")


def positions(molsys, group_indices, atom_names):
    topology = molsys.topology.atoms
    xyz = puw.get_value(molsys.structures.coordinates, to_unit="angstrom")[0]
    rows = []
    group_index = topology.group_index.to_numpy()
    atom_name = topology.atom_name.to_numpy()
    for group in group_indices:
        for name in atom_names:
            indices = np.flatnonzero((group_index == group) & (atom_name == name))
            if len(indices) != 1:
                raise ValueError(f"Expected one {name} atom at group index {group}.")
            rows.append(xyz[indices[0]])
    return np.asarray(rows)


def rosetta_batch(plan, plan_hash, pdb_paths, chain_index):
    rows = []
    for path in pdb_paths:
        model = msm.convert(path, to_form="molsysmt.MolSys")
        if model.structures.n_structures != 1:
            raise ValueError("Each Rosetta candidate PDB must contain one structure.")
        chains = model.topology.chain_groups
        if chain_index is None and len(chains) != 1:
            raise ValueError(
                f"Choose --chain-index for a multichain candidate: {path.name}"
            )
        index = 0 if chain_index is None else chain_index
        if index < 0 or index >= len(chains):
            raise ValueError(f"Chain index {index} is outside candidate {path.name}.")
        groups = list(chains[index])
        if (
            sequence(model.topology.groups.group_name.iloc[groups])
            != plan["model_sequence"]
        ):
            raise ValueError(
                f"Candidate chain does not match the declared sequence: {path.name}"
            )
        start = plan["position"]
        stop = start + len(plan["missing"])
        atoms = model.topology.atoms
        xyz = puw.get_value(model.structures.coordinates, to_unit="angstrom")[0]
        payload = []
        for group in groups[start:stop]:
            indices = np.flatnonzero(
                (atoms.group_index.to_numpy() == group)
                & (atoms.atom_type.fillna("").to_numpy() != "H")
            )
            names = atoms.atom_name.iloc[indices].tolist()
            if len(set(names)) != len(names):
                raise ValueError(f"Ambiguous atom names in {path.name}, group {group}.")
            payload.append(dict(zip(names, xyz[indices].tolist(), strict=True)))
        rows.append(
            {
                "candidate_id": path.name,
                "output_sha256": checksum(path),
                "residue_coordinates_angstrom": payload,
                "flank_backbone_angstrom": positions(
                    model, (groups[start - 1], groups[stop]), BACKBONE
                ).tolist(),
            }
        )
    return {
        "schema": CANDIDATE_SCHEMA,
        "plan_sha256": plan_hash,
        "provider": "Rosetta",
        "receipt": "supplied_pdb_outputs",
        "output_chain_index": chain_index,
        "candidates": rows,
    }


def _load_staged_case(plan, reference_directory):
    path, source, gaps, detection, reference, withheld = load_case(
        plan["case"], reference_directory
    )
    key, names = next(iter(gaps.items()))
    if (
        checksum(path) != plan["source_sha256"]
        or key != (plan["chain"], plan["position"])
        or names != plan["missing"]
    ):
        raise ValueError("The bundled source does not match the staged gap.")
    return source, gaps, detection, reference, withheld


def pdbfixer_batch(directory, reference_directory, attempts, seconds, seed):
    """Generate detached candidates without supplying the withheld geometry."""
    plan_path = directory / "plan.json"
    plan = json.loads(plan_path.read_text())
    if plan.get("schema") != PLAN_SCHEMA or plan["template_pdb_sha256"] != checksum(
        directory / "observed.pdb"
    ):
        raise ValueError("The staged benchmark input is invalid.")
    source, gaps, detection, _, _ = _load_staged_case(plan, reference_directory)
    key = next(iter(gaps))
    result = msm.build.model_missing_loop(
        source,
        gaps,
        detection_report=detection,
        engine="PDBFixer",
        max_attempts=attempts,
        max_seconds=seconds,
        random_seed=seed,
    )
    report = result["report"]
    rows = []
    for candidate in result["candidates"]:
        attempt = report["attempts"][candidate["attempt_index"]]
        rows.append(
            {
                "candidate_id": candidate["candidate_index"],
                "seed": attempt["seed"],
                "residue_coordinates_angstrom": [
                    {
                        name: puw.get_value(xyz, to_unit="angstrom").tolist()
                        for name, xyz in group.items()
                    }
                    for group in candidate["residue_coordinates"][key]
                ],
            }
        )
    return {
        "schema": CANDIDATE_SCHEMA,
        "plan_sha256": checksum(plan_path),
        "provider": report["engine"],
        "receipt": "public_model_missing_loop",
        "generation": {
            name: report[name]
            for name in (
                "method",
                "software",
                "platform",
                "max_attempts",
                "max_seconds",
                "elapsed_seconds",
                "random_seed",
                "attempts",
                "stop_reason",
            )
        },
        "candidates": rows,
    }


def measurement_values(array):
    return np.where(np.isfinite(array), array.astype(object), None).tolist()


def assess(directory, batch, output, reference_directory=None):
    started = perf_counter()
    plan_path = directory / "plan.json"
    plan = json.loads(plan_path.read_text())
    if (
        plan.get("schema") != PLAN_SCHEMA
        or batch.get("schema") != CANDIDATE_SCHEMA
        or batch.get("plan_sha256") != checksum(plan_path)
        or plan["template_pdb_sha256"] != checksum(directory / "observed.pdb")
    ):
        raise ValueError("Candidate batch does not match the staged input.")
    source, gaps, detection, reference, withheld = _load_staged_case(
        plan, reference_directory
    )
    key = next(iter(gaps))

    source_xyz = puw.get_value(source.structures.coordinates, to_unit="nm")
    flank_groups = plan["export_group_to_source_group_indices"]
    position = plan["position"]
    expected = (
        positions(reference, withheld, BACKBONE) if reference is not None else None
    )
    observed = positions(source, flank_groups[position - 1 : position + 1], BACKBONE)
    results = []
    seen = set()
    for row in batch["candidates"]:
        label = row["candidate_id"]
        if label in seen:
            raise ValueError(f"Duplicate candidate identifier: {label}")
        seen.add(label)
        out = {**row}
        points = row["residue_coordinates_angstrom"]
        payload = {
            key: [
                {name: puw.quantity(xyz, "angstrom") for name, xyz in residue.items()}
                for residue in points
            ]
        }
        try:
            received = msm.build.add_missing_residues(
                source, gaps, payload, detection_report=detection, return_report=True
            )
            report = received["report"]
            atom_map = report["atom_map"]["source_to_output_atom_indices"]
            retained = np.flatnonzero(atom_map >= 0)
            removed = np.flatnonzero(atom_map < 0)
            np.testing.assert_array_equal(removed, report["removed_atom_indices"])
            received_xyz = puw.get_value(
                received["molecular_system"].structures.coordinates, to_unit="nm"
            )
            np.testing.assert_array_equal(
                source_xyz[:, retained], received_xyz[:, atom_map[retained]]
            )
            screened = _screen_geometry(
                received["molecular_system"],
                report["geometry"],
                report["generated_atom_indices"],
            )
        except (
            ValueError,
            KeyError,
            ArgumentError,
            StructuralInconsistencyError,
        ) as error:
            out.update(status="rejected_input", diagnostic=str(error))
            results.append(out)
            continue
        geometry = screened["geometry"]
        out.update(
            status="accepted"
            if screened["passes_geometry_screen"]
            else "rejected_geometry",
            retained_atoms=len(retained),
            introduced_atoms=len(report["generated_atom_indices"]),
            generated_atom_indices=report["generated_atom_indices"].tolist(),
            removed_source_atom_indices=removed.tolist(),
            environment_close_pairs=screened["environment_clashes"],
            within_gap_close_pairs=screened["within_loop_clashes"],
            non_l_alpha_carbon_group_indices=screened[
                "non_l_alpha_carbon_group_indices"
            ].tolist(),
            cn_distances_nm=measurement_values(geometry["cn_distance"]),
            adjacent_angles_rad=measurement_values(geometry["adjacent_angles"]),
            omega_rad=measurement_values(geometry["omega"]),
            source_atom_to_inserted_atom_indices=atom_map.tolist(),
            source_group_to_inserted_group_indices=report[
                "source_to_output_group_indices"
            ].tolist(),
        )
        if expected is not None:
            predicted = np.asarray([item[atom] for item in points for atom in BACKBONE])
            out["backbone_rmsd_angstrom"] = float(
                np.sqrt(np.mean(np.sum((predicted - expected) ** 2, axis=1)))
            )
        if "flank_backbone_angstrom" in out:
            supplied = np.asarray(out.pop("flank_backbone_angstrom"))
            if supplied.shape != observed.shape or not np.isfinite(supplied).all():
                raise ValueError(
                    "Candidate flank coordinates have an invalid shape or value."
                )
            out["max_flank_displacement_angstrom"] = float(
                np.max(np.linalg.norm(supplied - observed, axis=1))
            )
        results.append(out)

    accepted = next(
        (row["candidate_id"] for row in results if row["status"] == "accepted"), None
    )
    write_json(
        output,
        {
            **batch,
            "schema": "molsysmt.loop_benchmark_assessment@1",
            "case": plan["case"],
            "molsysmt_version": msm.__version__,
            "source_sha256": plan["source_sha256"],
            "assessment_context": plan["assessment_context"],
            "selection_rule": "first_admissible_in_input_order",
            "selected_candidate_id": accepted,
            "assessment_seconds": perf_counter() - started,
            "candidates": results,
        },
    )
    return accepted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="operation", required=True)
    prepare = subparsers.add_parser("stage")
    prepare.add_argument("case", choices=CASES)
    prepare.add_argument("directory", type=Path)
    prepare.add_argument("--reference-directory", type=Path)
    generate = subparsers.add_parser("pdbfixer")
    generate.add_argument("directory", type=Path)
    generate.add_argument("output", type=Path)
    generate.add_argument("--reference-directory", type=Path)
    generate.add_argument("--attempts", type=int, required=True)
    generate.add_argument("--seconds", type=float, required=True)
    generate.add_argument("--seed", type=int, required=True)
    receive = subparsers.add_parser("assess")
    receive.add_argument("directory", type=Path)
    receive.add_argument("output", type=Path)
    providers = receive.add_mutually_exclusive_group(required=True)
    providers.add_argument("--batch", type=Path)
    providers.add_argument("--rosetta-pdb", type=Path, nargs="+")
    receive.add_argument("--chain-index", type=int)
    receive.add_argument("--reference-directory", type=Path)
    args = parser.parse_args()
    if args.operation == "stage":
        stage(args.case, args.directory, args.reference_directory)
        return
    if args.operation == "pdbfixer":
        write_json(
            args.output,
            pdbfixer_batch(
                args.directory,
                args.reference_directory,
                args.attempts,
                args.seconds,
                args.seed,
            ),
        )
        return
    if args.chain_index is not None and args.chain_index < 0:
        parser.error("--chain-index must be nonnegative")
    if args.chain_index is not None and args.batch is not None:
        parser.error("--chain-index requires --rosetta-pdb")
    plan_path = args.directory / "plan.json"
    if args.batch is not None:
        batch = json.loads(args.batch.read_text())
    else:
        plan = json.loads(plan_path.read_text())
        batch = rosetta_batch(
            plan, checksum(plan_path), args.rosetta_pdb, args.chain_index
        )
    selected = assess(args.directory, batch, args.output, args.reference_directory)
    print(f"Selected candidate: {selected if selected is not None else 'none'}")


if __name__ == "__main__":
    main()
