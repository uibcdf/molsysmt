"""Project OpenMM structures and their labeled topology onto one atom axis."""


def from_openmm(item, atom_indices, structure_indices, read_structures, *, single_pose):
    import numpy as np
    from mdtraj import Trajectory

    from molsysmt import pyunitwizard as puw
    from molsysmt._recorda import captures_outputs, record_conversion_result

    from ..openmm_Topology._selection import retained_atoms
    from ..openmm_Topology.to_mdtraj_Topology import _selected_topology

    atoms = retained_atoms(item, atom_indices, read_structures)
    topology = _selected_topology(item.topology, atoms)
    structures = read_structures(
        item,
        atom_indices=atoms,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    xyz = puw.get_value(structures.coordinates, to_unit="nm")
    # Neither source stores a physical time. Selecting a pose repeatedly
    # repeats its original MDTraj index, while PDB models use output order.
    result = Trajectory(xyz, topology, time=np.zeros(len(xyz)) if single_pose else None)
    if structures.box is not None:
        result.unitcell_vectors = puw.get_value(structures.box, to_unit="nm")
    if captures_outputs():
        record_conversion_result(
            "mdtraj_trajectory",
            via="molsysmt.Structures",
            n_structures=len(xyz),
            length_unit="nm",
            periodic_box=structures.box is not None,
            time_source="pose_index" if single_pose else "output_index",
        )
    return result
