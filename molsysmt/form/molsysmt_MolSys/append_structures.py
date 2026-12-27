from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSys", to_form="molsysmt.MolSys", structure_series=True)
def append_structures(
    to_item,
    item=None,
    structure_id=None,
    time=None,
    coordinates=None,
    velocities=None,
    box=None,
    temperature=None,
    potential_energy=None,
    kinetic_energy=None,
    structure_chemical_state_index=None,
    b_factor=None,
    alternate_location=None,
    occupancy=None,
    atom_indices="all",
    structure_indices="all",
    attribute_policy="intersection",
    skip_digestion=False,
):
    """
    Appending coordinate structures to an item of form molsysmt.MolSys.


    Parameters
    ----------
    to_item : object
        Argument to_item.
    item : molecular system, default=None
        Argument item.
    structure_id : object, default=None
        Argument structure_id.
    time : object, default=None
        Argument time.
    coordinates : object, default=None
        Argument coordinates.
    velocities : object, default=None
        Argument velocities.
    box : object, default=None
        Argument box.
    temperature : quantity, default=None
        Temperature per structure in temperature units. A scalar covers one structure.
    potential_energy : quantity, default=None
        Potential energy per structure in energy per mole units. A scalar covers one structure.
    kinetic_energy : quantity, default=None
        Kinetic energy per structure in energy per mole units. A scalar covers one structure.
    structure_chemical_state_index : object, default=None
        Argument structure_chemical_state_index.
    b_factor : object, default=None
        Argument b_factor.
    alternate_location : object, default=None
        Argument alternate_location.
    occupancy : object, default=None
        Argument occupancy.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    attribute_policy : object, default='intersection'
        Argument attribute_policy.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSys
        Resulting object in molsysmt.MolSys form.


    .. versionadded:: 1.0.0
    """

    if item is not None:
        to_item.append_structures(
            item,
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            attribute_policy=attribute_policy,
            skip_digestion=True,
        )
    else:
        to_item._append_structure_payload(
            structure_id=structure_id,
            time=time,
            coordinates=coordinates,
            velocities=velocities,
            box=box,
            temperature=temperature,
            potential_energy=potential_energy,
            kinetic_energy=kinetic_energy,
            b_factor=b_factor,
            alternate_location=alternate_location,
            occupancy=occupancy,
            structure_chemical_state_index=structure_chemical_state_index,
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            attribute_policy=attribute_policy,
        )

    pass
