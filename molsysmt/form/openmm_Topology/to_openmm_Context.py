from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Topology")
def to_openmm_Context(
    item,
    atom_indices="all",
    coordinates=None,
    forcefield="AMBER14",
    water_model=None,
    implicit_solvent=None,
    non_bonded_method="no cutoff",
    constraints="hbonds",
    switch_distance=None,
    dispersion_correction=False,
    ewald_error_tolerance=0.0005,
    integrator="Langevin",
    temperature=None,
    friction="1.0/picoseconds",
    time_step="2 femtoseconds",
    platform="CUDA",
    skip_digestion=False,
    *,
    platform_properties=None,
):
    """
    Converting from openmm.Topology to openmm.Context.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    coordinates : quantity or None, default=None
        One structure of shape (1, n_atoms, 3) on the full or retained
        source axis. Omit it to assign positions on the new Context later.
    forcefield : str, default='AMBER14'
        Force field parameter identifier or name.
    water_model : str, default=None
        Water model parameter identifier (e.g., 'TIP3P').
    implicit_solvent : str, default=None
        Implicit solvent model name if applicable.
    non_bonded_method : object, default='no cutoff'
        Argument non_bonded_method.
    constraints : object, default='hbonds'
        Argument constraints.
    switch_distance : object, default=None
        Argument switch_distance.
    dispersion_correction : object, default=False
        Argument dispersion_correction.
    ewald_error_tolerance : object, default=0.0005
        Argument ewald_error_tolerance.
    integrator : object, default='Langevin'
        Argument integrator.
    temperature : quantity or None, default=None
        For named Langevin dynamics, None uses the configured MolSysMT
        temperature. A supplied integrator retains its own settings.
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
        OpenMM properties applied when constructing this Context.

    Returns
    -------
    openmm.Context
        Resulting object in openmm.Context form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.openmm_System.to_openmm_Context import (
        to_openmm_Context as openmm_System_to_openmm_Context,
    )

    from ._selection import retained_atoms, retained_coordinates
    from .to_openmm_System import to_openmm_System

    if temperature is None and integrator == "Langevin":
        from molsysmt.configure import default_attribute

        temperature = default_attribute["temperature"]

    atom_indices = retained_atoms(item, atom_indices, to_openmm_Context)
    coordinates = retained_coordinates(
        item, coordinates, atom_indices, to_openmm_Context
    )
    system = to_openmm_System(
        item,
        atom_indices=atom_indices,
        forcefield=forcefield,
        water_model=water_model,
        implicit_solvent=implicit_solvent,
        non_bonded_method=non_bonded_method,
        constraints=constraints,
        switch_distance=switch_distance,
        dispersion_correction=dispersion_correction,
        ewald_error_tolerance=ewald_error_tolerance,
        skip_digestion=True,
    )
    context = openmm_System_to_openmm_Context(
        system,
        coordinates=coordinates,
        integrator=integrator,
        temperature=temperature,
        friction=friction,
        time_step=time_step,
        platform=platform,
        platform_properties=platform_properties,
        skip_digestion=True,
    )

    return context
