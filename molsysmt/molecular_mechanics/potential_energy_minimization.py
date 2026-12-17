from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.mechanical_model import rejected_controls
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)


@recorded_call(
    "molsysmt.molecular_mechanics.potential_energy_minimization",
    "molecular_mechanics",
    rejection=rejected_controls,
)
@arg_digest()
@dep_digest("openmm", when={"engine": "OpenMM"})
def potential_energy_minimization(
    molecular_system,
    method="L-BFGS",
    platform="CPU",
    engine="OpenMM",
    to_form=None,
    in_place=False,
    verbose=False,
    *,
    force_tolerance=None,
    max_iterations=0,
    return_report=False,
    history_stride=None,
    history_selection=None,
    history_max_samples=None,
    mobile_selection=None,
    recipe=None,
    prepared_model=None,
    model_inputs=None,
    platform_properties=None,
    return_recorda=False,
):
    """
    Minimizing potential energy with the selected engine's local optimizer.

    Performs energy minimization using the chosen backend optimizer. The minimized
    coordinates are applied either in-place to the original molecular system or to
    an independent result for forms supporting the requested copy/conversion.
    Native MolSys examples below make that ownership choice explicit.


    Newly constructed models reject stored controls that the selected adapter
    cannot apply. Inspect the supported physical recipe with
    :func:`molsysmt.molecular_mechanics.get_model_recipe`. A supplied parameterized
    engine model remains authoritative; its construction history is not inferred.

    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    method : str, default='L-BFGS'
        Use OpenMM's L-BFGS or the experimental MolSysMT 'FIRE' optimizer
        with OpenMM forces on a single native MolSys structure.
    platform : str, default='CPU'
        Execution platform name understood by the selected engine. OpenMM
        examples include 'Reference', 'CPU', 'CUDA' and 'OpenCL'; registered
        plugins are also admitted. Selects newly constructed contexts;
        existing Context/Simulation inputs keep their actual platform.
        Unknown names, absent registration and device failures stay distinct.
    engine : str, default='OpenMM'
        Engine performing the minimization. Only 'OpenMM' is implemented.
    to_form : str, default=None
        Form of the returned molecular system when ``in_place=False``. With None the
        input form is preserved. Local mode returns a native MolSys.
    in_place : bool, default=False
        Whether the minimized coordinates are written into ``molecular_system``
        instead of being returned in a new molecular system.
    verbose : bool, default=False
        Whether the potential energy before and after the minimization is printed.
    force_tolerance : quantity or None, default=None
        Positive force threshold with dimensions of energy per length. None
        uses 10 kJ/(mol nm) for both methods.
    max_iterations : int, default=0
        Budget of reported L-BFGS iterations or attempted FIRE steps including
        rejections. Zero means unlimited for L-BFGS and 1000 attempts for FIRE.
        OpenMM counts across constraint-penalty cycles and projects positions
        back onto the constraints after a budget stop.
    return_report : bool, default=False
        Return the result and a convergence report as a dictionary.
    history_stride : int or None, default=None
        Sample scalar optimizer callbacks at this positive stride. Record
        the first callback in each constraint-penalty phase and the final
        callback. At most 256 rows are retained. Requires return_report=True.
        FIRE samples attempts including the first and last. None disables history.
    history_selection : str, array-like or None, default=None
        OpenMM particle indices in requested order, or 'all' for every
        particle. Requires a live OpenMM Context with L-BFGS, in_place=True,
        return_report=True, history_stride and history_max_samples. None
        disables coordinate sampling.
    history_max_samples : int or None, default=None
        Explicit limit from 1 through 256 for history_selection. Retain
        the last rows of the bounded scalar history, in callback order.
    mobile_selection : str, array-like or None, default=None
        Mobile source atoms for a single native MolSys structure. All remaining
        atoms retain their exact coordinates. Masked entries are rejected.
        Use 'all' to move every source atom with a mapped recipe or prepared
        model. None selects ordinary whole-system conversion for L-BFGS
        and all source atoms for FIRE.
    recipe : dict or None, default=None
        Explicit OpenMM parameterization keywords, including forcefield, for
        local mode. Supported controls stored on the input apply unless the
        recipe overrides them. A named recipe supplies fresh parameters.
        The builder warns about unused working charges, force-field atom
        types and particle parameters. Direct overrides of those fields
        and unsupported stored settings raise an error.
        Pass either a recipe or a prepared_model. FIRE can also build a model
        using stored settings and the configured default force field.
    prepared_model : dict or None, default=None
        Supply the output of build_parameterized_system or an equivalent
        OpenMM System with coordinates and an explicit map in its report.
        The mapped builder's construction digests are checked when present.
        Conflicting direct and preparation maps are rejected. L-BFGS also
        accepts the original OBC2/ACE result of import_amber_model with
        explicit mobile_selection. This requires a complete bijection, the
        readable .prmtop and a single nonperiodic MolSys structure. Current
        positions come from the carrier. The report identifies mobile and
        fixed atoms and particles on their respective axes.
        For a periodic AMBER model, pass the original result of
        build_solvated_amber_model and its wet MolSys as molecular_system.
    model_inputs : dict or None, default=None
        Required only for a periodic AMBER initial model. Supply the dry
        MolSys under 'molecular_system' and its original import_amber_model
        result under 'prepared_model'. The original topology file must be
        readable. Select exactly the generated waters and chloride ions,
        use L-BFGS with a positive max_iterations, set return_report=True
        and keep in_place=False.
    platform_properties : dict or None, default=None
        Explicit OpenMM context properties for local mode.
    return_recorda : bool, default=False
        Return the ordinary result and its Recorda operation view.

    Returns
    -------
    molecular system, dict, None or tuple
        When ``in_place=False``, returns a molecular system with the minimized
        coordinates in the form specified by ``to_form`` (or the original form).
        When ``in_place=True``, returns None and updates ``molecular_system`` in
        place. Existing Context/Simulation inputs operate on their engine context.
        With return_report, the dictionary contains 'molecular_system' with the
        ordinary value (including None in place) and 'report' with the settings,
        stopping reason and force measure. An enabled 'optimizer_history'
        includes callback index, local iteration, phase, energies, penalty
        strength, objective-gradient RMS, relative distance error and units
        for L-BFGS. FIRE reports step status, step size, retained energy and
        mobile force RMS. With history_selection, 'history_coordinates' holds
        copied raw callback positions in nm, shape (samples, particles, 3).
        The report's 'coordinate_history' links samples to scalar rows by
        callback, local iteration and penalty phase. Raw optimizer positions
        precede final constraint projection and may differ from the published
        Context. With return_recorda, the second tuple item is the view.


    Raises
    ------
    ExecutionPlatformUnavailableError
        If a recognized execution platform is not registered by the engine.
    ArgumentChoiceError
        If a requested platform name is unknown to the selected engine.
    LibraryNotFoundError
        If the selected execution engine is not installed.
    ArgumentConflictError
        If optimizer history is requested without a report or the periodic
        profile lacks a finite budget, a detached result or its dry inputs.

    StructuralInconsistencyError
        If FIRE stops above tolerance without a requested report, or a local
        model violates the construction evidence, map, coordinate or
        fixed-particle contract.
    NotImplementedError
        Raised if the requested ``engine`` is not supported.
    NotImplementedMethodError
        If detaching an existing engine input is unsupported. This is checked
        before optimization, including when an explicit output form is requested.


    Notes
    -----
    If the input is not already an ``openmm.Context`` or ``openmm.Simulation``,
    the molecular system is converted to an ``openmm.Context`` using the MolSysMT
    default attributes for any missing molecular-mechanics parameters (forcefield,
    integrator, temperature, etc.).

    With Recorda output capture, the minimizer records the model source,
    active force groups, endpoint energies, stopping evidence and coordinate
    destination even when return_report is False. This adds observation
    cost. Native coordinate updates preserve stored mechanical requests.
    A temporary model is not installed on the MolSys. For a supplied
    Context, its current state identifies the calculation and the original
    force-field choice can remain unknown.
    For ordinary construction from complementary forms, control_providers
    lists input positions supplying each stored setting. The coordinate
    update identifies the receiving item when it is part of a collection.

    Experimental FIRE uses velocity Verlet, adaptive steps and velocity mixing
    (Bitzek et al., DOI 10.1103/PhysRevLett.97.170201). Each trial limits
    displacement to 0.005 nm per atom and rejects energy increases.
    Only mobile Cartesian force RMS determines convergence. Request a report
    to receive an unconverged endpoint, including for in-place writeback.
    FIRE always uses the local profile and starts with zero velocities.

    The default OpenMM path uses LocalEnergyMinimizer's L-BFGS algorithm
    with engine default stopping settings when no overrides are supplied.
    Convergence reports for unconstrained models measure the final force RMS.
    Constrained reports use the last reported objective gradient, including
    constraint penalties, and give relative distance errors at that iterate
    and after the final constraint projection. If there was no iteration to
    report, constrained convergence remains unavailable. The reported predicate
    uses the requested force threshold and these distance errors.
    History rows describe the optimizer's unprojected state. Its callback
    index advances across resets of the local L-BFGS counter. The row limit
    discards older regular samples first and reports omitted callbacks.
    The final convergence report describes the published structure and its
    post-projection distance error separately.

    Coordinate samples follow the last retained scalar rows, including the
    final callback if any. The callback index starts at one, the local
    iteration and penalty phase at zero. The coordinate report distinguishes
    skipped callbacks from missing scalar rows due to the sample limit.
    A run without callbacks returns shape (0, selected particles, 3).
    Use the verified source-to-particle map to select prepared atoms. These
    observations have no physical time axis. Never infer the order of events
    between observations.
    In unconstrained local mode the force tolerance applies to the RMS of the mobile
    Cartesian components. The report identifies the active force groups,
    actual model and optimizer stop. Local models exclude virtual sites.
    Only validated mobile positions are written.

    In local mode, 'model_selection' records the model source, control
    origins and unused_stored_parameters. The latter lists current working
    assignments excluded from the calculation. A prepared model supplies
    its own parameters. Ordinary L-BFGS and automatic FIRE still reject
    ambiguous stored assignments. The working data and saved alternatives
    remain on the MolSys.

    For build_parameterized_system inputs, 'parameterization_check' reports
    the construction evidence used by local L-BFGS and FIRE. The prepared
    source permits full verification. Its 'stored_parameters' comparison
    reports edits to unused working values separately. With a precursor such
    as a structure before hydrogen addition, only the export can be checked. The result
    then lists the unchecked source fields and marks verification partial.
    Legacy maps without construction digests remain usable with status
    'unevaluated'. Preserve the original trusted report separately.

    The verified periodic profile retains PME and rigid water constraints.
    It omits fixed solute distances only on a working copy so that projection
    preserves the input solute exactly. The report separates the immediate
    wet 'atom_map' from 'dry_atom_map'. 'solvent_relaxation' links the
    initial and returned coordinates, constraint deviations and System
    identities. The constrained objective uses all Cartesian components
    with a threshold scaled by the square root of the mobile particle
    fraction. The final mobile physical force RMS is a separate diagnostic.
    The returned structure is a derived pose. Keep the original construction
    record for verification.
    Local optimization does not guarantee the nearest or global
    minimum, thermodynamic stability, equilibrium or a stable bound complex.
    Chemistry, spatial assembly and force-field parameters must already be
    appropriate. Extract one structure explicitly for a native MolSys input.

    Existing engine inputs must satisfy the public independent-copy contract
    before an independent optimization starts. OpenMM Context/Simulation copy
    routes are currently unimplemented, so in_place=False raises before any
    optimization or input-state change. An explicit to_form or a composite
    input containing an engine object does not bypass this ownership check.
    Use a prepared native MolSys for an independent workflow, or deliberately
    request in_place=True on an existing engine object. In-place execution
    operates on its actual model/platform and returns None; no rollback is
    promised after an explicitly requested in-place engine failure.

    See Also
    --------
    molsysmt.molecular_mechanics.get_potential_energy
        Comparing energies under the same model before and after optimization.
    molsysmt.third_party.openmm.verify_parameterized_system
        Checking the complete prepared source and the exported OpenMM model.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.convert(msm.systems['alanine dipeptide']['alanine_dipeptide.h5msm'], structure_indices=0)
    >>> minimized = msm.molecular_mechanics.potential_energy_minimization(molsys, platform='Reference')
    >>> minimized is molsys
    False
    >>> trial = msm.molecular_mechanics.potential_energy_minimization(
    ...     molsys, method='FIRE', platform='Reference', return_report=True)
    >>> trial['report']['experimental'], trial['report']['converged']
    (True, True)
    >>> result = msm.molecular_mechanics.potential_energy_minimization(molsys, in_place=True, platform='Reference')
    >>> result is None
    True
    >>> context = msm.convert(molsys, to_form='openmm.Context', platform='Reference')
    >>> sampled = msm.molecular_mechanics.potential_energy_minimization(
    ...     context, in_place=True, max_iterations=2, return_report=True,
    ...     history_stride=1, history_selection=[2, 0], history_max_samples=2)
    >>> rows = sampled['report']['coordinate_history']['rows']
    >>> sampled['history_coordinates'].shape == (len(rows), 2, 3)
    True

    .. admonition:: Tutorial with more examples

       See :ref:`Tutorial_Potential_energy_minimization` for independent and
       in-place native workflows, units and interpretation limits.
       See :ref:`Tutorial_Local_energy_minimization` for fixed surroundings.


    .. versionadded:: 1.0.0
    """

    from molsysmt import convert, copy, get_form, set
    from molsysmt._private.smonitor import ArgumentConflictError

    if history_stride is not None and not return_report:
        raise ArgumentConflictError(
            "history_stride",
            "return_report",
            caller="molsysmt.molecular_mechanics.potential_energy_minimization",
            reason="Set return_report=True to receive optimizer history.",
        )

    samples = None
    if history_selection is not None or history_max_samples is not None:
        if (
            history_selection is None
            or history_max_samples is None
            or history_stride is None
            or not return_report
            or not in_place
            or engine != "OpenMM"
            or method != "L-BFGS"
            or mobile_selection is not None
            or to_form is not None
            or get_form(molecular_system) != "openmm.Context"
        ):
            raise ArgumentConflictError(
                "history_selection",
                "history_max_samples",
                caller=__name__,
                reason="Coordinate samples require both options, history_stride, return_report=True and in_place=True on a live OpenMM L-BFGS Context.",
            )
        from ._openmm_minimization import _CoordinateSamples

        samples = _CoordinateSamples(
            molecular_system, history_selection, history_max_samples
        )

    if engine == "OpenMM":
        if model_inputs is not None and (
            prepared_model is None
            or method != "L-BFGS"
            or mobile_selection is None
            or not max_iterations
            or not return_report
            or in_place
            or recipe is not None
        ):
            raise ArgumentConflictError(
                "prepared_model",
                "model_inputs",
                caller=__name__,
                reason="Periodic AMBER relaxation requires the original wet model, both dry "
                "inputs, explicit mobile_selection, L-BFGS, positive max_iterations, "
                "return_report=True and in_place=False without a recipe.",
            )
        if method == "FIRE" and mobile_selection is None:
            mobile_selection = "all"
        if mobile_selection is not None:
            from ._local_minimization import local_minimize

            if to_form not in (None, "molsysmt.MolSys") or (
                in_place and to_form is not None
            ):
                raise ArgumentConflictError(
                    "to_form",
                    "mobile_selection",
                    caller=__name__,
                    reason="Local minimization writes to a native MolSys.",
                )
            output, report = local_minimize(
                molecular_system,
                mobile_selection,
                recipe=recipe,
                model=prepared_model,
                model_inputs=model_inputs,
                method=method,
                platform=platform,
                properties=platform_properties,
                force_tolerance=force_tolerance,
                max_iterations=max_iterations,
                history_stride=history_stride,
                in_place=in_place,
                return_report=return_report,
            )
            if captures_outputs():
                record_selection(
                    "mobile",
                    atom_indices=report["mobile_atom_indices"],
                    particle_indices=report["mobile_particle_indices"],
                )
                _record_minimization(report)
                _record_update(molecular_system if in_place else output, in_place)
            if verbose:
                print(
                    f"Potential Energy before minimization: {report['initial_energy']}"
                )
                print(f"Potential Energy after minimization: {report['final_energy']}")
            return (
                {"molecular_system": output, "report": report}
                if return_report
                else output
            )
        if (
            recipe is not None
            or prepared_model is not None
            or platform_properties is not None
        ):
            raise ArgumentConflictError(
                "mobile_selection",
                "model options",
                caller=__name__,
                reason="Specify mobile_selection to use a local model or its platform properties.",
            )

        from ._openmm_minimization import minimize, record_context

        form_in = get_form(molecular_system)
        controls = {}
        source_forms = form_in if isinstance(form_in, (list, tuple)) else [form_in]
        engine_input = any(
            form in ("openmm.Context", "openmm.Simulation") for form in source_forms
        )
        # Existing engine objects can be shared by conversion routes. Detach
        # them through the form's copy contract before any optimization.
        detached_input = not in_place and engine_input
        calculation_system = (
            copy(molecular_system) if detached_input else molecular_system
        )

        if form_in == "openmm.Context":
            context = calculation_system

        elif form_in == "openmm.Simulation":
            context = calculation_system.context

        else:
            from molsysmt._private.mechanical_model import context_request

            controls, extra_conversion_arguments = context_request(molecular_system)

            context = convert(
                calculation_system,
                to_form="openmm.Context",
                **extra_conversion_arguments,
                platform=platform,
            )

        capture = captures_outputs()
        groups = context.getIntegrator().getIntegrationForceGroups() if capture else -1
        if capture or verbose:
            initial = context.getState(
                getEnergy=True,
                getPositions=capture,
                getParameters=capture,
                groups=groups,
            )
        if verbose and groups != -1:
            # Verbose output reports total energy. The optimizer can use a subset.
            total_before = context.getState(getEnergy=True)
        report = minimize(
            context,
            force_tolerance,
            max_iterations,
            return_report or capture,
            history_stride,
            samples=samples,
        )
        state_post_min = context.getState(
            getEnergy=verbose or capture,
            getPositions=True,
            groups=groups,
        )
        if capture:
            record_context(context, controls, initial, state_post_min)
            _record_minimization(
                report,
                active_force_groups=groups,
                initial_energy=initial.getPotentialEnergy(),
                final_energy=state_post_min.getPotentialEnergy(),
            )

        if verbose:
            energy_pre_min = (
                initial if groups == -1 else total_before
            ).getPotentialEnergy()
            energy_pre_min = puw.standardize(energy_pre_min)
            print("Potential Energy before minimization: {}".format(energy_pre_min))
            verbose_final = (
                context.getState(getEnergy=True) if groups != -1 else state_post_min
            )
            energy_post_min = verbose_final.getPotentialEnergy()
            energy_post_min = puw.standardize(energy_post_min)
            print("Potential Energy after minimization: {}".format(energy_post_min))

        if in_place:
            if form_in not in ["openmm.Context", "openmm.Simulation"]:
                coordinates = state_post_min.getPositions(asNumpy=True)
                set(molecular_system, coordinates=coordinates)
            output = None
        else:
            if to_form is None:
                output = (
                    calculation_system if detached_input else copy(molecular_system)
                )
            else:
                output = convert(calculation_system, to_form=to_form)
            coordinates = state_post_min.getPositions(asNumpy=True)
            set(output, coordinates=coordinates)
        if capture:
            _record_update(molecular_system if in_place else output, in_place)
        if return_report:
            result = {"molecular_system": output, "report": report}
            if samples is not None:
                result["history_coordinates"] = samples.coordinates
            return result
        return output

    else:
        raise NotImplementedError


