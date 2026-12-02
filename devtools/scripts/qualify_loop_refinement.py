"""Assess fixed-environment relaxation on the declared internal-loop benchmarks."""

import argparse
import json
from collections import Counter
from pathlib import Path
from time import perf_counter

import numpy as np

import molsysmt as msm
from devtools.scripts.qualify_loop_candidates import (
    BACKBONE,
    checksum,
    load_case,
    measurement_values,
    positions,
    write_json,
)
from molsysmt import pyunitwizard as puw
from molsysmt.build._loop_modeling import CALLER, _screen_geometry
from molsysmt.build._loop_refinement import (
    CA_VOLUME_STIFFNESS,
    HYDROGEN_SEED,
    OBSTACLE_DISTANCE_NM,
    OBSTACLE_STIFFNESS,
    OMEGA_STIFFNESS,
    PH,
    STEREOCHEMISTRY_MODE,
    STEREOCHEMISTRY_OMEGA_STIFFNESS,
    prepare,
    relax,
)
from molsysmt.build._loop_refinement import (
    add_ca_volume_restraints as add_ca_volume_restraints,
)
from molsysmt.build._loop_refinement import (
    add_fixed_obstacles as add_fixed_obstacles,
)
from molsysmt.build._loop_refinement import (
    add_omega_restraints as add_omega_restraints,
)
from molsysmt.build._peptide_junctions import alpha_carbon_handedness

MODES = ("sidechains", "whole_loop", "omega_restraints")


def insert_candidate(source, gaps, detection, row):
    (key,) = gaps
    payload = {
        key: [
            {name: puw.quantity(xyz, "angstrom") for name, xyz in group.items()}
            for group in row["residue_coordinates_angstrom"]
        ]
    }
    result = msm.build.add_missing_residues(
        source, gaps, payload, detection_report=detection, return_report=True
    )
    return result["molecular_system"], result["report"]


def clash_roles(system, geometry, generated):
    atoms, groups = system.topology.atoms, system.topology.groups
    generated = set(generated)
    counts = Counter()
    for first, second in geometry["clashes"]["clash_atom_pairs"]:
        if first in generated and second in generated:
            counts["within_loop"] += 1
            continue
        moving, fixed = (first, second) if first in generated else (second, first)
        role = "backbone" if atoms.atom_name.iat[moving] in BACKBONE else "sidechain"
        fixed_type = str(groups.group_type.iat[atoms.group_index.iat[fixed]])
        counts[role] += 1
        counts[f"{role}_to_{fixed_type}"] += 1
    return dict(counts)


def diagnose(source, gaps, detection, rows, *, check_standard_l=False):
    entries = []
    for rank, row in enumerate(rows, start=1):
        if row.get("status") == "rejected_input":
            continue
        assembled, report = insert_candidate(source, gaps, detection, row)
        geometry = report["geometry"]
        generated = report["generated_atom_indices"]
        entry = dict(
            candidate_id=row["candidate_id"],
            provider_rank=rank,
            junctions_within_cn_bounds=geometry["cn_distance_within_bounds"].tolist(),
            **clash_roles(assembled, geometry, generated),
        )
        if check_standard_l:
            groups = np.unique(assembled.topology.atoms.group_index.iloc[generated])
            _, signs = alpha_carbon_handedness(assembled, groups, CALLER)
            entry["non_l_alpha_carbons"] = int(np.count_nonzero(signs != 1))
        entries.append(entry)
    return sorted(
        entries,
        key=lambda row: (
            row.get("backbone", 0),
            row.get("backbone", 0) + row.get("sidechain", 0),
            row.get("within_loop", 0),
            row["provider_rank"],
        ),
    )


def heavy_atoms(system, group_indices):
    atoms = system.topology.atoms
    coordinates = puw.get_value(system.structures.coordinates, to_unit="angstrom")[0]
    rows = []
    for group in group_indices:
        indices = np.flatnonzero(atoms.group_index.eq(group) & atoms.atom_type.ne("H"))
        rows.append(
            dict(
                zip(
                    atoms.atom_name.iloc[indices],
                    coordinates[indices].tolist(),
                    strict=True,
                )
            )
        )
    return rows


