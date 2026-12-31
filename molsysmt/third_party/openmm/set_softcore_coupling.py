"""Set and verify two live OpenMM parameters without changing the integrator."""

from math import isfinite

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import record_execution, recorded_call

from ._softcore import CHARGE, SETTER, STERIC
from ._system_identity import system_sha256


@recorded_call(SETTER, "molecular_mechanics")
@arg_digest()
@dep_digest("openmm")
def set_softcore_coupling(
    molecular_system,
    coupling,
    *,
    sterics,
    electrostatics,
    return_recorda=False,
    skip_digestion=False,
):
    """Updating the live cross-selection strengths on a verified OpenMM context.

    Parameters
    ----------
    molecular_system : openmm.Context or openmm.Simulation
        Live context based on the unmodified coupled System.
    coupling : dict
        Complete result of build_softcore_system.
    sterics : float or quantity
        Finite dimensionless Lennard-Jones fraction from zero to one.
    electrostatics : float or quantity
        Finite dimensionless direct Coulomb fraction from zero to one.
    return_recorda : bool, default=False
        Return the report and its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    dict
        Previous and verified effective parameters, platform and System identity.

    Notes
    -----
    The two updates use OpenMM context parameters. Save a State including
    parameters to restore them together. Validate the coupled System before
    creating the Context and do not change its forces behind the Context.
    The function never integrates or minimizes the system.

    See Also
    --------
    molsysmt.third_party.openmm.build_softcore_system
        Constructing the independent coupled System.

    Examples
    --------
    >>> import molsysmt as msm
    >>> import openmm as mm
    >>> api = msm.third_party.openmm
    >>> m = msm.build.build_peptide("AceAlaNme", engine="MolSysMT")
    >>> model = api.build_parameterized_system(m, {})
    >>> result = api.build_softcore_system(m, model, [0], [10])
    >>> ctx = mm.Context(result["system"], mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference"))
    >>> api.set_softcore_coupling(ctx, result, sterics=0.5, electrostatics=0.0)["sterics"]
    0.5

    .. admonition:: Tutorial

       See :ref:`Tutorial_OpenMM_Softcore` for state recovery.

    .. versionadded:: 1.0.0
    """
    from openmm import Context, version
    from openmm.app import Simulation

    from molsysmt._private.scientific_attribution import credit_executed_software

    context = (
        molecular_system.context
        if isinstance(molecular_system, Simulation)
        else molecular_system
    )
    if not isinstance(context, Context):
        raise ArgumentError("molecular_system", caller=SETTER)
    report = coupling["report"]
    active = context.getSystem()
    digest = system_sha256(active)
    if (
        active.this != getattr(coupling.get("system"), "this", None)
        or report.get("system_sha256") != digest
        or not {STERIC, CHARGE} <= set(context.getParameters())
    ):
        raise ArgumentError(
            "coupling",
            caller=SETTER,
            message="The live System and supplied coupling must match.",
        )
    before = {key: context.getParameter(key) for key in (STERIC, CHARGE)}
    after = {STERIC: sterics, CHARGE: electrostatics}
    if not all(
        isfinite(x) and 0 <= x <= 1 for x in (*before.values(), *after.values())
    ):
        raise ArgumentError(
            "coupling",
            caller=SETTER,
            message="Both pairs of strengths must be finite fractions.",
        )
    try:
        for k, v in after.items():
            if v != before[k]:
                context.setParameter(k, v)
        if any(context.getParameter(k) != v for k, v in after.items()):
            raise RuntimeError("The coupling update did not survive readback.")
    except Exception as error:
        for k, v in before.items():
            try:
                if context.getParameter(k) != v:
                    context.setParameter(k, v)
                if context.getParameter(k) != v:
                    raise RuntimeError("Previous strength failed verification.")
            except Exception as rollback:
                error.add_note(f"OpenMM failed to restore {k} ({rollback}).")
        raise
    result = dict(
        method="context_parameters",
        previous_sterics=before[STERIC],
        previous_electrostatics=before[CHARGE],
        sterics=sterics,
        electrostatics=electrostatics,
        platform=context.getPlatform().getName(),
        system_sha256=digest,
        openmm_version=version.version,
    )
    credit_executed_software("openmm", version.version, SETTER, method=result["method"])
    record_execution("softcore_coupling", **result)
    return result
