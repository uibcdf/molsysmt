from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="mdtraj.Trajectory")
@dep_digest("mdtraj")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Extracting a subset of elements or structures from form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Resident trajectory. A subset copies only the requested samples.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atoms to retain once each in source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    copy_if_all : object, default=True
        Copy the source even when both selections cover the full system.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.Trajectory
        Resulting object in mdtraj.Trajectory form.


    .. versionadded:: 1.0.0
    """

    from mdtraj import Trajectory

    from molsysmt.form._coordinate_files import select_coordinates
    from molsysmt.form.mdtraj_Topology._selection import retained_atoms
    from molsysmt.form.mdtraj_Topology.extract import extract as extract_topology

    if is_all(atom_indices) and is_all(structure_indices):
        if not copy_if_all:
            return item
        from copy import deepcopy

        return deepcopy(item)

    # Slice both axes together. MDTraj atom_slice first copies every structure
    # and its trajectory slice can carry over traces for the unselected axis.
    atoms = retained_atoms(item, atom_indices, extract)
    topology = extract_topology(item.topology, atom_indices=atoms, skip_digestion=True)
    xyz = select_coordinates(item.xyz, atoms, structure_indices)

    def selected(values):
        if values is None:
            return None
        return values.copy() if is_all(structure_indices) else values[structure_indices]

    return Trajectory(
        xyz,
        topology,
        time=selected(item.time),
        unitcell_lengths=selected(item.unitcell_lengths),
        unitcell_angles=selected(item.unitcell_angles),
    )
