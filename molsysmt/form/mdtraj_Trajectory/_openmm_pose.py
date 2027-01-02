"""Use one source axis and the first selected periodic cell for OpenMM poses."""


def selected_pose(item, atom_indices, structure_indices, caller):
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt._private.variables import is_all
    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.basic._index_validation import validate_structure_indices
    from molsysmt.form.mdtraj_Topology._selection import retained_atoms
    from molsysmt.form.openmm_Topology.set import set_box_to_system

    from .get_structural_attributes import (
        get_box_from_system,
        get_coordinates_from_atom,
    )
    from .to_openmm_Topology import to_openmm_Topology

    rows = validate_structure_indices(
        item, structure_indices, caller, count_getter=lambda _: item.n_frames
    )
    count = item.n_frames if is_all(rows) else len(rows)
    if not count:
        raise ArgumentError(
            "structure_indices", caller=caller, message="Select at least one structure."
        )
    first = 0 if is_all(rows) else int(rows[0])
    retained = retained_atoms(item, atom_indices, caller)
    topology = to_openmm_Topology(item, atom_indices=retained, skip_digestion=True)
    coordinates = get_coordinates_from_atom(
        item, indices=retained, structure_indices=[first], skip_digestion=True
    )
    if not len(coordinates) or coordinates.shape[1] != topology.getNumAtoms():
        raise ArgumentError(
            "coordinates",
            caller=caller,
            message="The selected pose must cover the selected topology.",
        )
    box = get_box_from_system(item, structure_indices=[first], skip_digestion=True)
    if box is not None:
        set_box_to_system(topology, value=box)
    if captures_outputs():
        record_conversion_result(
            "mdtraj_pose",
            source_structure_index=first,
            n_selected_structures=count,
            n_omitted_structures=count - 1,
            box_transferred=box is not None,
            time_omitted=item.time is not None,
        )
    return topology, coordinates
