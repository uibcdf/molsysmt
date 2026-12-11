"""Use one source axis and the first selected periodic cell for OpenMM poses."""


def selected_pose(item, atom_indices, structure_indices, caller):
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.form.mdtraj_Topology._selection import retained_atoms
    from molsysmt.form.openmm_Topology.set import set_box_to_system

    from .get_structural_attributes import (
        get_box_from_system,
        get_coordinates_from_atom,
    )
    from .to_openmm_Topology import to_openmm_Topology

    retained = retained_atoms(item, atom_indices, caller)
    topology = to_openmm_Topology(item, atom_indices=retained, skip_digestion=True)
    coordinates = get_coordinates_from_atom(
        item, indices=retained, structure_indices=structure_indices, skip_digestion=True
    )
    if not len(coordinates) or coordinates.shape[1] != topology.getNumAtoms():
        raise ArgumentError(
            "coordinates",
            caller=caller,
            message="The selected pose must cover the selected topology.",
        )
    box = get_box_from_system(
        item, structure_indices=structure_indices, skip_digestion=True
    )
    if box is not None:
        set_box_to_system(topology, value=box[:1])
    return topology, coordinates