def reference_geometry(system, groups, geometry, generated, backbone_ref, signs_ref):
    """Measure loop recovery in the fixed source frame, after candidate selection."""
    screen = _screen_geometry(system, geometry, generated)
    result = dict(
        accepted=screen["passes_geometry_screen"],
        environment_close_pairs=screen["environment_clashes"],
        within_gap_close_pairs=screen["within_loop_clashes"],
        clash_roles=clash_roles(system, geometry, generated),
        omega_outside_screen=int(np.count_nonzero(~screen["omega_planar"])),
        ca_handedness_disagreements=None,
        non_l_alpha_carbon_group_indices=screen[
            "non_l_alpha_carbon_group_indices"
        ].tolist(),
        cn_distances_nm=measurement_values(geometry["cn_distance"]),
        cn_distance_within_bounds=geometry["cn_distance_within_bounds"].tolist(),
        adjacent_angles_rad=measurement_values(geometry["adjacent_angles"]),
        adjacent_angle_within_bounds=screen["adjacent_angle_within_bounds"].tolist(),
        omega_rad=measurement_values(geometry["omega"]),
        terminal_loop_carbonyl_deviation_degrees=None,
        backbone_rmsd_angstrom=None,
        residue_coordinates_angstrom=heavy_atoms(system, groups),
    )
    if backbone_ref is None:
        return result

    backbone = positions(system, groups, BACKBONE)
    # C-to-O directions for the first and last generated groups at the gap ends.
    carbonyls = backbone.reshape(-1, len(BACKBONE), 3)[[0, -1], -2:]
    reference = backbone_ref.reshape(-1, len(BACKBONE), 3)[[0, -1], -2:]
    vectors = carbonyls[:, 1] - carbonyls[:, 0]
    expected = reference[:, 1] - reference[:, 0]
    norms = np.linalg.norm(vectors, axis=1) * np.linalg.norm(expected, axis=1)
    cosines = np.divide(
        np.sum(vectors * expected, axis=1),
        norms,
        out=np.full(2, np.nan),
        where=norms > 0,
    )
    deviations = np.degrees(np.arccos(np.clip(cosines, -1, 1)))
    _, signs = alpha_carbon_handedness(system, groups, CALLER)
    result.update(
        ca_handedness_disagreements=int(np.count_nonzero(signs != signs_ref)),
        terminal_loop_carbonyl_deviation_degrees=measurement_values(deviations),
        backbone_rmsd_angstrom=float(
            np.sqrt(np.mean(np.sum((backbone - backbone_ref) ** 2, axis=1)))
        ),
    )
    return result


def assert_observed_coordinates(system, retained, original):
    coordinates = puw.get_value(system.structures.coordinates, to_unit="nm")
    observed = coordinates[:, retained]
    if observed.dtype != original.dtype or observed.tobytes() != original.tobytes():
        raise AssertionError("The benchmark changed observed atom coordinates.")


