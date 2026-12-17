"""Prepare, optimize and project a fixed-environment OpenMM model."""

from math import sqrt

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.mechanical_identity import coordinates_nm_sha256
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


def _coordinates_nm(source):
    from molsysmt.native import MolSys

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
    return coordinates


def _resolve_model(source, recipe, model, method):
    from molsysmt._private.mechanical_model import reject_unsupported
    from molsysmt.basic import get, has_attribute
    from molsysmt.third_party.openmm import build_parameterized_system

    automatic = method == "FIRE" and model is None and recipe is None
    if automatic:
        from molsysmt.configure import default_attribute

        stored_forcefield = has_attribute(source, "forcefield")
        recipe = {
            "forcefield": get(source, forcefield=True)
            if stored_forcefield
            else default_attribute["forcefield"]
        }
    if (recipe is None) == (model is None):
        raise ArgumentConflictError(
            "recipe",
            "prepared_model",
            caller=_CALLER,
            reason="Supply exactly one physical model.",
        )
    if model is not None:
        return model, dict(source="prepared_model", control_origins={})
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
        source,
        caller=_CALLER,
        overrides=options,
        supported=_RECIPE_CONTROLS,
        fresh_parameters=not automatic,
    )
    try:
        model = build_parameterized_system(source, **options)
    except (TypeError, ValueError) as error:
        raise StructuralInconsistencyError(
            reason=f"Local model parameterization failed: {error}",
            caller=_CALLER,
        ) from error
    origins = dict.fromkeys(_RECIPE_CONTROLS, "builder_default")
    origins.update(constraints="local_default", rigid_water="local_default")
    origins.update(dict.fromkeys(recorded, "stored"))
    origins.update(dict.fromkeys(recipe.keys() & origins.keys(), "recipe"))
    if automatic:
        origins["forcefield"] = "stored" if stored_forcefield else "molsysmt_default"
    return model, dict(
        source="on_demand" if automatic else "recipe",
        control_origins=origins,
        unused_stored_parameters=list(model["report"]["unused_stored_parameters"]),
    )


def _optimize(
    prepared, method, platform, properties, requested, max_iterations, history_stride
):
    from openmm import Context, VerletIntegrator, unit

    from molsysmt.third_party.openmm.platforms._resolve import resolve_platform

    context = Context(
        prepared.working,
        VerletIntegrator(0.001),
        resolve_platform(platform, _CALLER),
        properties or {},
    )
    positions = prepared.positions_nm
    mobile_particles = prepared.mobile_particles
    context.setPositions(positions * unit.nanometer)
    initial = context.getState(getEnergy=True, getPositions=True)
    if method == "FIRE":
        from ._fire_minimization import minimize_fire

        scaled = requested
        report = minimize_fire(
            context, mobile_particles, requested, max_iterations, history_stride
        )
    else:
        from ._openmm_minimization import run_lbfgs

        scaled = requested * sqrt(len(mobile_particles) / len(positions))
        report = run_lbfgs(context, scaled, max_iterations, True, history_stride)
    report.update(
        prepared.report_fields,
        engine_force_tolerance=puw.quantity(scaled, "kJ/(mol*nm)"),
    )
    after = _check_endpoint(prepared, context, initial, report, requested)
    return after, report


