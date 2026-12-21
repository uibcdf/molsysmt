from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.mechanical_model import rejected_query
from molsysmt._private.variables import is_all
from molsysmt._recorda import recorded_call


@recorded_call(__name__, "molecular_mechanics", rejection=rejected_query)
@arg_digest(parameter_set_choice=True)
@dep_digest("openmm", when={"engine": "OpenMM"})
def get_potential_energy(
    molecular_system,
    selection="all",
    decomposition=False,
    platform="CPU",
    engine="OpenMM",
    syntax="MolSysMT",
    skip_digestion=False,
    *,
    force_groups=None,
    return_recorda=False,
    particle_parameters=None,
    parameter_set_index=None,
    non_bonded_method=None,
):
    """
    Calculating the potential energy of a molecular system or selected subsystem.


    Automatically constructed models reject stored controls that the selected adapter
    cannot apply. Inspect the supported physical recipe with
    :func:`molsysmt.molecular_mechanics.get_model_recipe`. A supplied parameterized
    engine model remains authoritative; its construction history is not inferred.

    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection for subsystem construction. A live OpenMM Context or
        Simulation requires 'all'. Use a separately parameterized subsystem
        to measure a selected total energy.
    decomposition : bool, default=False
        Return one potential-energy contribution per force.
    platform : str, default='CPU'
        Execution platform name understood by the selected engine. OpenMM
        examples include 'Reference', 'CPU', 'CUDA' and 'OpenCL'; registered
        plugins are also admitted. Names are case-sensitive in this adapter.
        Selects newly constructed contexts; existing Context/Simulation inputs
        retain their actual platform. Unknown names and known unavailable
        platforms have separate native diagnostics. Device failures propagate.
    engine : str, default='OpenMM'
        Computation engine. 'GROMACS' reads the total from the initial geometry
        of a compiled TPR using the CPU platform and the gmx command on PATH.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    force_groups : int, array-like of int, set of int or None, default=None
        Group indices from 0 to 31 on a live OpenMM Context or Simulation.
        One scalar energy sums contributions from the requested groups.
        Repeated indices count once and an empty collection returns zero.
        None requests the total. Requires selection='all' and decomposition=False.
    return_recorda : bool, default=False
        Request the Recorda operation view for this call. Requires Recorda
        and respects the active session's capture policy. On a rejected
        model construction, enabled output capture records the names of
        unsupported controls in the failed operation.
    particle_parameters : dict or None, default=None
        Complete unit-bearing particle table for the native MolSys atom
        order and reference chemical state. The caller identifies the
        table. Use this or parameter_set_index with non_bonded_method.
    parameter_set_index : int or None, default=None
        Zero-based saved set on a native MolSys. Check its binding and
        use its particle table for structures of the bound chemical state.
    non_bonded_method : str or None, default=None
        Explicit calculation method for either particle source. Only
        'no cutoff' is supported. Omit all three options for ordinary
        model construction or an existing engine model.

    Returns
    -------
    quantity or dict or tuple
        Total potential energy, or a dictionary of force labels to scalar energies.
        Quantities follow the active PyUnitWizard energy policy. Unique force
        names are kept. A repeated name includes its zero-based force index as
        ``Name [force i]``. A suffix is repeated if it collides with a literal name.
        With return_recorda=True, return (result, operation_record).

    Raises
    ------
    ArgumentError
        If the group query lacks a live model, the particle source or method
        is invalid, or the explicit calculation has multiple structures.
    ArgumentConflictError
        If a force-group query also requests atom selection or per-force
        decomposition, or an explicit particle source requests a subsystem.
    ExecutionPlatformUnavailableError
        If a recognized execution platform is not registered by the engine.
    ArgumentChoiceError
        If a requested platform name is unknown to the selected engine.
    LibraryNotFoundError
        If the selected execution engine is not installed.
    NotImplementedMethodError
        If a live model is restricted to an atom selection, or if
        per-force evaluation cannot isolate the forces in a supplied OpenMM
        Context or Simulation, or needs more than 32 groups in a constructed model.
    StructuralInconsistencyError
        If the potential is incomplete, chemical-state checks fail or the
        decomposed energies cannot reproduce the finite total.

    Notes
    -----
    A supplied OpenMM Context or Simulation must already have separate force
    groups, including reciprocal-space groups that belong to a different force.
    The System's grouping must reflect the initialized Context. Set force groups
    before constructing the Context to request individual terms. This calculation
    reads the active positions, periodic box and parameters. It leaves the
    caller's force grouping intact. Direct and reciprocal contributions of
    the same force appear under one key. Models constructed for the calculation
    can use a separate evaluation Context when their groups overlap.

    An explicit particle source requires a single structure and selection
    'all'. The table supplies the potential independently of working
    assignments and force-field requests. The coordinates and stored
    parameters remain unchanged. A saved set must still match its source.
    For a detached table, you establish correspondence to the native atoms.

    Private evaluations recompute virtual site positions from the supplied
    parents without applying distance constraints. After changing positions
    directly on a live Context, call context.computeVirtualSites() to update
    the sites before measuring the energy.

    Explicit force-group queries use the initialized Context directly.
    For live inputs, a recorded System digest describes the exposed model.
    Only edits synchronized with the Context affect its measured energy.

    Multiple forces can contribute to a group. Reciprocal-space terms count
    in the group assigned by OpenMM, including a separate reciprocal group
    when configured. The query preserves the model, its active state and
    its force assignments.

    The GROMACS route uses selection='all' and the compiled potential, with
    no model overrides or decomposition. It evaluates one snapshot at time
    zero. For a custom executable, use the GROMACS provider operation.

    See Also
    --------
    molsysmt.molecular_mechanics.get_forces
    molsysmt.third_party.openmm.build_system_from_particle_parameters
    molsysmt.third_party.gromacs.evaluate_tpr

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.build.build_peptide("AceAlaNme")
    >>> bridge = msm.third_party.openmm
    >>> model = bridge.build_parameterized_system(molsys, {}, constraints="hbonds", remove_cm_motion=False)
    >>> table = bridge.get_particle_parameters(molsys, model)
    >>> energy = msm.molecular_mechanics.get_potential_energy(
    ...     molsys, particle_parameters=table, non_bonded_method="no cutoff",
    ...     platform="Reference")
    >>> import numpy as np
    >>> bool(np.isfinite(msm.pyunitwizard.get_value(energy, to_unit="kJ/mol")))
    True

    .. admonition:: Tutorial with more examples

       See :ref:`Tutorial_Get_potential_energy` for the model and selection rules.

    .. versionadded:: 1.0.0
    """

    from molsysmt import get_form
    from molsysmt._private.smonitor import (
        ArgumentConflictError,
        ArgumentError,
        NotImplementedMethodError,
    )

    if engine == "GROMACS":
        from molsysmt.third_party.gromacs.evaluate_tpr import (
            evaluate_initial,
            validate_tpr_request,
        )

        tpr = validate_tpr_request(
            molecular_system,
            platform,
            __name__,
            (
                ("selection", not is_all(selection)),
                ("decomposition", decomposition),
                ("force_groups", force_groups is not None),
                ("particle_parameters", particle_parameters is not None),
                ("parameter_set_index", parameter_set_index is not None),
                ("non_bonded_method", non_bonded_method is not None),
            ),
        )
        energy = evaluate_initial(tpr, include_forces=False)["potential_energy_kj_mol"]
        return puw.standardize(puw.quantity(energy, "kJ/mol"))
    if engine != "OpenMM":
        raise NotImplementedMethodError(method=engine, caller=__name__)

    from molsysmt.third_party.openmm._energy_decomposition import potential_energy
    from molsysmt.third_party.openmm._system_inspection import live_context

    form = get_form(molecular_system)
    context = live_context(molecular_system, form)
    if force_groups is not None:
        if context is None:
            raise ArgumentError(
                "force_groups",
                value=force_groups,
                caller=__name__,
                message="force_groups requires a live OpenMM Context or Simulation.",
            )
        if decomposition:
            raise ArgumentConflictError(
                "force_groups",
                "decomposition",
                caller=__name__,
                reason="Force-group selection returns one energy for the requested groups.",
            )
        if not is_all(selection):
            raise ArgumentConflictError(
                "force_groups",
                "selection",
                caller=__name__,
                reason="Force-group selection reads the complete live atom inventory.",
            )

    from molsysmt._private.particle_evaluation import resolve_request
    from molsysmt.third_party.openmm._particle_evaluation import energy_context

    request = resolve_request(
        molecular_system,
        particle_parameters,
        parameter_set_index,
        non_bonded_method,
        __name__,
    )
    if request is not None:
        if not is_all(selection):
            raise ArgumentConflictError(
                "selection",
                "molecular_system",
                caller=__name__,
                reason="An explicit particle table requires the complete molecular system.",
            )
        context = energy_context(molecular_system, request, platform, __name__)
    elif context is None:
        from molsysmt._private.mechanical_model import construct_context

        context = construct_context(
            molecular_system, selection=selection, syntax=syntax, platform=platform
        )
    elif not is_all(selection):
        raise NotImplementedMethodError(
            method="total energy for a subset of a live OpenMM model",
            caller=__name__,
            message="A live OpenMM Context or Simulation requires selection='all'. "
            "Supply a separately parameterized subsystem for a selected total energy.",
        )

    result = potential_energy(
        context,
        form=form,
        selected=not is_all(selection),
        decomposition=decomposition,
        force_groups=force_groups,
        particle_source=request.facts["source"] if request is not None else None,
    )
    if decomposition:
        return {key: puw.standardize(value) for key, value in result.items()}
    return puw.standardize(result)
