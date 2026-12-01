"""Assess fixed-environment relaxation on the declared internal-loop benchmarks."""

import argparse
import json
import random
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
from molsysmt.build._peptide_junctions import (
    alpha_carbon_handedness,
    group_atom,
    named_atoms,
)
from molsysmt.structure._tetrahedral_geometry import signed_tetrahedral_volume_times_six

MODES = ("sidechains", "whole_loop", "omega_restraints")
STEREOCHEMISTRY_MODE = "stereochemistry_restraints"
PH = 7.0
HYDROGEN_SEED = 711
OBSTACLE_DISTANCE_NM = 0.20
OBSTACLE_STIFFNESS = 5000.0  # kJ/(mol nm^2)
OMEGA_STIFFNESS = 100.0  # kJ/mol for an OpenMM periodic torsion of order one
STEREOCHEMISTRY_OMEGA_STIFFNESS = 2000.0  # kJ/mol for a periodic torsion of order one
CA_VOLUME_STIFFNESS = 1000.0  # kJ/mol for the signed volume divided by its initial value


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


def prepare(assembled, generated, *, complete_fixed_termini=False):
    atoms, groups = assembled.topology.atoms, assembled.topology.groups
    supported = groups.group_type.take(atoms.group_index).isin(["amino acid", "water"])
    supported = supported.to_numpy(dtype=bool)
    bonds = assembled.chemical_states.get_bonds()[["atom1_index", "atom2_index"]]
    endpoints = supported[bonds.to_numpy(dtype=int)]
    if not supported[generated].all() or np.any(endpoints[:, 0] != endpoints[:, 1]):
        raise ValueError(
            "The mechanical subset would omit generated atoms or cut bonds."
        )

    kept = np.flatnonzero(supported)
    physical = msm.extract(assembled, selection=kept)
    original = puw.get_value(assembled.structures.coordinates, to_unit="nm")[0]
    np.testing.assert_array_equal(
        puw.get_value(physical.structures.coordinates, to_unit="nm")[0], original[kept]
    )
    if physical.topology.atoms.atom_id.tolist() != atoms.atom_id.iloc[kept].tolist():
        raise ValueError("The mechanical subset changed its atom correspondence.")

    original_to_physical = np.arange(len(kept))
    completed_fixed_atoms = 0
    if complete_fixed_termini:
        repair = msm.build.add_missing_terminal_cappings(
            physical, pH=PH, keep_ids=True, return_report=True
        )
        physical = repair["molecular_system"]
        original_to_physical = repair["report"]["source_to_output_atom_indices"]
        if (original_to_physical < 0).any():
            raise ValueError("Mechanical preparation removed an observed atom.")
        completed_fixed_atoms = physical.topology.n_atoms - len(kept)

    random.seed(HYDROGEN_SEED)
    preparation = msm.build.add_missing_hydrogens(
        physical, pH=PH, engine="OpenMM", return_report=True
    )
    hydrated = preparation["molecular_system"]
    report = preparation["report"]
    correspondence = report["atom_map"]["source_to_output_atom_indices"]
    if (correspondence < 0).any():
        raise ValueError("Hydrogen addition changed the retained atom inventory.")
    hydrated_xyz = puw.get_value(hydrated.structures.coordinates, to_unit="nm")[0]
    np.testing.assert_array_equal(
        hydrated_xyz[correspondence[original_to_physical]], original[kept]
    )
    atom_to_particle = np.full(len(original), -1, dtype=np.int64)
    atom_to_particle[kept] = correspondence[original_to_physical]
    topology = msm.convert(hydrated, to_form="openmm.Topology")
    observed = [
        (a.name, a.id, a.residue.index, a.residue.chain.index) for a in topology.atoms()
    ]
    expected = list(
        hydrated.topology.atoms[
            ["atom_name", "atom_id", "group_index", "chain_index"]
        ].itertuples(index=False, name=None)
    )
    if observed != expected:
        raise ValueError(
            "The OpenMM topology changed the prepared particle correspondence."
        )

    obstacle_indices = np.flatnonzero(~supported & atoms.atom_type.ne("H").to_numpy())
    omitted = np.unique(atoms.group_index.iloc[np.flatnonzero(~supported)])
    return dict(
        topology=topology,
        coordinates_nm=hydrated_xyz,
        atom_to_particle=atom_to_particle,
        added_hydrogens=report["generated_output_atom_indices"],
        hydrogen_parents=report["generated_parent_output_atom_indices"],
        hydrogen_variants=report["selected_group_variants"],
        obstacle_coordinates_nm=original[obstacle_indices],
        obstacle_groups=groups.group_name.iloc[omitted].tolist(),
        completed_fixed_atoms=completed_fixed_atoms,
    )


def add_fixed_obstacles(system, movable_heavy_particles, centers):
    from openmm import CustomExternalForce

    if not len(centers):
        return
    force = CustomExternalForce(
        "0.5*k*max(0,rmin-r)^2; r=sqrt((x-x0)^2+(y-y0)^2+(z-z0)^2+1e-12)"
    )
    force.addGlobalParameter("rmin", OBSTACLE_DISTANCE_NM)
    force.addGlobalParameter("k", OBSTACLE_STIFFNESS)
    for name in ("x0", "y0", "z0"):
        force.addPerParticleParameter(name)
    for index in movable_heavy_particles:
        for center in centers:
            force.addParticle(int(index), center)
    force.setForceGroup(31)
    system.addForce(force)