def evaluate(
    source,
    gaps,
    detection,
    reference,
    withheld,
    row,
    modes,
    iterations,
    *,
    complete_fixed_termini=False,
):
    start = perf_counter()
    assembled, report = insert_candidate(source, gaps, detection, row)
    retained = report["atom_map"]["source_to_output_atom_indices"]
    if (retained < 0).any():
        raise ValueError(
            "The benchmark requires all observed atoms to survive insertion."
        )
    original = puw.get_value(source.structures.coordinates, to_unit="nm")
    assert_observed_coordinates(assembled, retained, original)
    generated = report["generated_atom_indices"]
    groups = np.unique(assembled.topology.atoms.group_index.iloc[generated])
    reference_backbone, reference_signs = None, None
    if reference is not None:
        reference_backbone = positions(reference, withheld, BACKBONE)
        _, reference_signs = alpha_carbon_handedness(reference, withheld, CALLER)
    initial = reference_geometry(
        assembled,
        groups,
        report["geometry"],
        generated,
        reference_backbone,
        reference_signs,
    )
    prepared = prepare(
        assembled, generated, complete_fixed_termini=complete_fixed_termini
    )
    prepare_seconds = perf_counter() - start
    stages = []
    for mode in modes:
        start = perf_counter()
        relaxed, minimization, recipes, n_mobile, n_fixed = relax(
            assembled, report, prepared, mode, iterations
        )
        assert_observed_coordinates(relaxed, retained, original)
        geometry = msm.build.assess_peptide_junctions(
            relaxed, report["introduced_group_pairs"], selection=generated
        )
        stages.append(
            dict(
                mode=mode,
                **reference_geometry(
                    relaxed,
                    groups,
                    geometry,
                    generated,
                    reference_backbone,
                    reference_signs,
                ),
                forcefield_resources=recipes,
                openmm_version=minimization["engine_version"],
                iterations=minimization["iterations"],
                stop_reason=minimization["stop_reason"],
                converged=minimization["converged"],
                mobile_particles=n_mobile,
                fixed_particles=n_fixed,
                wall_seconds=perf_counter() - start,
            )
        )
        if mode == STEREOCHEMISTRY_MODE:
            stages[-1]["stereochemistry_restraints"] = {
                "omega_stiffness_kj_per_mol": STEREOCHEMISTRY_OMEGA_STIFFNESS,
                "normalized_ca_volume_stiffness_kj_per_mol": CA_VOLUME_STIFFNESS,
            }
    return dict(
        candidate_id=row["candidate_id"],
        retained_observed_atoms=len(retained),
        added_residue_atoms=len(generated),
        complete_fixed_termini=complete_fixed_termini,
        completed_fixed_atoms=prepared["completed_fixed_atoms"],
        obstacle_groups=prepared["obstacle_groups"],
        obstacle_heavy_atoms=len(prepared["obstacle_coordinates_nm"]),
        hydrogen_variants=prepared["hydrogen_variants"],
        prepare_seconds=prepare_seconds,
        initial=initial,
        stages=stages,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assessment", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--reference-directory", type=Path)
    parser.add_argument(
        "--candidate",
        help="Stored candidate ID or 'experimental'. Omit to diagnose clashes.",
    )
    parser.add_argument(
        "--modes", choices=(*MODES, STEREOCHEMISTRY_MODE), nargs="+", default=MODES
    )
    parser.add_argument("--iterations", type=int, default=350)
    parser.add_argument(
        "--check-standard-l",
        action="store_true",
        help="Count non-L C-alpha centers during pre-relaxation diagnosis.",
    )
    parser.add_argument(
        "--complete-fixed-termini",
        action="store_true",
        help="Complete uncapped ends in the mechanical copy before adding hydrogens.",
    )
    args = parser.parse_args()
    if args.iterations <= 0:
        parser.error("--iterations must be positive")
    if args.check_standard_l and args.candidate is not None:
        parser.error("--check-standard-l applies to pre-relaxation diagnosis")
    batch = json.loads(args.assessment.read_text())
    path, source, gaps, detection, reference, withheld = load_case(
        batch["case"], args.reference_directory
    )
    if batch["source_sha256"] != checksum(path):
        raise ValueError("The benchmark source checksum does not match.")
    result = dict(
        schema="molsysmt.loop_refinement_benchmark@1",
        case=batch["case"],
        source_sha256=batch["source_sha256"],
        assessment_sha256=checksum(args.assessment),
    )
    if args.candidate is None:
        result["ranked_candidates"] = diagnose(
            source,
            gaps,
            detection,
            batch["candidates"],
            check_standard_l=args.check_standard_l,
        )
    else:
        if args.candidate == "experimental":
            if reference is None:
                parser.error("The experimental candidate requires held-out coordinates.")
            row = dict(
                candidate_id="experimental",
                residue_coordinates_angstrom=heavy_atoms(reference, withheld),
            )
        else:
            (row,) = [
                r
                for r in batch["candidates"]
                if str(r["candidate_id"]) == args.candidate
            ]
        result.update(
            hydrogen_pH=PH,
            hydrogen_seed=HYDROGEN_SEED,
            max_iterations=args.iterations,
            obstacle_distance_nm=OBSTACLE_DISTANCE_NM,
            obstacle_stiffness_kj_per_mol_nm2=OBSTACLE_STIFFNESS,
            omega_stiffness_kj_per_mol=(
                STEREOCHEMISTRY_OMEGA_STIFFNESS
                if STEREOCHEMISTRY_MODE in args.modes and "omega_restraints" not in args.modes
                else OMEGA_STIFFNESS
            ),
            **evaluate(
                source,
                gaps,
                detection,
                reference,
                withheld,
                row,
                args.modes,
                args.iterations,
                complete_fixed_termini=args.complete_fixed_termini,
            ),
        )
    write_json(args.output, result)


if __name__ == "__main__":
    main()
