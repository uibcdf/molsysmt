from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.HDF5TrajectoryFile")
def to_openmm_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Converting from mdtraj.HDF5TrajectoryFile to openmm.Topology.


    Parameters
    ----------
    item : molecular system
        Open MDTraj HDF5 trajectory reader with a stored topology.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.Topology
        OpenMM topology for the selected atoms and their original residue membership.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.mdtraj_Topology.to_openmm_Topology import (
        to_openmm_Topology as mdtraj_Topology_to_openmm_Topology_func,
    )

    from .to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, atom_indices=atom_indices, skip_digestion=True)
    tmp_item = mdtraj_Topology_to_openmm_Topology_func(tmp_item, skip_digestion=True)

    return tmp_item
