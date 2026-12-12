from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError


def _selected_topology(item, atom_indices, caller, *, copy_if_all):
    from molsysmt.form.mdtraj_Topology._selection import retained_atoms
    from molsysmt.form.mdtraj_Topology.extract import extract

    topology = item.topology
    if topology is None or topology.n_atoms != item.positions.shape[1]:
        raise ArgumentError(
            "item",
            caller=caller,
            message="The PDB topology and coordinates must share an atom axis.",
        )
    atoms = retained_atoms(topology, atom_indices, caller)
    return extract(
        topology, atom_indices=atoms, copy_if_all=copy_if_all, skip_digestion=True
    ), atoms


@arg_digest(form="mdtraj.PDBTrajectoryFile")
@dep_digest("mdtraj")
def to_mdtraj_Topology(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from mdtraj.PDBTrajectoryFile to mdtraj.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atoms to retain once each, in PDB topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure selection has no effect on the shared topology.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.Topology
        Resulting object in mdtraj.Topology form.


    .. versionadded:: 1.0.0
    """

    topology, _ = _selected_topology(
        item, atom_indices, to_mdtraj_Topology, copy_if_all=True
    )
    return topology