def _check_endpoint(prepared, context, initial, report, requested):
    """Validate the actual engine endpoint before writing any native coordinates."""
    from openmm import unit

    groups = context.getIntegrator().getIntegrationForceGroups()
    final = context.getState(
        getEnergy=True, getForces=True, getPositions=True, groups=groups
    )
    fixed = prepared.fixed_particles
    before = initial.getPositions(asNumpy=True).value_in_unit(unit.nanometer)
    after = final.getPositions(asNumpy=True).value_in_unit(unit.nanometer)
    forces = final.getForces(asNumpy=True).value_in_unit(
        unit.kilojoule_per_mole / unit.nanometer
    )
    mobile_forces = forces[prepared.mobile_particles]
    rms = float(np.linalg.norm(mobile_forces.ravel()) / np.sqrt(mobile_forces.size))
    energies = [
        float(state.getPotentialEnergy().value_in_unit(unit.kilojoule_per_mole))
        for state in (initial, final)
    ]
    if (
        not np.array_equal(before[fixed], prepared.positions_nm[fixed])
        or not np.array_equal(after[fixed], before[fixed])
        or not np.isfinite(after).all()
        or not np.isfinite([rms, *energies]).all()
    ):
        raise StructuralInconsistencyError(
            reason="Local minimization changed fixed coordinates or returned nonfinite results.",
            caller=_CALLER,
        )
    report.update(
        initial_energy=puw.quantity(energies[0], "kJ/mol"),
        final_energy=puw.quantity(energies[1], "kJ/mol"),
        schema="molsysmt.local_energy_minimization@1",
        active_force_groups=groups,
    )
    if "solvent_relaxation" in report:
        from molsysmt.third_party.openmm._solvated_minimization import check_relaxation

        tolerance = context.getIntegrator().getConstraintTolerance()
        check_relaxation(report, final, tolerance, requested, rms, _CALLER)
    else:
        report.update(
            force_measure="final_mobile_physical_force_rms",
            force_rms=puw.quantity(rms, "kJ/(mol*nm)"),
            force_tolerance=puw.quantity(requested, "kJ/(mol*nm)"),
            converged=rms <= requested,
        )
    return after


def local_minimize(
    source,
    selection,
    *,
    recipe,
    model,
    model_inputs,
    method,
    platform,
    properties,
    force_tolerance,
    max_iterations,
    history_stride,
    in_place,
    return_report,
):
    """Prepare once, optimize in particle order and project onto the native source."""
    from molsysmt._recorda import captures_outputs, record_execution
    from molsysmt.third_party.openmm._local_model import prepare_local_model

    from ._openmm_minimization import force_tolerance_value, record_model_selection

    coordinates = _coordinates_nm(source)
    mobile = _mobile_atoms(source, selection)
    model, choice = _resolve_model(source, recipe, model, method)
    prepared = prepare_local_model(
        source,
        model,
        mobile,
        coordinates,
        method=method,
        inputs=model_inputs,
        caller=_CALLER,
    )
    if choice["source"] == "prepared_model":
        from molsysmt._private.mechanical_model import disclose_unused_parameters

        choice["unused_stored_parameters"] = disclose_unused_parameters(
            source, caller=_CALLER
        )
    requested = force_tolerance_value(force_tolerance)
    after, report = _optimize(
        prepared,
        method,
        platform,
        properties,
        requested,
        max_iterations,
        history_stride,
    )
    report["model_selection"] = choice
    if method == "FIRE" and not report["converged"] and not return_report:
        raise StructuralInconsistencyError(
            caller=_CALLER,
            reason=f"FIRE stopped at {report['stop_reason']} above tolerance. "
            "Use return_report=True to inspect a partial result.",
        )
    target = source if in_place else source.copy()
    target.structures.set_coordinates(
        indices=mobile,
        structure_indices=[0],
        value=puw.quantity(after[None, prepared.mobile_particles, :], "nm"),
    )
    relaxation = report.get("solvent_relaxation")
    if relaxation is not None:
        from molsysmt.third_party.openmm._solvated_minimization import (
            verify_relaxed_pose,
        )

        verify_relaxed_pose(target, report, prepared.positions_nm, after, _CALLER)
    if captures_outputs():
        from molsysmt.third_party.openmm._system_identity import system_sha256

        verified = report.get("parameterization_check", {}).get("status") == "verified"
        # Legacy prepared models can contain unsupported construction claims.
        trusted = choice["source"] != "prepared_model" or verified
        record_model_selection(
            **choice,
            system=prepared.working,
            settings=report["parameterization"] if trusted else {},
            working_system_sha256=relaxation["working_system_sha256"]
            if relaxation is not None
            else system_sha256(prepared.working),
        )
        record_execution(
            "local_model",
            **prepared.recorda_fields,
            initial_positions_nm_sha256=coordinates_nm_sha256(prepared.positions_nm),
            final_positions_nm_sha256=relaxation["final_coordinates_nm_sha256"]
            if relaxation is not None
            else coordinates_nm_sha256(after),
        )
    return (None if in_place else target), report
