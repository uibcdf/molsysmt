"""Prepare, optimize and project a fixed-environment OpenMM model."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    ArgumentConflictError,
    ArgumentError,
    StructuralInconsistencyError,
)

_CALLER = "molsysmt.molecular_mechanics.potential_energy_minimization"


def _mobile_atoms(source, selection):
    from molsysmt.basic import select

    size = source.topology.n_atoms
    if isinstance(selection, str):
        atoms = select(source, selection=selection)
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
        raw_map = metadata.get("source_atom_map")
        if raw_map is None:
            raw_map = metadata["atom_map"]
        atom_map = compose_atom_maps([raw_map])
        positions = np.asarray(puw.get_value(model["coordinates"], to_unit="nm"))
    except (KeyError, AttributeError, TypeError, ValueError) as error:
        raise ArgumentError("prepared_model", caller=_CALLER, cause=error) from error

    particles = system.getNumParticles()
    if positions.shape == (1, particles, 3):
        positions = positions[0]
    forward = atom_map["source_to_output_atom_indices"]
    topology = source.topology.atoms
    declared_ids = atom_map.get("source_atom_ids")
    declared_names = atom_map.get("source_atom_names")
    if (
        atom_map["n_source_atoms"] != len(topology)
        or atom_map["n_output_atoms"] != particles
        or declared_ids is None
        or not np.array_equal(declared_ids, topology["atom_id"].to_numpy())
        or (
            declared_names is not None
            and not np.array_equal(declared_names, topology["atom_name"].to_numpy())
        )
        or positions.shape != (particles, 3)
        or not np.isfinite(positions).all()
        or np.any(forward[mobile] < 0)
        or np.any(atom_map["source_atom_status"] == "merged")
    ):
        raise StructuralInconsistencyError(
            reason="The prepared particle model does not match the source atom axis.",
            caller=_CALLER,
        )
    retained = forward >= 0
    # Accept equivalent unit encodings within floating point roundoff and send
    # the source values themselves to the context.
    epsilon = 8 * np.finfo(float).eps
    if not np.allclose(
        positions[forward[retained]], coordinates[retained], atol=epsilon, rtol=epsilon
    ):
        raise StructuralInconsistencyError(
            reason="The prepared particle positions do not match the source structure.",
            caller=_CALLER,
        )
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
):
    from openmm import Context, VerletIntegrator, unit

    from molsysmt._private.mechanical_model import inspect_system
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
        options = {
            "group_templates": {},
            "constraints": None,
            "rigid_water": False,
            **recipe,
        }
        if {"skip_digestion", "structure_indices", "atom_maps"} & options.keys():
            raise ArgumentError(
                "recipe",
                caller=_CALLER,
                message="The recipe must describe this source axis.",
            )
        try:
            model = build_parameterized_system(source, **options)
        except (TypeError, ValueError) as error:
            raise StructuralInconsistencyError(
                reason=f"Local model parameterization failed: {error}",
                caller=_CALLER,
            ) from error
    system, atom_map, positions = _mapped_positions(source, model, mobile, coordinates)
    forward = atom_map["source_to_output_atom_indices"]
    mobile_particles = forward[mobile]
    if any(
        system.getParticleMass(int(index)).value_in_unit(unit.dalton) <= 0
        for index in mobile_particles
    ):
        raise ArgumentError(
            "mobile_selection",
            caller=_CALLER,
            message="Each mobile particle needs positive mass.",
        )
    fixed = np.setdiff1d(np.arange(len(positions)), mobile_particles)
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
        force_measure="final_mobile_physical_force_rms",
        force_rms=puw.quantity(rms, "kJ/(mol*nm)"),
        force_tolerance=puw.quantity(requested, "kJ/(mol*nm)"),
        engine_force_tolerance=scaled,
        converged=rms <= requested,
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
    return mobile, puw.quantity(after[None, mobile_particles, :], "nm"), report