def _record_update(target, in_place):
    """Report the actual coordinate destination separately from the engine model."""
    from molsysmt._private.mechanics_parameters import SETTINGS
    from molsysmt.basic import get_form, where_is_attribute
    from molsysmt.native import MolSys
    from molsysmt.native._mechanical_parameter_sets import atom_bound_fields

    target_form = get_form(target)
    target_index = None
    if isinstance(target, (list, tuple)):
        owner, _ = where_is_attribute(target, "coordinates", skip_digestion=True)
        target_index = next(
            (i for i in reversed(range(len(target))) if target[i] is owner), None
        )
        target = owner
    stored = None
    if isinstance(target, MolSys) and target.molecular_mechanics is not None:
        domain = target.molecular_mechanics
        stored = dict(
            settings=sorted(
                name for name in SETTINGS if getattr(domain, name) is not None
            ),
            forcefield=domain.forcefield
            if isinstance(domain.forcefield, str) and len(domain.forcefield) <= 128
            else None,
            atom_bound_fields=atom_bound_fields(domain),
            n_particles=domain.n_particles,
            n_parameter_sets=domain.n_parameter_sets,
        )
    record_execution(
        "coordinate_update",
        in_place=in_place,
        target_form=target_form,
        target_index=target_index,
        stored_mechanics=stored,
    )


