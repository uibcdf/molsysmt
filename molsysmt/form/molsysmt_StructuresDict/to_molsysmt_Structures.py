from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.StructuresDict")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from molsysmt.StructuresDict to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Resulting object in molsysmt.Structures form.

    Notes
    -----
    A single periodic box is repeated on the selected structure axis.
    Atom selections remap sparse alternate-site keys to the resulting local
    atom axis. Source dictionary keys and entry atom IDs are unchanged.

    .. versionadded:: 1.0.0
    """

    from molsysmt.native.structures import Structures

    from . import (
        get_alternate_location_from_atom,
        get_b_factor_from_atom,
        get_box_from_system,
        get_coordinates_from_atom,
        get_kinetic_energy_from_system,
        get_occupancy_from_atom,
        get_potential_energy_from_system,
        get_structure_id_from_system,
        get_temperature_from_system,
        get_time_from_system,
        get_velocities_from_atom,
    )
    from ._axes import dimensions

    size, _ = dimensions(item, "molsysmt.convert")
    tmp_item = Structures()

    structure_id = get_structure_id_from_system(
        item, structure_indices=structure_indices, skip_digestion=True
    )
    time = get_time_from_system(
        item, structure_indices=structure_indices, skip_digestion=True
    )
    box = get_box_from_system(
        item, structure_indices=structure_indices, skip_digestion=True
    )
    coordinates = get_coordinates_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    velocities = get_velocities_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    b_factor = get_b_factor_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    occupancy = get_occupancy_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    alternate_location = get_alternate_location_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    from molsysmt.native.structures import _remap_alternate_atom_indices

    alternate_location = _remap_alternate_atom_indices(alternate_location, atom_indices)
    temperature = get_temperature_from_system(
        item,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    potential_energy = get_potential_energy_from_system(
        item,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    kinetic_energy = get_kinetic_energy_from_system(
        item,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    tmp_item.append(
        structure_id=structure_id,
        time=time,
        coordinates=coordinates,
        velocities=velocities,
        box=box,
        b_factor=b_factor,
        occupancy=occupancy,
        alternate_location=alternate_location,
        temperature=temperature,
        potential_energy=potential_energy,
        kinetic_energy=kinetic_energy,
        skip_digestion=True,
    )

    if size > 1 and box is not None and len(item["box"]) == 1:
        from molsysmt._recorda import record_conversion_result

        record_conversion_result(
            "periodic_box", method="broadcast", input_count=1, output_count=len(box)
        )
    return tmp_item
