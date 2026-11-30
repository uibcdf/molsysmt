"""Compare reference-independent rankings on the same refined loop candidates."""

import argparse
import json
from pathlib import Path

import numpy as np

import molsysmt as msm
from devtools.scripts.qualify_loop_candidates import (
    BACKBONE,
    checksum,
    load_case,
    write_json,
)
from devtools.scripts.qualify_loop_refinement import (
    HYDROGEN_SEED,
    OBSTACLE_DISTANCE_NM,
    OBSTACLE_STIFFNESS,
    OMEGA_STIFFNESS,
    PH,
)
from molsysmt import pyunitwizard as puw
from molsysmt.build._side_chain_rotamers import _CHI_PATHS, _library
from molsysmt.build.build_peptide import _dihedral_degrees, _wrap_degrees
from molsysmt.native import Structures

PLAN_SCHEMA = "molsysmt.loop_ranking_plan@1"
PROFILE = {
    "hydrogen_pH": PH,
    "hydrogen_seed": HYDROGEN_SEED,
    "max_iterations": 350,
    "obstacle_distance_nm": OBSTACLE_DISTANCE_NM,
    "obstacle_stiffness_kj_per_mol_nm2": OBSTACLE_STIFFNESS,
    "omega_stiffness_kj_per_mol": OMEGA_STIFFNESS,
}
CONTACT_DISTANCE_NM = 0.35
CRITERIA = {
    "provider_order": ("provider_rank", 1),
    "original_clash_order": ("clash_rank", 1),
    "peptide_planarity": ("omega_error_degrees", 1),
    "backbone_preservation": ("backbone_shift_angstrom", 1),
    "chi1_rotamer_centers": ("chi1_error_degrees", 1),
    "retained_protein_contacts": ("contact_group_pairs", -1),
}


def backbone(groups):
    return np.asarray([group[atom] for group in groups for atom in BACKBONE])


def rmsd(first, second):
    return float(np.sqrt(np.mean(np.sum((first - second) ** 2, axis=1))))


def select_candidates(candidates, diagnosis, budget):
    """Interleave provider, raw clash and max-min fixed-frame backbone orders."""
    ids = [row["candidate_id"] for row in candidates]
    provider_ranks = {label: rank for rank, label in enumerate(ids, 1)}
    clash_order = [row["candidate_id"] for row in diagnosis]
    clash_ranks = {label: rank for rank, label in enumerate(clash_order, 1)}
    if (
        len(ids) != len(provider_ranks)
        or len(clash_order) != len(ids)
        or provider_ranks.keys() != clash_ranks.keys()
        or any(
            provider_ranks[row["candidate_id"]] != row["provider_rank"]
            for row in diagnosis
        )
    ):
        raise ValueError(
            "The clash diagnosis must cover the same candidates and provider order."
        )
    if not 1 <= budget <= len(ids):
        raise ValueError("The budget must be between one and the number of candidates.")

    xyz = np.stack(
        [backbone(row["residue_coordinates_angstrom"]) for row in candidates]
    )
    if not np.isfinite(xyz).all():
        raise ValueError("The candidate backbones must have finite coordinates.")
    remaining = set(ids)
    nearest = np.full(len(ids), np.inf)
    selected = []
    streams = ("provider_order", "original_clash_order", "backbone_diversity")
    for step in range(budget):
        stream = streams[step % len(streams)]
        if stream == "backbone_diversity":
            label = ids[int(np.argmax(nearest))]
        else:
            order = ids if stream == "provider_order" else clash_order
            label = next(label for label in order if label in remaining)
        remaining.remove(label)
        index = provider_ranks[label] - 1
        distance = np.mean(np.sum((xyz - xyz[index]) ** 2, axis=2), axis=1)
        nearest = np.minimum(nearest, distance)
        nearest[index] = -np.inf
        selected.append(
            dict(
                candidate_id=label,
                stream=stream,
                provider_rank=index + 1,
                clash_rank=clash_ranks[label],
            )
        )
    return selected


