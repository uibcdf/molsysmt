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
    item : openmm.System
        Complete parameterized particle and force model.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        All particles in their original order. Force terms and constraints
        refer to these positions in the particle inventory.
    coordinates : quantity or None, default=None
        One structure of shape (1, n_particles, 3) with length units.
        When omitted, assign positions before evaluating the Context.
    integrator : object, default='Langevin'
        A supported integrator name or an unbound OpenMM Integrator instance.
        A supplied instance is bound directly to the new Context and keeps its
        configured settings. The convenience settings apply to named integrators.
    temperature : object, default='300 kelvin'
        Bath temperature for the named Langevin integrator.
    friction : object, default='1.0/picoseconds'
        Friction coefficient for the named Langevin integrator.
    time_step : object, default='2 femtoseconds'
        Integration step for the named Langevin integrator.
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
        Live context for the complete input System on the requested platform.

    Raises
    ------
    NotImplementedMethodError
        If a selection changes particle membership or order, or more than
        one structure is supplied.
    ArgumentError
        If coordinates do not cover the complete particle axis.


    .. versionadded:: 1.0.0
    """

    import numpy as np
    import openmm as mm

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.smonitor import ArgumentError, NotImplementedMethodError
    from molsysmt._private.variables import is_all
    from molsysmt.form.openmm_Context import set_coordinates_to_atom

    caller = "molsysmt.form.openmm_System.to_openmm_Context"
    # A new Context has no prior pose for a partial coordinate update.
    # Check the full axis before binding a caller-owned integrator.
    n_particles = item.getNumParticles()
    if not n_particles:
        raise ArgumentError(
            "item",
            caller=caller,
            message="An OpenMM Context requires at least one particle.",
        )
    if not is_all(atom_indices) and (
        len(atom_indices) != n_particles
        or any(position != index for position, index in enumerate(atom_indices))
    ):
        raise NotImplementedMethodError(
            method="subsetting or reordering particles of a parameterized System",
            caller=caller,
        )
    if coordinates is not None:
        shape = np.shape(puw.get_value(coordinates))
        if len(shape) == 3 and shape[0] != 1:
            raise NotImplementedMethodError(
                method="assigning multiple or absent structures to an openmm.Context",
                caller=caller,
            )
        if shape != (1, n_particles, 3):
            raise ArgumentError(
                "coordinates",
                caller=caller,
                message=f"Supply coordinates of shape (1, {n_particles}, 3) in particle order.",
            )

    if integrator == "Langevin":
        integrator = mm.LangevinIntegrator(
            puw.convert(temperature, to_form="openmm.unit"),
            puw.convert(friction, to_form="openmm.unit"),
            puw.convert(time_step, to_form="openmm.unit"),
        )

    from molsysmt.third_party.openmm.platforms._resolve import resolve_platform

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
            context, indices="all", value=coordinates, skip_digestion=True
        )

    from molsysmt._recorda import captures_outputs, record_conversion_result

    if captures_outputs():
        from molsysmt.form.openmm_Context._runtime import record_integrator

        record_integrator(integrator)
        record_conversion_result(
            "openmm_context",
            openmm_version=mm.__version__,
            platform=context.getPlatform().getName(),
            integrator=type(integrator).__name__,
            n_particles=n_particles,
            particle_order="system",
            positions_supplied=coordinates is not None,
        )
    return context
