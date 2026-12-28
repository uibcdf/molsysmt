from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSys")
@dep_digest("openmm")
def to_openmm_Simulation(
    item,
    atom_indices="all",
    structure_indices="all",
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
    *,
    chemical_state="reference",
    box_basis="preserve",
):
    """
    Converting from molsysmt.MolSys to openmm.Simulation.


    Parameters
    ----------
    item : molsysmt.MolSys
        Native inventory with at least one coordinate structure.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Keep each selected atom once in source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        The first selected structure supplies both positions and box.
        With chemical_state='structure', all selected structures must
        still resolve to one chemical state.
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
    chemical_state : str or int, default='reference'
        State supplying the topology for parameterization. Use an explicit index
        or 'structure' when the selected structures resolve to one state.
    box_basis : {'preserve', 'reduce'}, default='preserve'
        'reduce' uses an equivalent basis for the selected already aligned
        periodic box. Positions stay in the input Cartesian axes.

    Returns
    -------
    openmm.Simulation
        Resulting object in openmm.Simulation form.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import ArgumentError, NotCompatibleConversionError
    from molsysmt._private.variables import is_all
    from molsysmt._recorda import record_conversion_result
    from molsysmt.basic._index_validation import validate_structure_indices
    from molsysmt.form.openmm_Topology._from_native import native_atom_order
    from molsysmt.form.openmm_Topology.to_openmm_Simulation import (
        to_openmm_Simulation as openmm_Topology_to_openmm_Simulation,
    )

    from . import get_coordinates_from_atom
    from ._engine_state import resolve_export_state
    from .to_openmm_Topology import to_openmm_Topology

    if (
        item.structures is None
        or item.structures.coordinates is None
        or not len(item.structures.coordinates)
    ):
        raise NotCompatibleConversionError(
            "molsysmt.MolSys",
            "openmm.Simulation",
            {"coordinates"},
            caller=to_openmm_Simulation,
        )
    rows = validate_structure_indices(item, structure_indices, to_openmm_Simulation)
    if rows is None or (not is_all(rows) and not rows):
        raise ArgumentError(
            "structure_indices",
            caller=to_openmm_Simulation,
            message="Select at least one structure to initialize the Simulation.",
        )
    state_index = resolve_export_state(item, chemical_state, rows, record=True)
    initial = 0 if is_all(rows) else rows[0]
    record_conversion_result(
        "openmm_initial_pose", source="molsysmt.MolSys", structure_index=initial
    )

    atom_indices = native_atom_order(atom_indices)
    topology = to_openmm_Topology(
        item,
        atom_indices=atom_indices,
        structure_indices=[initial],
        chemical_state=state_index,
        box_basis=box_basis,
        skip_digestion=True,
    )
    coordinates = get_coordinates_from_atom(
        item,
        indices=atom_indices,
        structure_indices=[initial],
        skip_digestion=True,
    )
    return openmm_Topology_to_openmm_Simulation(
        topology,
        coordinates=coordinates,
        forcefield=forcefield,
        water_model=water_model,
        implicit_solvent=implicit_solvent,
        non_bonded_method=non_bonded_method,
        constraints=constraints,
        switch_distance=switch_distance,
        dispersion_correction=dispersion_correction,
        ewald_error_tolerance=ewald_error_tolerance,
        integrator=integrator,
        temperature=temperature,
        collisions_rate=collisions_rate,
        integration_timestep=integration_timestep,
        platform=platform,
        skip_digestion=True,
    )