def plan(assessment, diagnosis, budgets):
    batch = json.loads(assessment.read_text())
    clash = json.loads(diagnosis.read_text())
    identity = dict(
        case=batch["case"],
        source_sha256=batch["source_sha256"],
        assessment_sha256=checksum(assessment),
    )
    if any(clash.get(key) != value for key, value in identity.items()):
        raise ValueError("The clash diagnosis is from a different assessment.")
    return dict(
        schema=PLAN_SCHEMA,
        **identity,
        diagnosis_sha256=checksum(diagnosis),
        budgets=budgets,
        refinement_mode="omega_restraints",
        refinement=PROFILE,
        contact_distance_nm=CONTACT_DISTANCE_NM,
        rotamer_table_sha256=_library()[1],
        criteria={rule: list(score) for rule, score in CRITERIA.items()},
        candidates=select_candidates(
            batch["candidates"], clash["ranked_candidates"], max(budgets)
        ),
    )


def chi1_error(groups, names):
    table, _ = _library()
    errors = []
    for group, name in zip(groups, names, strict=True):
        if name not in _CHI_PATHS:
            continue
        quartet = ("N", "CA", "CB", _CHI_PATHS[name][0])
        angle = _dihedral_degrees(*(np.asarray(group[atom]) for atom in quartet))
        if angle is None:
            raise ValueError(f"Undefined chi1 for {name}.")
        centers = np.asarray(
            [chi[0] for _, _, _, chi in table["residues"][name]["rotamers"]]
        )
        errors.append(np.min(np.abs(_wrap_degrees(angle - centers))))
    return (float(np.sqrt(np.mean(np.square(errors)))) if errors else 0.0, len(errors))


def contact_group_pairs(groups, fixed_xyz, fixed_groups):
    xyz = np.asarray([point for group in groups for point in group.values()])
    moving_groups = np.repeat(np.arange(len(groups)), [len(group) for group in groups])
    structures = Structures(
        coordinates=puw.quantity(np.concatenate((xyz, fixed_xyz))[None], "angstrom")
    )
    moving, fixed = np.nonzero(
        msm.structure.get_contacts(
            structures,
            selection=np.arange(len(xyz)),
            selection_2=np.arange(len(xyz), len(xyz) + len(fixed_xyz)),
            threshold=puw.quantity(CONTACT_DISTANCE_NM, "nm"),
            pbc=False,
            parallel=False,
            use_gpu=False,
            cell_list=False,
        )[0]
    )
    return len(
        np.unique(np.column_stack((moving_groups[moving], fixed_groups[fixed])), axis=0)
    )


def ranks(rows):
    """Rank the accepted records, using only the predeclared score columns."""
    accepted = [row for row in rows if row["status"] == "accepted"]
    return {
        rule: [
            row["candidate_id"]
            for row in sorted(
                accepted, key=lambda row: (direction * row[field], row["provider_rank"])
            )
        ]
        for rule, (field, direction) in CRITERIA.items()
    }


def recovery(ranked, labels):
    if not ranked:
        return dict(
            first=None, best_of_first_three=None, best_in_pool=None, best_rank=None
        )
    best = min(ranked, key=labels.__getitem__)
    return dict(
        first=labels[ranked[0]],
        best_of_first_three=min(labels[label] for label in ranked[:3]),
        best_in_pool=labels[best],
        best_rank=ranked.index(best) + 1,
    )


