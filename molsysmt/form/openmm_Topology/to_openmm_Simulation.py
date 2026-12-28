from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Topology")
@dep_digest("openmm")
def to_openmm_Simulation(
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
    temperature="300.0 K",
    collisions_rate="1.0 1/ps",
    integration_timestep="2.0 fs",
    platform="CPU",
    skip_digestion=False,
):
    """
    Converting from openmm.Topology to openmm.Simulation.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    coordinates : quantity or None, default=None
        Required positions on the full or retained atom axis in topology
        order. The first structure initializes the independent Simulation.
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
    temperature : object, default='300.0 K'
        Argument temperature.
    collisions_rate : object, default='1.0 1/ps'
        Argument collisions_rate.
    integration_timestep : object, default='2.0 fs'
        Argument integration_timestep.
    platform : str, default='CPU'
        Exact OpenMM platform name, such as 'Reference', 'CPU', 'CUDA' or
        'OpenCL', or another registered plugin name. An unknown name is
        rejected; a known unregistered platform has an availability diagnostic.
        Device/context initialization failures are retained as engine errors.
        No different platform is selected on failure.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.Simulation
        Resulting object in openmm.Simulation form.


    .. versionadded:: 1.0.0
    """

    from molsysmt._recorda import record_conversion_result
    from molsysmt.form.openmm_Simulation._build import build_simulation

    from ._selection import retained_atoms, retained_coordinates
    from .to_openmm_System import to_openmm_System
    from .to_openmm_Topology import to_openmm_Topology

    if coordinates is None:
        from molsysmt._private.smonitor import NotCompatibleConversionError

        raise NotCompatibleConversionError(
            "openmm.Topology",
            "openmm.Simulation",
            {"coordinates"},
            caller=to_openmm_Simulation,
        )
    atom_indices = retained_atoms(item, atom_indices, to_openmm_Simulation)
    coordinates = retained_coordinates(
        item, coordinates[:1], atom_indices, to_openmm_Simulation
    )
    record_conversion_result(
        "openmm_initial_pose", source="coordinates", structure_index=0, overwrite=False
    )
    topology = to_openmm_Topology(
        item,
        atom_indices=atom_indices,
        copy_if_all=True,
        skip_digestion=True,
    )
    system = to_openmm_System(
        topology,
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
    return build_simulation(
        topology,
        system,
        coordinates,
        integrator=integrator,
        temperature=temperature,
        collisions_rate=collisions_rate,
        integration_timestep=integration_timestep,
        platform=platform,
    )
