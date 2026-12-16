"""Prepare a verified periodic AMBER model for fixed-solute minimization."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.atom_maps import SCHEMA, compose, map_sha256
from molsysmt._private.mechanical_identity import coordinates_nm_sha256
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

from .build_system_with_fixed_particles import _fixed_copy


def _partition_constraints(system, fixed, positions, caller):
    """Measure whole molecules before OpenMM projects the mobile distances."""
    from openmm import unit

    omitted = []
    max_fixed = max_mobile = None
    for index in range(system.getNumConstraints()):
        a, b, length = system.getConstraintParameters(index)
        if fixed[a] != fixed[b]:
            raise StructuralInconsistencyError(
                reason="A distance constraint crosses the fixed-solute boundary.",
                caller=caller,
            )
        target = length.value_in_unit(unit.nanometer)
        error = float(abs(np.linalg.norm(positions[a] - positions[b]) - target))
        if not np.isfinite(error) or target <= 0:
            raise StructuralInconsistencyError(
                reason="Invalid initial constraint distance.", caller=caller
            )
        if fixed[a]:
            omitted.append(index)
            max_fixed = error if max_fixed is None else max(max_fixed, error)
        else:
            max_mobile = error if max_mobile is None else max(max_mobile, error)
    return omitted, dict(
        fixed_constraint_policy="omit_in_working_system_only",
        n_fixed_constraints=len(omitted),
        n_mobile_constraints=system.getNumConstraints() - len(omitted),
        n_mixed_constraints=0,
        initial_max_fixed_deviation_nm=max_fixed,
        initial_max_mobile_deviation_nm=max_mobile,
    )


def prepare_solvent_relaxation(source, model, inputs, mobile, positions, caller):
    from openmm import unit

    from molsysmt.molecular_mechanics import verify_solvated_amber_model

    from ._system_identity import system_sha256

    if model.get("molecular_system") is not source:
        raise ArgumentError(
            "molecular_system",
            caller=caller,
            message="Use the original wet MolSys from build_solvated_amber_model.",
        )
    verification = verify_solvated_amber_model(
        inputs["molecular_system"], inputs["prepared_model"], model
    )
    if verification["status"] != "verified":
        raise StructuralInconsistencyError(
            reason=f"Cannot verify the initial periodic model ({verification['reason']}).",
            caller=caller,
        )
    dry_map = compose([model["atom_map"]])
    if not np.array_equal(np.sort(mobile), dry_map["generated_output_atom_indices"]):
        raise ArgumentError(
            "mobile_selection",
            caller=caller,
            message="Select exactly the generated waters and chloride ions.",
        )

    # The verifier reconstructs the System in wet atom order. Only the
    # immediate correspondence is an identity, even for a permuted parent.
    system = model["system"]
    size = system.getNumParticles()
    axis = np.arange(size)
    wet_map = compose(
        [
            dict(
                schema=SCHEMA,
                n_source_atoms=size,
                n_output_atoms=size,
                source_to_output_atom_indices=axis,
                output_to_source_atom_indices=axis,
            )
        ]
    )
    fixed = dry_map["output_to_source_atom_indices"] >= 0
    if any(
        system.isVirtualSite(i)
        or system.getParticleMass(i).value_in_unit(unit.dalton) <= 0
        for i in range(size)
    ):
        raise StructuralInconsistencyError(
            reason="The periodic profile requires massive particles without virtual sites.",
            caller=caller,
        )
    omitted, facts = _partition_constraints(system, fixed, positions, caller)
    if (
        len(omitted) != verification["inheritance"]["n_hydrogen_constraints"]
        or facts["n_mobile_constraints"] != 3 * verification["effective"]["n_waters"]
    ):
        raise StructuralInconsistencyError(
            reason="Unexpected solute or water constraint partition.", caller=caller
        )
    working = _fixed_copy(system, np.flatnonzero(fixed), omit_constraints=omitted)
    facts.update(
        schema="molsysmt.solvent_relaxation@1",
        initial_verification=verification["status"],
        dry_structure_index=verification["structure_index"],
        dry_chemical_state_index=verification["chemical_state_index"],
        dry_topology_sha256=verification["source_topology_sha256"],
        dry_chemistry_sha256=verification["source_chemistry_sha256"],
        wet_chemistry_sha256=verification["chemistry_sha256"],
        dry_system_sha256=verification["source_system_sha256"],
        dry_coordinates_nm_sha256=verification["source_coordinates_nm_sha256"],
        dry_to_wet_map_sha256=verification["atom_map_sha256"],
        wet_to_particle_map_sha256=map_sha256(wet_map),
        initial_system_sha256=verification["system_sha256"],
        working_system_sha256=system_sha256(working),
        initial_coordinates_nm_sha256=verification["coordinates_nm_sha256"],
        box_nm=verification["box_nm"],
    )
    return working, wet_map, dry_map, facts


def check_relaxation(report, final, tolerance, requested, rms, caller):
    """Check the projected solvent without replacing the constrained stopping test."""
    from openmm import unit

    facts = report["solvent_relaxation"]
    error = report["final_constraint_error"]
    box = final.getPeriodicBoxVectors(asNumpy=True).value_in_unit(unit.nanometer)
    if (
        error is None
        or not np.isfinite(error)
        or error > tolerance
        or not np.array_equal(box, facts["box_nm"])
    ):
        raise StructuralInconsistencyError(
            reason="The relaxed solvent violates the box or water constraints.",
            caller=caller,
        )
    facts.update(
        relative_constraint_tolerance=tolerance,
        requested_mobile_tolerance_kj_mol_nm=requested,
        final_mobile_physical_force_rms_kj_mol_nm=rms,
    )


def verify_relaxed_pose(target, report, initial_nm, final_nm, caller):
    """Check the actual native writeback against the verified engine result."""
    facts = report["solvent_relaxation"]
    xyz = puw.get_value(target.structures.get_coordinates(), to_unit="nm")
    box = puw.get_value(target.structures.box, to_unit="nm")
    final_digest = coordinates_nm_sha256(final_nm)
    if coordinates_nm_sha256(xyz) != final_digest or not np.array_equal(
        box, [facts["box_nm"]]
    ):
        raise StructuralInconsistencyError(
            reason="The returned wet pose differs from the minimized positions or box.",
            caller=caller,
        )
    fixed = report["fixed_particle_indices"]
    facts.update(
        final_coordinates_nm_sha256=final_digest,
        max_solute_displacement_nm=float(
            np.linalg.norm(xyz[0, fixed] - initial_nm[fixed], axis=1).max()
        ),
    )