def add_omega_restraints(system, atom_to_particle, geometry, *, stiffness=OMEGA_STIFFNESS):
    from openmm import PeriodicTorsionForce

    quartets = atom_to_particle[geometry["atom_quartets"]]
    if (quartets < 0).any():
        raise ValueError(
            "A peptide restraint references an atom outside the force field."
        )
    force = PeriodicTorsionForce()
    for quartet, omega in zip(quartets, geometry["omega"], strict=True):
        nearest_planar = 0.0 if abs(omega) < np.pi / 2 else np.pi
        # OpenMM's 1+cos(theta-phase) reaches its minimum at phase+pi.
        force.addTorsion(*map(int, quartet), 1, nearest_planar - np.pi, stiffness)
    force.setForceGroup(30)
    system.addForce(force)


def add_ca_volume_restraints(system, assembled, generated, atom_to_particle, xyz):
    """Restrain each generated non-glycine C-alpha to its initial signed volume."""
    from openmm import CustomCompoundBondForce

    groups = np.unique(assembled.topology.atoms.group_index.iloc[generated])
    groups, signs = alpha_carbon_handedness(assembled, groups, CALLER)
    if not groups.size:
        return
    if np.any(signs != 1):
        raise ValueError("Chirality restraints require an initial L C-alpha geometry.")

    atoms = named_atoms(assembled.topology)
    quartets = atom_to_particle[
        [
            [group_atom(atoms, group, name, CALLER) for name in ("CA", "N", "C", "CB")]
            for group in groups
        ]
    ]
    if (quartets < 0).any():
        raise ValueError("A chirality restraint references an atom outside the force field.")
    volumes = signed_tetrahedral_volume_times_six(xyz[quartets])
    force = CustomCompoundBondForce(
        4,
        "0.5*k_ca*(v/v0-1)^2;"
        "v=ax*(by*cz-bz*cy)+ay*(bz*cx-bx*cz)+az*(bx*cy-by*cx);"
        "ax=x2-x1; ay=y2-y1; az=z2-z1;"
        "bx=x3-x1; by=y3-y1; bz=z3-z1;"
        "cx=x4-x1; cy=y4-y1; cz=z4-z1",
    )
    force.addGlobalParameter("k_ca", CA_VOLUME_STIFFNESS)
    force.addPerBondParameter("v0")
    for quartet, volume in zip(quartets, volumes, strict=True):
        force.addBond(list(map(int, quartet)), [float(volume)])
    force.setForceGroup(29)
    system.addForce(force)


def relax(assembled, report, prepared, mode, iterations):
    from openmm import Context, Platform, VerletIntegrator, app, unit

    resources = msm.molecular_mechanics.get_engine_forcefield(
        "AMBER14", water_model="TIP3P"
    )
    forcefield = app.ForceField(*resources)
    system = forcefield.createSystem(
        prepared["topology"],
        nonbondedMethod=app.NoCutoff,
        constraints=None,
        rigidWater=False,
    )
    generated = report["generated_atom_indices"]
    positions_before = prepared["coordinates_nm"]
    atom_map = prepared["atom_to_particle"]
    heavy = atom_map[generated]
    if mode == "sidechains":
        names = assembled.topology.atoms.atom_name.iloc[generated]
        moving_heavy = heavy[~names.isin(BACKBONE).to_numpy()]
    else:
        moving_heavy = heavy
    attached_hydrogens = prepared["added_hydrogens"][
        np.isin(prepared["hydrogen_parents"], moving_heavy)
    ]
    mobile = np.concatenate([moving_heavy, attached_hydrogens])
    fixed = np.setdiff1d(np.arange(len(positions_before)), mobile)
    for index in fixed:
        system.setParticleMass(int(index), 0.0)
    add_fixed_obstacles(system, moving_heavy, prepared["obstacle_coordinates_nm"])
    if mode == "omega_restraints":
        add_omega_restraints(system, atom_map, report["geometry"])
    elif mode == STEREOCHEMISTRY_MODE:
        add_omega_restraints(
            system, atom_map, report["geometry"], stiffness=STEREOCHEMISTRY_OMEGA_STIFFNESS
        )
        add_ca_volume_restraints(system, assembled, generated, atom_map, positions_before)

    integrator = VerletIntegrator(0.001)
    context = Context(
        system,
        integrator,
        Platform.getPlatformByName("CPU"),
        {"Threads": "1", "DeterministicForces": "true"},
    )
    context.setPositions(positions_before * unit.nanometer)
    result = msm.molecular_mechanics.potential_energy_minimization(
        context, in_place=True, max_iterations=iterations, return_report=True
    )["report"]
    changed = context.getState(getPositions=True).getPositions(asNumpy=True)
    changed = changed.value_in_unit(unit.nanometer)
    np.testing.assert_array_equal(changed[fixed], positions_before[fixed])
    coordinates = puw.get_value(assembled.structures.coordinates, to_unit="nm").copy()
    coordinates[0, generated] = changed[heavy]
    relaxed = assembled.copy()
    msm.set(relaxed, coordinates=puw.quantity(coordinates, "nm"))
    return relaxed, result, resources, len(mobile), len(fixed)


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