def _record_minimization(report, **observations):
    if observations:
        report = {**report, **observations}
    facts = {
        key: report[key]
        for key in (
            "method",
            "experimental",
            "implementation",
            "method_doi",
            "engine",
            "engine_version",
            "platform",
            "settings",
            "max_iterations",
            "effective_max_iterations",
            "iterations",
            "accepted_steps",
            "rejected_steps",
            "velocity_resets",
            "stop_reason",
            "force_measure",
            "converged",
            "active_force_groups",
            "last_reported_constraint_error",
            "final_constraint_error",
        )
        if key in report
    }
    for name, unit, suffix in (
        ("initial_energy", "kJ/mol", "kj_mol"),
        ("final_energy", "kJ/mol", "kj_mol"),
        ("force_rms", "kJ/(mol*nm)", "kj_mol_nm"),
        ("force_tolerance", "kJ/(mol*nm)", "kj_mol_nm"),
        ("engine_force_tolerance", "kJ/(mol*nm)", "kj_mol_nm"),
    ):
        if report.get(name) is not None:
            facts[f"{name}_{suffix}"] = float(puw.get_value(report[name], to_unit=unit))
    if "coordinate_history" in report:
        sample = report["coordinate_history"]
        record_selection(
            "history_selection", particle_indices=sample["particle_indices"]
        )
        facts["coordinate_history"] = {
            key: value
            for key, value in sample.items()
            if key not in ("rows", "particle_indices")
        }
        facts["coordinate_history"]["callbacks"] = [
            r["callback"] for r in sample["rows"]
        ]
    for key in ("parameterization_check", "solvent_relaxation"):
        if key in report:
            record_execution(key, **report[key])
    record_execution("minimization", **facts)
