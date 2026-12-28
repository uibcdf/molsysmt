"""Independent OpenMM restraint control without context reinitialization."""

from hashlib import sha256
from math import isfinite

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

_CALLER = "molsysmt.third_party.openmm.forces.set_restraint_scale"


def _force_digest(force):
    from openmm import XmlSerializer

    return sha256(XmlSerializer.serialize(force).encode()).hexdigest()


def _enable_scale(force, suffix):
    """Scale just the energy expression and preserve local definitions."""
    name = "msm_scale_" + suffix
    expression, sep, definitions = force.getEnergyFunction().partition(";")
    force.setEnergyFunction(f"{name}*({expression}){sep}{definitions}")
    force.addGlobalParameter(name, 1.0)
    return dict(
        scale_parameter=name, default_scale=1.0, force_sha256=_force_digest(force)
    )


def _global_names(force):
    if hasattr(force, "getNumGlobalParameters"):
        for index in range(force.getNumGlobalParameters()):
            yield force.getGlobalParameterName(index)
    if hasattr(force, "getNumCollectiveVariables"):
        for index in range(force.getNumCollectiveVariables()):
            yield from _global_names(force.getCollectiveVariable(index))


def _check_control(context, restraint):
    from openmm import CustomExternalForce, CustomTorsionForce

    report = restraint["report"]
    name = report.get("scale_parameter")
    if not isinstance(name, str) or not name.startswith("msm_scale_"):
        raise ArgumentError(
            "restraint",
            caller=_CALLER,
            message="The builder did not enable a named scale.",
        )
    system = context.getSystem()
    # A Python Force wrapper may differ from the one returned by getForce.
    # Match the owned C++ instance before inspecting any of its parameters.
    pointer = getattr(restraint["force"], "this", None)
    forces = system.getForces()
    owners = [i for i, force in enumerate(forces) if force.this == pointer]
    if len(owners) != 1 or system.getNumParticles() != report.get("n_particles"):
        raise ArgumentError(
            "restraint",
            caller=_CALLER,
            message="The supplied restraint must belong to this Context's System and particle axis.",
        )
    index = owners[0]
    force = forces[index]
    if (
        not isinstance(force, (CustomExternalForce, CustomTorsionForce))
        or force.getNumGlobalParameters() != 1
        or force.getGlobalParameterName(0) != name
        or _force_digest(force) != report.get("force_sha256")
    ):
        raise ArgumentError(
            "restraint",
            caller=_CALLER,
            message="The installed force or its terms differ from the builder report.",
        )
    if any(
        name in _global_names(other) for i, other in enumerate(forces) if i != index
    ):
        raise ArgumentError(
            "restraint",
            caller=_CALLER,
            message="Another force shares this Context parameter.",
        )
    if name not in context.getParameters():
        raise ArgumentError(
            "restraint",
            caller=_CALLER,
            message="The Context does not expose this restraint scale.",
        )
    return index, force, name


@recorded_call(_CALLER, "molecular_mechanics")
@arg_digest()
@dep_digest("openmm")
def set_restraint_scale(
    molecular_system, restraint, scale, *, return_recorda=False, skip_digestion=False
):
    """Setting the dimensionless strength of one live OpenMM restraint.

    Parameters
    ----------
    molecular_system : openmm.Context or openmm.Simulation
        Live target constructed with the restraint installed.
    restraint : dict
        Original force and report returned together by build_position_restraint
        or a scaled wrapped build_dihedral_restraint with return_report=True.
    scale : float or quantity
        Finite nonnegative dimensionless multiplier of the original stiffness.
        Zero disables the penalty. One restores the constructed strength.
    return_recorda : bool, default=False
        Request a Recorda operation view alongside the ordinary result.
    skip_digestion : bool, default=False
        Skip validation only for internally normalized arguments.

    Returns
    -------
    dict
        Force index and group, parameter name, previous and verified current
        scale, and digest of the unchanged force definition.

    Raises
    ------
    ArgumentError
        If the scale is invalid, the force belongs to a different System,
        its definition changed, or another force shares the control.
    RuntimeError
        If the engine fails to apply or read back the change.

    Notes
    -----
    The change is local to the supplied Context. A checkpoint of the same
    model restores its global parameters. The System defaults and individual
    terms stay intact. Use separate names even for different force groups.
    Rebuild the control together with its force when reconstructing a System.

    See Also
    --------
    molsysmt.third_party.openmm.forces.build_position_restraint
    molsysmt.third_party.openmm.forces.build_dihedral_restraint

    Examples
    --------
    >>> import molsysmt as msm
    >>> import openmm as mm
    >>> system = mm.System()
    >>> _ = system.addParticle(12)
    >>> from molsysmt.native import Structures
    >>> atoms = Structures(coordinates=msm.pyunitwizard.quantity([[[0., 0., 0.]]], "nm"))
    >>> forces = msm.third_party.openmm.forces
    >>> pin = forces.build_position_restraint(atoms, 1, "100 kJ/mol/nm**2", "pin", return_report=True)
    >>> _ = system.addForce(pin["force"])
    >>> ctx = mm.Context(system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference"))
    >>> forces.set_restraint_scale(ctx, pin, 0.25)["scale"]
    0.25

    .. admonition:: Tutorial
       :class: dropdown

       See :ref:`Tutorial_OpenMM_Restraint_scales`.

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
        raise ArgumentError(
            "molecular_system",
            caller=_CALLER,
            message="Supply an OpenMM Context or Simulation.",
        )
    index, force, name = _check_control(context, restraint)
    previous = context.getParameter(name)
    if not isfinite(previous) or previous < 0:
        raise ArgumentError(
            "restraint",
            caller=_CALLER,
            message="The live scale must be finite and nonnegative.",
        )
    if previous != scale:
        try:
            context.setParameter(name, scale)
            if context.getParameter(name) != scale:
                raise RuntimeError("Restraint scale readback failed.")
        except Exception as error:
            try:
                context.setParameter(name, previous)
                if context.getParameter(name) != previous:
                    raise RuntimeError(
                        "Previous restraint scale could not be verified."
                    )
            except Exception as rollback:
                error.add_note(
                    f"OpenMM could not restore the previous scale: {rollback}"
                )
            raise
    result = dict(
        schema="molsysmt.openmm_restraint_scale@1",
        method="context_parameter",
        force_index=index,
        force_group=force.getForceGroup(),
        scale_parameter=name,
        previous_scale=previous,
        scale=scale,
        force_sha256=restraint["report"]["force_sha256"],
        openmm_version=version.version,
    )
    credit_executed_software(
        "openmm", version.version, _CALLER, method=result["method"]
    )
    if captures_outputs():
        record_execution("restraint_scale", **result)
    return result
