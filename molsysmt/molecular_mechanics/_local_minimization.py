"""Prepare, optimize and project a fixed-environment OpenMM model."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    ArgumentConflictError,
    ArgumentError,
    StructuralInconsistencyError,
)

_CALLER = "molsysmt.molecular_mechanics.potential_energy_minimization"
_RECIPE_CONTROLS = (
    "forcefield",
    "water_model",
    "implicit_solvent",
    "non_bonded_method",
    "constraints",
    "cutoff_distance",
    "rigid_water",
)


def _mobile_atoms(source, selection):
    from molsysmt.basic import select

    size = source.topology.n_atoms
    if isinstance(selection, str):
        atoms = np.asarray(select(source, selection=selection), dtype=np.int64)
    elif selection.dtype.kind == "b":
        if len(selection) != size:
            raise ArgumentError("mobile_selection", caller=_CALLER)
        atoms = np.flatnonzero(selection)
    else:
        atoms = selection
    if not len(atoms) or np.any(atoms >= size) or len(np.unique(atoms)) != len(atoms):
        raise ArgumentError("mobile_selection", caller=_CALLER)
    return atoms


def _mapped_positions(source, model, mobile, coordinates):
    from openmm import System

    from molsysmt.element.atom import compose_atom_maps

    try:
        system = model["system"]
        metadata = model["report"]
        if not isinstance(system, System):
            raise TypeError("The prepared model requires an OpenMM System.")
        maps = [
            compose_atom_maps([metadata[name]])
            for name in ("atom_map", "source_atom_map")
            if metadata.get(name) is not None
        ]
        if not maps:
            raise KeyError("atom_map")
        positions = np.asarray(puw.get_value(model["coordinates"], to_unit="nm"))
    except (KeyError, AttributeError, TypeError, ValueError) as error:
        raise ArgumentError("prepared_model", caller=_CALLER, cause=error) from error

    particles = system.getNumParticles()
    if positions.shape == (1, particles, 3):
        positions = positions[0]
    topology = source.topology.atoms
    ids = topology["atom_id"].to_numpy()
    names = topology["atom_name"].to_numpy()
    candidates = [
        atom_map
        for atom_map in maps
        if atom_map["n_source_atoms"] == len(topology)
        and atom_map["n_output_atoms"] == particles
        and np.array_equal(atom_map.get("source_atom_ids"), ids)
        and (
            "source_atom_names" not in atom_map
            or np.array_equal(atom_map["source_atom_names"], names)
        )
        and not np.any(atom_map["source_atom_status"] == "merged")
    ]
    if (
        not candidates
        or positions.shape != (particles, 3)
        or not np.isfinite(positions).all()
    ):
        raise StructuralInconsistencyError(
            reason="The prepared particle model does not match the source atom axis.",
            caller=_CALLER,
        )

    # Accept equivalent unit encodings within floating point roundoff and send
    # the source values themselves to the context.
    epsilon = 8 * np.finfo(float).eps
    forward_key = "source_to_output_atom_indices"
    matches = []
    for candidate in candidates:
        forward = candidate[forward_key]
        retained = forward >= 0
        if retained.any() and np.allclose(
            positions[forward[retained]],
            coordinates[retained],
            atol=epsilon,
            rtol=epsilon,
        ):
            matches.append(candidate)
    if not matches:
        raise StructuralInconsistencyError(
            reason="The prepared particle positions do not match the source structure.",
            caller=_CALLER,
        )
    atom_map = matches[0]
    forward = atom_map[forward_key]
    if any(not np.array_equal(forward, match[forward_key]) for match in matches[1:]):
        raise StructuralInconsistencyError(
            reason="The prepared model has conflicting maps for the source structure.",
            caller=_CALLER,
        )
    if np.any(forward[mobile] < 0):
        raise StructuralInconsistencyError(
            reason="The prepared model does not represent every mobile atom.",
            caller=_CALLER,
        )
    retained = forward >= 0
    if not retained.all():
        if (
            source.chemical_states is None
            or source.chemical_states.n_chemical_states != 1
        ):
            raise StructuralInconsistencyError(
                reason="An omitted atom requires a single source chemical state to verify bonds.",
                caller=_CALLER,
            )
        bonds = source.chemical_states.get_bonds()[
            ["atom1_index", "atom2_index"]
        ].to_numpy(dtype=int)
        endpoints = retained[bonds]
        if np.any(endpoints[:, 0] != endpoints[:, 1]):
            raise StructuralInconsistencyError(
                reason="The prepared particle model cuts a source covalent bond.",
                caller=_CALLER,
            )
    positions = np.array(positions, dtype=float, copy=True)
    positions[forward[retained]] = coordinates[retained]
    return system, atom_map, positions


def verify_relaxed_pose(target, report):
    """Check the actual native writeback against the verified engine result."""
    from ._amber_solvation import _coordinates_sha256

    facts = report["solvent_relaxation"]
    xyz = puw.get_value(target.structures.get_coordinates(), to_unit="nm")
    box = puw.get_value(target.structures.box, to_unit="nm")
    if _coordinates_sha256(xyz) != facts[
        "final_coordinates_nm_sha256"
    ] or not np.array_equal(box, [facts["box_nm"]]):
        raise StructuralInconsistencyError(
            reason="The returned wet pose differs from the minimized positions or box.",
            caller=_CALLER,
        )


def local_minimize(
    source,
    selection,
    recipe,
    model,
    platform,
    properties,
    force_tolerance,
    max_iterations,
    history_stride,
    method="L-BFGS",
    model_inputs=None,
):
    from openmm import Context, VerletIntegrator, unit

    from molsysmt._private.mechanical_model import inspect_system, reject_unsupported
    from molsysmt.basic import get, has_attribute
    from molsysmt.native import MolSys
    from molsysmt.third_party.openmm import (
        build_parameterized_system,
        build_system_with_fixed_particles,
    )
    from molsysmt.third_party.openmm.platforms._resolve import resolve_platform

    from ._openmm_minimization import minimize

    if (
        not isinstance(source, MolSys)
        or source.topology is None
        or source.structures is None
    ):
        raise ArgumentError(
            "molecular_system", caller=_CALLER, message="Supply a native MolSys."
        )
    if source.structures.n_structures != 1:
        raise ArgumentError(
            "molecular_system", caller=_CALLER, message="Supply exactly one structure."
        )
    xyz = source.structures.get_coordinates()
    if xyz is None:
        raise StructuralInconsistencyError(
            reason="The source has no coordinates.", caller=_CALLER
        )
    coordinates = puw.get_value(xyz, to_unit="nm")[0]
    if not np.isfinite(coordinates).all():
        raise StructuralInconsistencyError(
            reason="The source coordinates must be finite.", caller=_CALLER
        )
    mobile = _mobile_atoms(source, selection)
    if method == "FIRE" and recipe is None and model is None:
        from molsysmt.configure import default_attribute

        recipe = {
            "forcefield": get(source, forcefield=True)
            if has_attribute(source, "forcefield")
            else default_attribute["forcefield"]
        }
    if (recipe is None) == (model is None):
        raise ArgumentConflictError(
            "recipe",
            "prepared_model",
            caller=_CALLER,
            reason="Supply exactly one physical model.",
        )
    if recipe is not None:
        if "forcefield" not in recipe:
            raise ArgumentError(
                "recipe", caller=_CALLER, message="Specify the force field explicitly."
            )
        if {
            "skip_digestion",
            "structure_indices",
            "atom_maps",
            "return_recorda",
        } & recipe.keys():
            raise ArgumentError(
                "recipe",
                caller=_CALLER,
                message="The recipe must describe this source axis.",
            )
        recorded = {
            name: get(source, **{name: True})
            for name in _RECIPE_CONTROLS
            if name not in recipe and has_attribute(source, name)
        }
        options = {
            "group_templates": {},
            "constraints": None,
            "rigid_water": False,
            **recorded,
            **recipe,
        }
        reject_unsupported(
            source, caller=_CALLER, overrides=options, supported=_RECIPE_CONTROLS
        )
        try:
            model = build_parameterized_system(source, **options)
        except (TypeError, ValueError) as error:
            raise StructuralInconsistencyError(
                reason=f"Local model parameterization failed: {error}",
                caller=_CALLER,
            ) from error
    from ._amber_parameter_inheritance import POLAR_PROFILE, PROFILE

    metadata = model.get("report")
    imported = (
        isinstance(metadata, dict)
        and metadata.get("schema") in (PROFILE, POLAR_PROFILE)
    ) or ("source_filename" in model and "atom_map" in model)
    if model_inputs is not None:
        from molsysmt.third_party.openmm._solvated_minimization import (
            prepare_solvent_relaxation,
        )

        positions = coordinates
        working, atom_map, dry_map, relaxation = prepare_solvent_relaxation(
            source, model, model_inputs, mobile, positions, _CALLER
        )
        system = model["system"]
    elif imported:
        from ._amber_parameter_identity import verified_amber_frame

        if method != "L-BFGS":
            raise ArgumentConflictError(
                "method",
                "prepared_model",
                caller=_CALLER,
                reason="The imported AMBER profile supports L-BFGS.",
            )
        model, positions = verified_amber_frame(
            source, model, 0, caller=_CALLER, complete=True
        )
        system, atom_map = model["system"], model["atom_map"]
    else:
        system, atom_map, positions = _mapped_positions(
            source, model, mobile, coordinates
        )
    forward = atom_map["source_to_output_atom_indices"]
    mobile_particles = forward[mobile]
    fixed = np.setdiff1d(np.arange(len(positions)), mobile_particles)
    if model_inputs is None:
        if any(
            system.getParticleMass(int(index)).value_in_unit(unit.dalton) <= 0
            for index in mobile_particles
        ):
            raise ArgumentError(
                "mobile_selection",
                caller=_CALLER,
                message="Each mobile particle needs positive mass.",
            )
        working = build_system_with_fixed_particles(system, fixed)
    context = Context(
        working,
        VerletIntegrator(0.001),
        resolve_platform(platform, _CALLER),
        properties or {},
    )
    context.setPositions(positions * unit.nanometer)
    initial = context.getState(getEnergy=True, getPositions=True)
    requested = (
        10.0
        if force_tolerance is None
        else float(puw.get_value(force_tolerance, to_unit="kJ/(mol*nm)"))
    )
    if method == "FIRE":
        from ._fire_minimization import minimize_fire

        scaled = puw.quantity(requested, "kJ/(mol*nm)")
        report = minimize_fire(
            context, mobile_particles, requested, max_iterations, history_stride
        )
    else:
        scaled = puw.quantity(
            requested * np.sqrt(len(mobile_particles) / len(positions)), "kJ/(mol*nm)"
        )
        report = minimize(context, scaled, max_iterations, True, history_stride)
    groups = context.getIntegrator().getIntegrationForceGroups()
    final = context.getState(
        getEnergy=True, getForces=True, getPositions=True, groups=groups
    )
    before = initial.getPositions(asNumpy=True).value_in_unit(unit.nanometer)
    after = final.getPositions(asNumpy=True).value_in_unit(unit.nanometer)
    forces = final.getForces(asNumpy=True).value_in_unit(
        unit.kilojoule_per_mole / unit.nanometer
    )
    rms = float(
        np.linalg.norm(forces[mobile_particles].ravel())
        / np.sqrt(3 * len(mobile_particles))
    )
    energies = [
        float(state.getPotentialEnergy().value_in_unit(unit.kilojoule_per_mole))
        for state in (initial, final)
    ]
    if (
        not np.array_equal(before[fixed], positions[fixed])
        or not np.array_equal(after[fixed], before[fixed])
        or not np.isfinite(after).all()
        or not np.isfinite([rms, *energies]).all()
    ):
        raise StructuralInconsistencyError(
            reason="Local minimization changed fixed coordinates or returned nonfinite results.",
            caller=_CALLER,
        )
    report.update(
        schema="molsysmt.local_energy_minimization@1",
        engine_force_tolerance=scaled,
        initial_energy=puw.quantity(energies[0], "kJ/mol"),
        final_energy=puw.quantity(energies[1], "kJ/mol"),
        mobile_atom_indices=mobile,
        mobile_particle_indices=mobile_particles,
        fixed_particle_indices=fixed,
        omitted_atom_indices=np.flatnonzero(forward < 0),
        atom_map=atom_map,
        parameterization={
            key: value
            for key, value in model["report"].items()
            if key not in ("atom_map", "source_atom_map")
        },
        physical_model=inspect_system(system),
        active_force_groups=groups,
    )
    if model_inputs is not None:
        from copy import deepcopy

        from ._amber_solvation import _coordinates_sha256

        tolerance = context.getIntegrator().getConstraintTolerance()
        error = report["final_constraint_error"]
        if (
            error is None
            or not np.isfinite(error)
            or error > tolerance
            or not np.array_equal(
                final.getPeriodicBoxVectors(asNumpy=True).value_in_unit(unit.nanometer),
                relaxation["box_nm"],
            )
        ):
            raise StructuralInconsistencyError(
                reason="The relaxed solvent violates the box or water constraints.",
                caller=_CALLER,
            )
        relaxation.update(
            final_coordinates_nm_sha256=_coordinates_sha256(after),
            max_solute_displacement_nm=float(
                np.linalg.norm(after[fixed] - positions[fixed], axis=1).max()
            ),
            relative_constraint_tolerance=tolerance,
            requested_mobile_tolerance_kj_mol_nm=requested,
            final_mobile_physical_force_rms_kj_mol_nm=rms,
        )
        report.update(
            parameterization=deepcopy(report["parameterization"]),
            solvent_relaxation=relaxation,
            dry_atom_map=dry_map,
            fixed_atom_indices=fixed.copy(),
            structure_index=0,
            chemical_state_index=0,
        )
    else:
        report.update(
            force_measure="final_mobile_physical_force_rms",
            force_rms=puw.quantity(rms, "kJ/(mol*nm)"),
            force_tolerance=puw.quantity(requested, "kJ/(mol*nm)"),
            converged=rms <= requested,
        )
    if imported:
        report["fixed_atom_indices"] = np.setdiff1d(np.arange(len(forward)), mobile)
        report["structure_index"] = 0
        report["chemical_state_index"] = model["report"]["chemical_state_index"]
    from molsysmt._recorda import captures_outputs, record_execution

    if captures_outputs():
        from hashlib import sha256

        from ._amber_parameter_identity import map_sha256, system_sha256

        record_execution(
            "local_model",
            system_sha256=system_sha256(system),
            atom_map_sha256=map_sha256(atom_map),
            initial_positions_nm_sha256=sha256(
                positions.astype("<f8").tobytes()
            ).hexdigest(),
            final_positions_nm_sha256=sha256(after.astype("<f8").tobytes()).hexdigest(),
            n_mobile=len(mobile),
            n_fixed=len(fixed),
            n_omitted=int(np.sum(forward < 0)),
            **(
                {
                    "topology_sha256": metadata["topology_sha256"],
                    "carrier_sha256": metadata["carrier_sha256"],
                    "structure_index": 0,
                    "chemical_state_index": metadata["chemical_state_index"],
                }
                if imported
                else {}
            ),
        )
    return mobile, puw.quantity(after[None, mobile_particles, :], "nm"), report