def compare(assessment, plan_path, receipts, references):
    batch = json.loads(assessment.read_text())
    selection = json.loads(plan_path.read_text())
    case = batch["case"]
    identity = dict(
        case=case,
        source_sha256=batch["source_sha256"],
        assessment_sha256=checksum(assessment),
    )
    if (
        selection.get("schema") != PLAN_SCHEMA
        or selection.get("refinement") != PROFILE
        or selection.get("refinement_mode") != "omega_restraints"
        or selection.get("contact_distance_nm") != CONTACT_DISTANCE_NM
        or selection.get("rotamer_table_sha256") != _library()[1]
        or selection.get("criteria")
        != {rule: list(score) for rule, score in CRITERIA.items()}
        or any(selection.get(key) != value for key, value in identity.items())
    ):
        raise ValueError(
            "The frozen plan does not match the assessment and score definitions."
        )

    path, source, gaps, _, _, _ = load_case(case, references)
    if checksum(path) != identity["source_sha256"]:
        raise ValueError("The benchmark input differs from the assessment source.")
    (((chain, position), names),) = gaps.items()
    flanks = source.topology.chain_groups[chain][position - 1 : position + 1]
    atoms, groups = source.topology.atoms, source.topology.groups
    protein = groups.index[groups.group_type.eq("amino acid")]
    retained = (
        atoms.group_index.isin(protein).to_numpy()
        & ~atoms.group_index.isin(flanks).to_numpy()
    )
    retained &= atoms.atom_type.ne("H").to_numpy()
    fixed_xyz = puw.get_value(source.structures.coordinates, to_unit="angstrom")[
        0, retained
    ]
    fixed_groups = atoms.group_index.to_numpy()[retained]

    inputs = {row["candidate_id"]: row for row in batch["candidates"]}
    rows, stages = [], {}
    for candidate in selection["candidates"]:
        label = candidate["candidate_id"]
        filename = receipts / f"{case}-{label}.json"
        raw = inputs[label]
        if not filename.is_file():
            rows.append(dict(**candidate, status="no_receipt"))
            continue
        receipt = json.loads(filename.read_text())
        expected = dict(
            schema="molsysmt.loop_refinement_benchmark@1",
            **identity,
            **PROFILE,
            candidate_id=label,
            retained_observed_atoms=len(atoms),
        )
        if any(receipt.get(key) != value for key, value in expected.items()):
            raise ValueError(
                f"Refinement receipt {filename.name} does not match the plan."
            )
        (stage,) = [
            stage for stage in receipt["stages"] if stage["mode"] == "omega_restraints"
        ]
        stages[label] = stage
        refined = stage["residue_coordinates_angstrom"]
        omega = np.abs(np.asarray(stage["omega_rad"]))
        chi1, n_chi1 = chi1_error(refined, names)
        rows.append(
            dict(
                **candidate,
                status="accepted" if stage["accepted"] else "geometry_rejected",
                receipt_sha256=checksum(filename),
                openmm_version=stage["openmm_version"],
                forcefield_resources=stage["forcefield_resources"],
                converged=stage["converged"],
                omega_error_degrees=float(
                    np.degrees(np.sqrt(np.mean(np.minimum(omega, np.pi - omega) ** 2)))
                ),
                backbone_shift_angstrom=rmsd(
                    backbone(raw["residue_coordinates_angstrom"]), backbone(refined)
                ),
                chi1_error_degrees=chi1,
                n_chi1_groups=n_chi1,
                contact_group_pairs=contact_group_pairs(
                    refined, fixed_xyz, fixed_groups
                ),
            )
        )

    orders = {budget: ranks(rows[:budget]) for budget in selection["budgets"]}
    # Read the withheld-coordinate measurements only after every order is fixed.
    labels = {label: stage["backbone_rmsd_angstrom"] for label, stage in stages.items()}
    for row in rows:
        label = row["candidate_id"]
        row["raw_backbone_rmsd_angstrom"] = inputs[label]["backbone_rmsd_angstrom"]
        if label in stages:
            row["refined_backbone_rmsd_angstrom"] = labels[label]
            row["ca_handedness_disagreements"] = stages[label][
                "ca_handedness_disagreements"
            ]
    return dict(
        schema="molsysmt.loop_ranking_benchmark@1",
        **identity,
        plan_sha256=checksum(plan_path),
        candidates=rows,
        budgets=[
            dict(
                budget=budget,
                completed=sum(row["status"] != "no_receipt" for row in rows[:budget]),
                accepted=len(ranked["provider_order"]),
                orders=ranked,
                recovery={
                    rule: recovery(order, labels) for rule, order in ranked.items()
                },
            )
            for budget, ranked in orders.items()
        ],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="action", required=True)
    planning = subparsers.add_parser("plan")
    planning.add_argument("assessment", type=Path)
    planning.add_argument("diagnosis", type=Path)
    planning.add_argument("output", type=Path)
    planning.add_argument("--budgets", type=int, nargs="+", default=[6, 12])
    comparison = subparsers.add_parser("compare")
    comparison.add_argument("assessment", type=Path)
    comparison.add_argument("plan", type=Path)
    comparison.add_argument("receipts", type=Path)
    comparison.add_argument("output", type=Path)
    comparison.add_argument("--reference-directory", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "plan":
        budgets = sorted(set(args.budgets))
        if budgets[0] < 1:
            parser.error("Budgets must be positive.")
        result = plan(args.assessment, args.diagnosis, budgets)
    else:
        result = compare(
            args.assessment, args.plan, args.receipts, args.reference_directory
        )
    write_json(args.output, result)


if __name__ == "__main__":
    main()
