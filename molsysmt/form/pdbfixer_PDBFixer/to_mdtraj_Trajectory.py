from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="pdbfixer.PDBFixer")
@dep_digest("mdtraj")
def to_mdtraj_Trajectory(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """Converting the PDBFixer pose and topology to an MDTraj trajectory.

    Parameters
    ----------
    item : pdbfixer.PDBFixer
        Source of the topology, positions and optional periodic cell.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atom positions to retain once each, in source order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions on the single-structure axis. Repeated zeros repeat the pose
        and its cell. An empty list selects zero structures. None omits geometry.

    Returns
    -------
    mdtraj.Trajectory
        Coordinates in nanometers on the retained topology. PDBFixer has no
        physical time series. Each selected copy has MDTraj's default time
        for the sole source structure (0 ps).

    Examples
    --------
    >>> import molsysmt as msm
    >>> from pdbfixer import PDBFixer
    >>> molsys = PDBFixer(filename=str(msm.systems["Trp-Cage"]["1l2y.pdb"]))
    >>> traj = msm.convert(molsys, to_form="mdtraj.Trajectory",
    ...                    selection=[3, 1, 3], structure_indices=[0, 0])
    >>> traj.xyz.shape
    (2, 2, 3)

    .. versionadded:: 1.0.0
    """
    import numpy as np
    from mdtraj import Trajectory

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.variables import is_all
    from molsysmt.form.openmm_Topology.get_structural_attributes import _box_quantity

    from ._selection import selected_coordinates
    from .get_structural_attributes import _selected_structure_indices
    from .to_mdtraj_Topology import _topology_and_atom_indices

    structures = _selected_structure_indices(item, structure_indices)
    topology, retained = _topology_and_atom_indices(item, atom_indices)
    if structures is None:
        return Trajectory(
            np.empty((0, topology.n_atoms, 3), dtype=np.float32), topology
        )

    coordinates = selected_coordinates(item, retained, to_mdtraj_Trajectory)
    trajectory = Trajectory(puw.get_value(coordinates, to_unit="nm"), topology)
    box = _box_quantity(item.topology, "all")
    if box is not None:
        from molsysmt.form.mdtraj_Trajectory.set import set_box_to_system

        set_box_to_system(trajectory, value=box)

    if is_all(structures):
        return trajectory
    return trajectory.slice(structures, copy=False)
