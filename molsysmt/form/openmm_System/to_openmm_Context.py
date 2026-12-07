from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.System")
@dep_digest("openmm")
def to_openmm_Context(
    item,
    atom_indices="all",
    coordinates=None,
    integrator="Langevin",
    temperature="300 kelvin",
    friction="1.0/picoseconds",
    time_step="2 femtoseconds",
    platform="CUDA",
    skip_digestion=False,
    *,
    platform_properties=None,
):
    """
    Converting from openmm.System to openmm.Context.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    coordinates : object, default=None
        Argument coordinates.
    integrator : object, default='Langevin'
        A supported integrator name or an unbound OpenMM Integrator instance.
        A supplied instance is bound directly to the new Context and keeps its
        configured settings. The convenience settings apply to named integrators.
    temperature : object, default='300 kelvin'
        Argument temperature.
    friction : object, default='1.0/picoseconds'
        Argument friction.
    time_step : object, default='2 femtoseconds'
        Argument time_step.
    platform : str, default='CUDA'
        Exact OpenMM platform name, such as 'Reference', 'CPU', 'CUDA' or
        'OpenCL', or another registered plugin name. An unknown name is
        rejected; a known unregistered platform has an availability diagnostic.
        Device/context initialization failures are retained as engine errors.
        No different platform is selected on failure.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    platform_properties : mapping of str to str or None, default=None
        OpenMM properties for this Context, such as CUDA Precision and
        DeviceIndex. Read the effective values with the returned Context's
        platform. The platform defaults stay in effect for omitted properties.

    Returns
    -------
    openmm.Context
        Resulting object in openmm.Context form.


    .. versionadded:: 1.0.0
    """

    import openmm as mm

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.form.openmm_Context import set_coordinates_to_atom

    if integrator == "Langevin":
        integrator = mm.LangevinIntegrator(
            puw.convert(temperature, to_form="openmm.unit"),
            puw.convert(friction, to_form="openmm.unit"),
            puw.convert(time_step, to_form="openmm.unit"),
        )

    from molsysmt.third_party.openmm.platforms._resolve import resolve_platform

    caller = "molsysmt.form.openmm_System.to_openmm_Context"
    platform = resolve_platform(platform, caller)
    context_arguments = (item, integrator, platform)
    if platform_properties:
        unsupported = set(platform_properties) - set(platform.getPropertyNames())
        if unsupported:
            raise ArgumentError(
                "platform_properties",
                caller=caller,
                value=platform_properties,
                message=(
                    f"OpenMM platform {platform.getName()!r} does not recognize "
                    f"properties {sorted(unsupported)}."
                ),
            )
        context_arguments += (platform_properties,)

    try:
        context = mm.Context(*context_arguments)
    except mm.OpenMMException as error:
        if "already bound to a context" in str(error).lower():
            error.add_note(
                "Supply a separate unbound Integrator for each OpenMM Context."
            )
        if platform_properties:
            error.add_note(
                f"The Context was requested on OpenMM platform {platform.getName()!r} "
                f"with platform properties {sorted(platform_properties)}."
            )
        raise

    if coordinates is not None:
        set_coordinates_to_atom(
            context, indices=atom_indices, value=coordinates, skip_digestion=True
        )

    return context
